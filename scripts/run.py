"""Run every training run in a config, skipping finished ones. usage: run.py configs/<name>.toml

One JSON file per run goes to results/runs/<config name>/. Weights stay in runs/ and are never released.
"""

import json
import sys
import time
import tomllib
from pathlib import Path

import torch

from degrees import skills
from degrees.data import ROOT, load
from degrees.evaluate import job_scores, predict_job, skill_scores
from degrees.label import PRIVATE, load_jsonl
from degrees.model import MODEL, REVISION, Encoder, pretrained, tokenizer
from degrees.train import fit, human_blocks, pick_labels

FIRST = {"skills", "skills_no_find", "job", "fake", "blanks"}


def pick_findings(n: int, seed: int) -> tuple[list[dict], dict[str, str]]:
    import random

    texts = {r["pmid"]: r["text"] for r in load_jsonl(PRIVATE / "full_summaries.jsonl")}
    found = [f for f in load_jsonl(PRIVATE / "full_findings.jsonl")
             if skills.usable(f, texts[f["pmid"]])]
    return random.Random(f"findings-{seed}").sample(found, min(n, len(found))), texts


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
    say = lambda x: print(time.strftime("%H:%M:%S"), x, flush=True)

    for version in cfg["versions"]:
        kind, size, lr1 = version["first"], version.get("findings", 0), version.get("lr_first", 0)
        if kind != "none" and kind not in FIRST:
            raise SystemExit(f"unknown version {kind}")
        for seed in cfg["seeds"]:
            todo = [n for n in cfg["labels"] if not (
                out / f"{version['name']}-{n}-{seed}.json").exists()]
            if not todo:
                continue
            start, first = time.time(), {}
            model = pretrained().to(device)
            saved = keep / f"{version['name']}-{seed}.pt"
            if kind != "none":
                if saved.exists():
                    state = torch.load(saved, map_location=device, weights_only=True)
                    model.load_state_dict(state["model"])
                    first = json.loads(state["first"])
                else:
                    found, texts = pick_findings(size, seed)
                    made = skills.versions(found, texts, seed)
                    blocks = made["job" if kind == "blanks" else kind]
                    curve = [skill_scores(model, enc, tests, device)]
                    steps = fit(model, enc, blocks, lr1, cfg["batch"], seed, device, log=say,
                                blanks=kind == "blanks", after_block=lambda *_: curve.append(  # noqa: B023
                                    skill_scores(model, enc, tests, device)))  # noqa: B023
                    first = {"steps": steps, "findings": len(found), "skills_after_each_block": curve,
                             "job_before_labels": predict_job(model, enc, test, device),
                             "seconds": time.time() - start}
                    part = saved.with_suffix(".part")
                    torch.save({"model": model.state_dict(), "first": json.dumps(first)}, part)
                    part.rename(saved)
            begin = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            for n in todo:
                model.load_state_dict(begin)
                t = time.time()
                rows = pick_labels(train, n, seed)
                steps = fit(model, enc, human_blocks(rows, version["epochs"], seed),
                            version["lr"], cfg["label_batch"], seed, device)
                got = predict_job(model, enc, test, device)
                res = {"config": name, "version": version, "labels": n, "seed": seed,
                       "model": MODEL, "revision": REVISION, "pool": cfg["test_pool"], "steps": steps,
                       "first_stage": first, "scores": job_scores(test, got),
                       "skills": skill_scores(model, enc, tests, device), "answers": got,
                       "seconds": time.time() - t}
                part = out / f"{version['name']}-{n}-{seed}.part"
                part.write_text(json.dumps(res))
                part.rename(part.with_suffix(".json"))
                say(f"{version['name']} labels {n} seed {seed} {res['scores']}")


if __name__ == "__main__":
    main(sys.argv[1])
