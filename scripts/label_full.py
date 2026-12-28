"""Label every summary, now or through the half-price batch service.

usage: label_full.py try | live | submit | collect
  try      100 summaries that were not in the first 300, labelled now
  live     all 25,000 now at full price, saved as they land; run again to fill gaps
  submit   all 25,000 in five parts
  collect  wait for the parts, relabel anything that failed, clean and save
"""

import json
import random
import sys
import time
from collections import Counter

from degrees.data import ROOT
from degrees.label import (
    PRIVATE,
    Budget,
    clean,
    load_jsonl,
    poll_batch,
    recipe,
    run_live,
    run_saved,
    save_jsonl,
    spent,
    submit_batch,
)

EFFORT = "low"
PER_ROW = 0.00025  # dollars, rounded up from the first 300


def summaries() -> list[dict]:
    return load_jsonl(PRIVATE / "pubmed.jsonl")


def tidy(rows, outs, name) -> dict:
    found, why = [], Counter()
    for r, o in zip(rows, outs, strict=True):
        keep, dropped = clean(r, o)
        found += keep
        why.update(dropped)
    save_jsonl(PRIVATE / f"{name}_summaries.jsonl", rows)
    save_jsonl(PRIVATE / f"{name}_findings.jsonl", found)
    return {"summaries": len(rows), "failed": sum(o is None for o in outs), "findings": len(found),
            "labels": dict(Counter(f["label"] for f in found)), "dropped": dict(why),
            "summaries_with_findings": len({f["pmid"] for f in found})}


def attempt():
    first = {r["pmid"] for r in load_jsonl(PRIVATE / "pilot_summaries.jsonl")}
    rows = random.Random(100).sample([r for r in summaries() if r["pmid"] not in first], 100)
    outs = run_live("extract", rows, EFFORT, Budget(), "prompt fix check")
    print(tidy(rows, [o["out"] for o in outs], "try"))


def live():
    rows, budget = summaries(), Budget()
    for _ in range(3):
        outs = run_saved("extract", rows, EFFORT, budget, "extract full", PRIVATE / "full_raw.jsonl")
        if len(outs) == len(rows):
            break
    finish(rows, outs, recipe("extract", EFFORT))


def finish(rows, outs, made_by):
    res = {"recipe": made_by, **tidy(rows, [outs.get(r["pmid"]) for r in rows], "full"),
           "spent_usd_total": round(spent(), 3)}
    (ROOT / "results/luna_labels.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


def submit():
    submit_batch("extract", summaries(), EFFORT, "batch_full", PER_ROW, Budget())
    (PRIVATE / "batch_full/recipe.json").write_text(json.dumps(recipe("extract", EFFORT)))


def collect():
    rows, budget = summaries(), Budget()
    while (outs := poll_batch("batch_full", budget)) is None:
        time.sleep(60)
    left = [r for r in rows if outs.get(r["pmid"]) is None]
    print("relabelling now", len(left))
    if len(left) > 2500:
        raise SystemExit("more than one in ten failed: look before spending again")
    for r, o in zip(left, run_live("extract", left, EFFORT, budget, "batch leftovers"), strict=True):
        outs[r["pmid"]] = o["out"]
    finish(rows, outs, json.loads((PRIVATE / "batch_full/recipe.json").read_text()))


{"try": attempt, "live": live, "submit": submit, "collect": collect}[sys.argv[1]]()
