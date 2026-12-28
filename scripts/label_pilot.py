"""Step 3, first part: score luna against doctors and label the first 300 summaries.

usage: label_pilot.py validation | extract | locked
locked scores luna once on the final questions, and only after every final run is done.
"""

import json
import random
import sys
from collections import Counter

from sklearn.metrics import confusion_matrix, f1_score

from degrees import lock
from degrees.data import ROOT, load
from degrees.label import (
    PRIVATE,
    Budget,
    clean,
    load_jsonl,
    numbered,
    recipe,
    run_live,
    run_saved,
    save_jsonl,
    spent,
)
from degrees.text import contains

EFFORT = "low"
CLASSES = ["up", "down", "none"]


def score(rows: list[dict], outs: list[dict | None], pool: str) -> None:
    saved, hit = [], 0
    for r, out in zip(rows, outs, strict=True):
        s, a = numbered(r["text"])[1], out or {"answer": "fail", "evidence": 0}
        q = s[a["evidence"] - 1] if 0 < a["evidence"] <= len(s) else ""
        good = bool(q) and any(contains(e, q) or contains(q, e) for e in r["evidence"])
        hit += good
        saved.append({"id": r["id"], "label": r["label"], "luna": a["answer"], "evidence_ok": good})
    save_jsonl(PRIVATE / f"luna_{pool}.jsonl", saved)
    y, p = [x["label"] for x in saved], [x["luna"] for x in saved]
    res = {"recipe": recipe("ask", EFFORT), "questions": len(rows),
           "accuracy": sum(a == b for a, b in zip(y, p, strict=True)) / len(y),
           "macro_f1": f1_score(y, p, labels=CLASSES, average="macro"),
           "evidence_matches_doctors": hit / len(y),
           "confusion_rows_doctor_cols_luna": confusion_matrix(y, p, labels=CLASSES).tolist()}
    (ROOT / f"results/luna_{pool}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


def validation():
    rows = load("validation")
    score(rows, [o["out"] for o in run_live("ask", rows, EFFORT, Budget(), "validation")], "validation")


def locked():
    lock.complete("final")
    if (ROOT / "results/luna_locked.json").exists():
        raise SystemExit("luna has already answered the locked questions, and does so once")
    before = json.loads((ROOT / "results/luna_validation.json").read_text())["recipe"]["prompt_sha256"]
    if recipe("ask", EFFORT)["prompt_sha256"] != before:
        raise SystemExit("this is not the prompt that was scored on validation")
    rows = [{**r, "pmid": r["id"]} for r in load("locked")]
    path = PRIVATE / "luna_locked_raw.jsonl"
    for _ in range(2):  # the second pass only asks what is missing
        got = run_saved("ask", rows, EFFORT, Budget(), "locked", path)
    if missing := [r["pmid"] for r in rows if not got.get(r["pmid"])]:
        raise SystemExit(f"{len(missing)} answers are missing. Nothing is scored. Run this again.")
    score(rows, [got[r["pmid"]] for r in rows], "locked")


def extract():
    rows = load_jsonl(PRIVATE / "pubmed.jsonl")
    rng = random.Random(300)
    pilot = (rng.sample([r for r in rows if not r["after_cutoff"]], 200)
             + rng.sample([r for r in rows if r["after_cutoff"]], 100))
    out = run_live("extract", pilot, EFFORT, Budget(), "extract pilot")
    found, why = [], Counter()
    for r, o in zip(pilot, out, strict=True):
        keep, dropped = clean(r, o["out"])
        found += keep
        why.update(dropped)
    save_jsonl(PRIVATE / "pilot_summaries.jsonl", pilot)
    save_jsonl(PRIVATE / "pilot_findings.jsonl", found)
    n = [sum(o["tokens"][k] for o in out) / len(out) for k in (0, 1)]
    print("findings", len(found), Counter(f["label"] for f in found), "dropped", dict(why),
          "failed", sum(not o["ok"] for o in out),
          "summaries with none", len(pilot) - len({f["pmid"] for f in found}),
          "tokens per summary", n, "batch cost of 25,000: $%.2f" % (
              25000 * (n[0] * 0.05 + n[1] * 0.25) / 1e6))


{"validation": validation, "extract": extract, "locked": locked}[sys.argv[1]]()
print(f"spent so far ${spent():.3f}")
