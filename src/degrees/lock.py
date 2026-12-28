"""What was locked before the final runs, and whether every planned run is really there.

The runner, the finish check, the watcher and the analysis all use this one file.
"""

import hashlib
import json
import tomllib
from pathlib import Path

from degrees.data import ROOT
from degrees.linked import FILE as LINKED
from degrees.model import REVISION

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
             "analysis": "scripts/analyse.py"}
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


def made_by(cfg: dict, version: dict, code: str) -> dict:
    """Saved with every result and every failure, so runs made another way are never mixed in."""
    return {"code_and_data": code, "revision": REVISION,
            **{k: v for k, v in cfg.items() if k not in ("versions", "seeds", "labels")}, "version": version}


def verify(name: str) -> dict:
    """The planned runs that finished and those that failed twice. Stops if any is still to do."""
    cfg = tomllib.loads((ROOT / f"configs/{name}.toml").read_text())
    code = check()["code_and_data"] if cfg["test_pool"] == "locked" else fingerprint()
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
                (done if where is good else failed if r["tries"] >= TRIES else waiting).append(run)
    if waiting:
        raise SystemExit(f"{len(done)} done, {len(failed)} failed twice, {len(waiting)} still to do")
    return {"code_and_data": code, "done": done, "failed": failed}


if __name__ == "__main__":
    (ROOT / "results/lock.json").write_text(json.dumps(current(), indent=1))
    print(json.dumps(check(), indent=1))
