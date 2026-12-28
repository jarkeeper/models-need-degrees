"""What was locked before the final runs, and whether every planned run is really there.

The runner, the finish check, the watcher and the analysis all use this one file.
"""

import hashlib
import json
import tomllib
from pathlib import Path

from degrees.base import REVISION
from degrees.data import CLASSES, ROOT, load
from degrees.linked import FILE as LINKED

TRIES = 2  # a failed run gets one more try


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint() -> str:
    """Changes whenever the code that makes a result, or its data, changes."""
    h = hashlib.sha256()
    for f in [*sorted((ROOT / "src/degrees").glob("*.py")), ROOT / "scripts/run.py", LINKED,
              *(ROOT / f"data/private/{x}.jsonl" for x in ("human", "full_summaries", "full_findings"))]:
        h.update(f.name.encode() + (f.read_bytes() if f.exists() else b"missing"))
    return h.hexdigest()


def current() -> dict[str, str]:
    files = {"questions": "data/private/human.jsonl", "settings": "configs/final.toml", "rules": "PLAN.md",
             "analysis": "scripts/analyse.py", "label_maker": "results/luna_validation.json"}
    return {"code_and_data": fingerprint(), **{k: sha(ROOT / f) for k, f in files.items()}}


def check() -> dict[str, str]:
    """Stop unless the code, data, settings, rules and analysis are exactly what was locked."""
    file = ROOT / "results/lock.json"
    if not file.exists():
        raise SystemExit("nothing is locked yet")
    lock, now = json.loads(file.read_text()), current()
    if changed := [k for k in {*lock, *now} if lock.get(k) != now.get(k)]:
        raise SystemExit(f"not what was locked: {', '.join(sorted(changed))}")
    return lock


def settings(name: str) -> dict:
    """A config. Only configs/final.toml, exactly as locked, may use the locked questions."""
    cfg = tomllib.loads((ROOT / f"configs/{name}.toml").read_text())
    if (name == "final") != (cfg["test_pool"] == "locked"):
        raise SystemExit("the locked questions go with configs/final.toml and nothing else")
    if name == "final":
        check()
    return cfg


def save(path: Path, what) -> None:
    """All or nothing, so a crash never leaves half a file."""
    part = path.with_name(path.name + ".tmp")
    part.write_text(json.dumps(what))
    part.replace(path)


def made_by(cfg: dict, version: dict, code: str) -> dict:
    """Saved with every result and every failure, so runs made another way are never mixed in."""
    return {"code_and_data": code, "revision": REVISION,
            **{k: v for k, v in cfg.items() if k not in ("versions", "seeds", "labels")}, "version": version}


def whole(r: dict, cfg: dict, version: dict, n: int, ids: list[str]) -> bool:
    """Did this run train for the planned steps and answer every question? Nothing is scored."""
    def answered(rows):
        return [x["id"] for x in rows] == ids and all(
            x[k] in CLASSES for x in rows for k in ("direct", "swapped", "built"))

    first = r["first_stage"]
    if version["first"] == "none":
        begun = first == {}
    else:
        begun = (first["steps"] == 5 * -(-version["findings"] // cfg["batch"])
                 and len(first["skills_after_each_block"]) == 6 and answered(first["job_before_labels"]))
    return (begun and r["pool"] == cfg["test_pool"] and answered(r["answers"])
            and r["steps"] == version["epochs"] * -(-n // cfg["label_batch"]))


def verify(name: str) -> dict:
    """The planned runs that finished and those that failed twice. Stops if any is still to do."""
    cfg, code = settings(name), fingerprint()
    ids = [r["id"] for r in load(cfg["test_pool"])][: cfg.get("rehearsal_tests")]
    done, failed, waiting = [], [], []
    for s in cfg["seeds"]:
        for v in cfg["versions"]:
            for n in cfg["labels"]:
                run = f"{v['name']}-{n}-{s}"
                good, bad = (ROOT / f"results/runs/{name}/{run}.{end}" for end in ("json", "failed"))
                where = good if good.exists() else bad
                if not where.exists():
                    waiting.append(run)
                    continue
                r = json.loads(where.read_text())
                if (r["made_by"], r["labels"], r["seed"]) != (made_by(cfg, v, code), n, s):
                    raise SystemExit(f"{where.name} is not the planned run")
                if where is good and not whole(r, cfg, v, n, ids):
                    raise SystemExit(f"{where.name} is damaged or incomplete")
                (done if where is good else failed if r["tries"] >= TRIES else waiting).append(run)
    if waiting:
        raise SystemExit(f"{len(done)} done, {len(failed)} failed twice, {len(waiting)} still to do")
    return {"code_and_data": code, "done": done, "failed": failed}


def complete(name: str) -> dict:
    """verify, and the list written when the runs ended must say the same."""
    out, file = verify(name), ROOT / f"results/{name}_complete.json"
    if not file.exists() or json.loads(file.read_text()) != out:
        raise SystemExit("the list of finished runs is missing or does not match the runs")
    return out


if __name__ == "__main__":
    (ROOT / "results/lock.json").write_text(json.dumps(current(), indent=1))
    print(json.dumps(check(), indent=1))
