"""Run every training run in a config, skipping finished ones. usage: run.py configs/<name>.toml

One JSON file per run goes to results/runs/<config name>/. Weights stay in runs/ and are never released.
"""

import copy
import functools
import gc
import hashlib
import json
import random
import sys
import time
import tomllib
import traceback
from pathlib import Path

import torch

from degrees import skills
from degrees.data import ROOT, load
from degrees.evaluate import job_scores, predict_job, skill_scores
from degrees.label import PRIVATE, load_jsonl
from degrees.model import MODEL, REVISION, Encoder, pretrained, tokenizer
from degrees.train import fit, human_blocks, pick_labels

FIRST = {"skills", "skills_no_find", "job", "fake", "blanks"}


@functools.cache  # slow to build, and the same for every version and seed
def pool() -> tuple[list[dict], dict[str, str]]:
    texts = {r["pmid"]: r["text"] for r in load_jsonl(PRIVATE / "full_summaries.jsonl")}
    found = [f for f in load_jsonl(PRIVATE / "full_findings.jsonl")
             if skills.usable(f, texts[f["pmid"]])]
    return found, texts


def pick_findings(n: int, seed: int) -> tuple[list[dict], dict[str, str]]:
    found, texts = pool()
    if len(found) < n:
        raise SystemExit(f"asked for {n} findings, only {len(found)} can be used")
    return random.Random(f"findings-{seed}").sample(found, n), texts


@functools.lru_cache(maxsize=1)  # the same for every version with this size and seed
def questions(n: int, seed: int) -> tuple[list[dict], dict[str, list]]:
    found, texts = pick_findings(n, seed)
    return found, skills.versions(found, texts, seed)


def fingerprint() -> str:
    """Changes whenever the code that makes a result, or its data, changes."""
    h = hashlib.sha256()
    for f in [*sorted((ROOT / "src/degrees").glob("*.py")), Path(__file__),
              *(PRIVATE / f"{x}.jsonl" for x in ("human", "full_summaries", "full_findings"))]:
        h.update(f.name.encode() + (f.read_bytes() if f.exists() else b"missing"))
    return h.hexdigest()


def same_or_stop(old: dict, new: dict, where: Path) -> None:
    if old != new:
        raise SystemExit(f"{where} was made with other settings, code or data. Move it or rename the config.")


@functools.cache  # loading asks the model hub several things, so do it once and copy
def untrained():
    return pretrained()


def say(x) -> None:
    print(time.strftime("%H:%M:%S"), x, flush=True)


def main(path: str) -> None:
    cfg, name = tomllib.loads(Path(path).read_text()), Path(path).stem
    device = "cuda" if torch.cuda.is_available() else "cpu"
    out, keep = ROOT / "results/runs" / name, ROOT / "runs" / name
    out.mkdir(parents=True, exist_ok=True)
    keep.mkdir(parents=True, exist_ok=True)
    enc, train, test = Encoder(tokenizer()), load("train"), load(cfg["test_pool"])
    if cfg.get("evidence_only"):  # Step 5: how much of the difficulty is finding the sentence?
        train, test = ([{**r, "text": " ".join(r["evidence"])} for r in p] for p in (train, test))
    tests = skills.skill_tests(load("validation"))
    if few := cfg.get("rehearsal_tests"):  # only to rehearse the whole chain quickly
        test, tests = test[:few], {k: v[:few] for k, v in tests.items()}

    base = {"code_and_data": fingerprint(), "revision": REVISION,
            **{k: v for k, v in cfg.items() if k not in ("versions", "seeds", "labels")}}
    failed = 0
    for seed in cfg["seeds"]:  # seeds outside, so a run cut short still has whole seeds
        for version in cfg["versions"]:
            try:
                one(cfg, name, version, seed, {**base, "version": version}, out, keep, enc, train, test,
                    tests, device)
            except Exception as e:  # noqa: BLE001 - one bad version must not end a night of runs
                failed += 1
                note = {"version": version, "seed": seed, "error": f"{type(e).__name__}: {e}"[:500]}
                (out / f"{version['name']}-{seed}.failed").write_text(json.dumps(note))
                say(f"FAILED {note}")
                traceback.print_exc()
            gc.collect()
            torch.cuda.empty_cache()
    say(f"finished with {failed} failures")


def one(cfg, name, version, seed, made_by, out, keep, enc, train, test, tests, device) -> None:
    """The first stage of one version and seed, then one run per number of human labels."""
    kind, size, lr1 = version["first"], version.get("findings", 0), version.get("lr_first", 0)
    if kind != "none" and kind not in FIRST:
        raise SystemExit(f"unknown version {kind}")
    todo = []
    for n in cfg["labels"]:
        done = out / f"{version['name']}-{n}-{seed}.json"
        if done.exists():
            same_or_stop(json.loads(done.read_text())["made_by"], made_by, done)
        else:
            todo.append(n)
    if not todo:
        return
    start, first = time.time(), {}
    model = copy.deepcopy(untrained()).to(device)
    saved = keep / f"{version['name']}-{seed}.pt"
    if kind != "none":
        if saved.exists():
            state = torch.load(saved, map_location=device, weights_only=True)
            same_or_stop(json.loads(state["made_by"]), made_by, saved)
            model.load_state_dict(state["model"])
            first = json.loads(state["first"])
        else:
            found, made = questions(size, seed)
            blocks, raw = made["job" if kind == "blanks" else kind], []
            check = lambda *_: skill_scores(model, enc, tests, device, raw)
            curve = [check()]
            steps = fit(model, enc, blocks, lr1, cfg["batch"], seed, device, log=say,
                        blanks=kind == "blanks", after_block=lambda *_: curve.append(check()))
            first = {"steps": steps, "findings": len(found), "skills_after_each_block": curve,
                     "skill_answers_after_each_block": raw,
                     "job_before_labels": predict_job(model, enc, test, device),
                     "seconds": time.time() - start}
            part = saved.with_suffix(".part")
            torch.save({"model": model.state_dict(), "first": json.dumps(first),
                        "made_by": json.dumps(made_by)}, part)
            part.rename(saved)
    begin = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    for n in todo:
        model.load_state_dict(begin)
        t = time.time()
        rows = pick_labels(train, n, seed)
        steps = fit(model, enc, human_blocks(rows, version["epochs"], seed),
                    version["lr"], cfg["label_batch"], seed, device)
        got = predict_job(model, enc, test, device)
        res = {"made_by": made_by, "config": name, "version": version, "labels": n, "seed": seed,
               "model": MODEL, "revision": REVISION, "pool": cfg["test_pool"], "steps": steps,
               "first_stage": first, "scores": job_scores(test, got),
               "skills": skill_scores(model, enc, tests, device), "answers": got,
               "seconds": time.time() - t}
        part = out / f"{version['name']}-{n}-{seed}.part"
        part.write_text(json.dumps(res))
        part.rename(part.with_suffix(".json"))
        (out / f"{version['name']}-{seed}.failed").unlink(missing_ok=True)
        shown = "scores hidden until every run is done" if cfg["test_pool"] == "locked" else res["scores"]
        say(f"{version['name']} labels {n} seed {seed} {shown}")


if __name__ == "__main__":
    main(sys.argv[1])
