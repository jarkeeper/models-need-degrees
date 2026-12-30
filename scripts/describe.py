"""Where each version goes wrong on the locked questions. usage: describe.py

Written after the final scores were seen, so everything here is unplanned and supports no claim. It reads
the saved answers and trains nothing. gpt-6-luna's own answers are private, so without them that part is
kept as it was last worked out.
"""

import json
import statistics as st

from degrees.data import CLASSES, ROOT, load
from degrees.evaluate import job_scores
from degrees.skills import FLIP

VERSIONS = ("job_only", "same_text", "basics", "skills_first", "job_first")
SEEDS = range(3, 13)
LUNA = ROOT / "data/private/luna_locked.jsonl"


def kinds(rows: list[dict], got: list[dict]) -> dict[str, float]:
    """Counts and shares for one run."""
    pairs = list(zip(rows, got, strict=True))
    if any(r["id"] != g["id"] for r, g in pairs):
        raise ValueError("answers and questions are in different orders")
    wrong = [(r["label"], g["direct"]) for r, g in pairs if r["label"] != g["direct"]]
    fair = [(r, g) for r, g in pairs if not r["time_point"]]
    right = [(r, g) for r, g in fair if r["label"] == g["direct"]]
    out = {"mistakes": len(wrong),
           "opposite_direction": sum("none" not in w for w in wrong),
           "said_a_difference_there_was_none": sum(y == "none" for y, _ in wrong),
           "missed_a_real_difference": sum(x == "none" for _, x in wrong),
           "right_but_fails_the_swap": sum(g["swapped"] != FLIP[r["label"]] for r, g in right),
           "swap_consistent_right_or_wrong": st.mean(g["swapped"] == FLIP[g["direct"]] for _, g in fair)}
    for c in CLASSES:
        out[f"share_right_when_{c}"] = st.mean(g["direct"] == c for r, g in pairs if r["label"] == c)
        out[f"share_answered_{c}"] = st.mean(g["direct"] == c for _, g in pairs)
    return out


def average(x: list[dict]) -> dict[str, float]:
    return {k: round(st.mean(d[k] for d in x), 4) for k in x[0]}


def copied(rows: list[dict], got: list[dict], luna: dict[str, str]) -> dict[str, float]:
    """Does the model repeat its label maker's mistakes?"""
    pairs = [(r["label"], g["direct"], luna[r["id"]]) for r, g in zip(rows, got, strict=True)]
    missed = [(y, x, t) for y, x, t in pairs if t != y]
    return {"agrees_with_luna": st.mean(x == t for _, x, t in pairs),
            "luna_mistakes": len(missed),
            "gives_lunas_wrong_answer": st.mean(x == t for _, x, t in missed),
            "right_where_luna_is_wrong": st.mean(x == y for y, x, _ in missed),
            "right_where_luna_is_right": st.mean(x == y for y, x, t in pairs if t == y)}


def keep_luna(new: dict, old: dict) -> dict:
    """Without luna's private answers, carry over what was worked out when they were there."""
    for v, sets in new["versions"].items():
        for name, res in sets.items():
            was = old.get("versions", {}).get(v, {}).get(name, {})
            if "luna" not in res and "luna" in was:
                res["luna"] = was["luna"]
    return new


def main() -> dict:
    rows = load("locked")
    luna = {d["id"]: d["luna"] for d in map(json.loads, LUNA.read_text().splitlines())} if LUNA.exists() else None
    out = {"note": "Unplanned, worked out after the scores were seen. Averages over 10 repeats.",
           "questions": {"all": len(rows), "time_point": sum(r["time_point"] for r in rows),
                         **{c: sum(r["label"] == c for r in rows) for c in CLASSES}}, "versions": {}}
    for v in VERSIONS:
        out["versions"][v] = {}
        runs = {n: [json.loads((ROOT / f"results/runs/final/{v}-{n}-{s}.json").read_text()) for s in SEEDS]
                for n in (50, 250)}
        sets = {str(n): [r["answers"] for r in runs[n]] for n in runs}
        before = [r["first_stage"].get("job_before_labels") for r in runs[250] if r.get("first_stage")]
        if before and all(before):
            sets = {"before": before, **sets}
        for name, answers in sets.items():
            f1 = [100 * job_scores(rows, a)["macro_f1"] for a in answers]
            res = {"macro_f1_each": [round(x, 1) for x in f1], "macro_f1_sd": round(st.stdev(f1), 2),
                   **average([kinds(rows, a) for a in answers])}
            if luna:
                res["luna"] = average([copied(rows, a, luna) for a in answers])
            out["versions"][v][name] = res
    return out


if __name__ == "__main__":
    result = main()
    path = ROOT / "results/describe.json"
    result = keep_luna(result, json.loads(path.read_text()) if path.exists() else {})
    path.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
