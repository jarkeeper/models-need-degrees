"""The extra runs in EXTRA_CHECK.md, planned after the final results were seen.

usage: extra.py run | finish <extra or rehearse_extra>

The locked code does all the training, and must still be exactly what was locked. This file only chooses
which runs to do, and starts both same_text versions from the same saved first-stage weights.
"""

import gc
import json
import sys
import tomllib

import run
import torch

from degrees import lock
from degrees.data import ROOT, load
from degrees.model import Encoder, tokenizer
from degrees.skills import skill_tests

FIRST = "same_text"  # the shared first stage: runs/<name>/same_text-<seed>.pt


def settings(name: str) -> dict:
    cfg = tomllib.loads((ROOT / f"configs/{name}.toml").read_text())
    if (name == "extra") != (cfg["test_pool"] == "locked"):
        raise SystemExit("only configs/extra.toml may use the locked questions here")
    lock.check()
    return {**cfg, "extra_script": lock.sha(ROOT / "scripts/extra.py")}


def shared(version: dict) -> dict:
    """What the first stage depends on. The passes over doctors' labels are not part of it."""
    return {**{k: v for k, v in version.items() if k != "epochs"}, "name": FIRST}


def plan(cfg: dict) -> list[tuple[int, dict, int]]:
    return [(s, v, n) for s in cfg["seeds"] for v in cfg["versions"] for n in cfg["labels"]]


def start(cfg, name, version, seed, code, out, keep, parts):
    """The model as it is before any doctors' label, and the record of its first stage."""
    enc, train, test, tests, device = parts
    model = run.copy.deepcopy(run.untrained()).to(device)
    if version["first"] == "none":
        return model, {}
    first = shared(version)
    made_by = lock.made_by(cfg, first, code)
    # with nothing left to do this trains the first stage, or finds it, and saves it
    run.one(cfg, name, first, seed, made_by, out, keep, enc, train, test, tests, device, [], ("job",))
    state = torch.load(keep / f"{FIRST}-{seed}.pt", map_location=device, weights_only=True)
    run.same_or_stop(json.loads(state["made_by"]), made_by, keep)
    model.load_state_dict(state["model"])
    return model, json.loads(state["first"])


def main(name: str) -> None:
    cfg, code = settings(name), lock.fingerprint()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if cfg["test_pool"] == "locked" and device != "cuda":
        raise SystemExit("the extra runs need the GPU")
    out, keep = ROOT / "results/runs" / name, ROOT / "runs" / name
    out.mkdir(parents=True, exist_ok=True)
    keep.mkdir(parents=True, exist_ok=True)
    test, tests = load(cfg["test_pool"]), skill_tests(load("validation"))
    if few := cfg.get("rehearsal_tests"):
        test, tests = test[:few], {k: v[:few] for k, v in tests.items()}
    parts = Encoder(tokenizer()), load("train"), test, tests, device

    active = out / "active.json"
    if active.exists():  # the process died in the middle of this one, which counts as a try
        for x in json.loads(active.read_text()):
            if not (out / f"{x['version']['name']}-{x['labels']}-{x['seed']}.json").exists():
                run.note_failure(out, x["made_by"], x["labels"], x["seed"], RuntimeError("the process died"),
                                 x["try"])
        active.unlink()
    for seed, version, n in plan(cfg):
        made_by, done = lock.made_by(cfg, version, code), out / f"{version['name']}-{n}-{seed}.json"
        if done.exists():
            run.same_or_stop(json.loads(done.read_text())["made_by"], made_by, done)
            continue
        if run.tries(out, made_by, n, seed) >= lock.TRIES:
            continue
        try:
            run.trying(out, made_by, [n], seed)
            model, first = start(cfg, name, version, seed, code, out, keep, parts)
            begin = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            enc, train, *_ = parts
            run.label_run(cfg, name, version, seed, made_by, out, enc, train, test, tests, device, model, begin,
                          first, n)
        except Exception as e:  # noqa: BLE001 - one bad run must not end the rest
            run.note_failure(out, made_by, n, seed, e)
        active.unlink(missing_ok=True)
        model = begin = None
        gc.collect()
        torch.cuda.empty_cache()
    run.say("finished")


def verify(name: str, cut_short: bool = False) -> dict:
    """The planned runs that finished and those that failed twice.

    Stops if any is still to do, unless the rental ended first: then those are listed as missing.
    """
    cfg, code = settings(name), lock.fingerprint()
    ids = [r["id"] for r in load(cfg["test_pool"])][: cfg.get("rehearsal_tests")]
    done, failed, waiting, firsts = [], [], [], {}
    for s, v, n in plan(cfg):
        key = f"{v['name']}-{n}-{s}"
        good, bad = (ROOT / f"results/runs/{name}/{key}.{end}" for end in ("json", "failed"))
        where = good if good.exists() else bad
        if not where.exists():
            waiting.append(key)
            continue
        r = json.loads(where.read_text())
        if (r["made_by"], r["labels"], r["seed"]) != (lock.made_by(cfg, v, code), n, s):
            raise SystemExit(f"{where.name} is not the planned run")
        if where is good:
            if not lock.whole(r, cfg, v, n, ids):
                raise SystemExit(f"{where.name} is damaged or incomplete")
            if v["first"] != "none" and firsts.setdefault(s, r["first_stage"]) != r["first_stage"]:
                raise SystemExit(f"{where.name} did not start from the shared first stage")
        (done if where is good else failed if r["tries"] >= lock.TRIES else waiting).append(key)
    if waiting and not cut_short:
        raise SystemExit(f"{len(done)} done, {len(failed)} failed twice, {len(waiting)} still to do")
    return {"code_and_data": code, "extra_script": cfg["extra_script"], "done": done, "failed": failed,
            **({"missing": waiting} if cut_short else {})}


def finish(name: str) -> None:
    out = verify(name)
    out["weights"] = {f.name: lock.sha(f) for f in sorted((ROOT / "runs" / name).glob("*.pt"))}
    lock.save(ROOT / f"results/{name}_complete.json", out)
    print(len(out["done"]), "done,", len(out["failed"]), "failed twice,", len(out["weights"]),
          "first stages saved", flush=True)


if __name__ == "__main__":
    {"run": main, "finish": finish}[sys.argv[1]](sys.argv[2])
