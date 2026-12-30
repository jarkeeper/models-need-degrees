"""Score the extra runs once, by the rule in EXTRA_CHECK.md. usage: extra_score.py

The original runs are read again and stay as they were. Nothing is scored until every extra run has finished
or failed twice, or the machine is gone.
"""

import json
import statistics as st

import analyse
import extra
import gpu

from degrees import lock, stats
from degrees.data import ROOT, load
from degrees.evaluate import job_scores

MATCH = 0.01  # the rerun matches the original if their averages are this close
HARDER = {"same_text": "same_text_40"}  # the stand-in used in the six planned comparisons
OTHERS = [("same_text_10", "same_text"), ("same_text_40", "same_text_10"), ("job_only_10", "job_only"),
          ("same_text_40", "job_only"), ("same_text_10", "job_only_10"), ("basics", "job_only_10"),
          ("skills_first", "job_only_10"), ("job_first", "job_only_10")]


def decide(tests: dict[str, dict]) -> bool:
    """Does the claim that skills beat same text stand?"""
    t = tests["skills_first - same_text_40"]
    return t["gain"] >= analyse.USEFUL and t["p_corrected"] < 0.05


def gaps(counts: dict, pairs: list, n: int, outcome: str) -> dict[str, dict]:
    which, score = analyse.OUTCOMES[outcome]
    return {f"{x} - {y}": stats.compare(counts[x, n][which], counts[y, n][which], score) for x, y in pairs}


def compare_all(counts: dict, labels: list[int]) -> dict:
    out = {"rule": {}, "same_rule_other_outcomes": {}, "others_uncorrected": {}}
    for _, n, outcome in analyse.GROUPS:
        pairs = [(HARDER.get(x, x), HARDER.get(y, y)) for x, y in analyse.PAIRS]
        tests = gaps(counts, pairs, n, outcome)
        for k, p in stats.holm({k: t["p"] for k, t in tests.items()}).items():
            tests[k]["p_corrected"] = p
        main = (n, outcome) == (250, "macro_f1")
        out["rule" if main else "same_rule_other_outcomes"][f"{outcome} at {n}"] = tests
        out["others_uncorrected"][f"{outcome} at {n}"] = gaps(counts, OTHERS, n, outcome)
    main = out["rule"]["macro_f1 at 250"]
    out["claim_skills_beat_same_text_stands"] = decide(main)
    again = out["others_uncorrected"]["macro_f1 at 250"]["same_text_10 - same_text"]["gain"]
    out["rerun_matches_original"] = abs(again) <= MATCH
    return out


def main() -> dict:
    where = ROOT / "results/extra_comparisons.json"
    if where.exists():
        raise SystemExit("the extra runs have been scored, and that happens once")
    new_cfg, old_cfg = extra.settings("extra"), lock.settings("final")
    ended = ROOT / "results/extra_complete.json"
    if ended.exists():
        listed = json.loads(ended.read_text())
        if {k: v for k, v in listed.items() if k != "weights"} != extra.verify("extra"):
            raise SystemExit("the list of finished runs does not match the runs")
    elif gpu.STATE.exists():
        raise SystemExit("the machine is still there, so the runs may not have ended")
    else:  # the timer ended the rental first
        listed = extra.verify("extra", cut_short=True)
    old, whole = analyse.read(old_cfg, "final")
    new = {(v["name"], n, s): f"{v['name']}-{n}-{s}" for s, v, n in extra.plan(new_cfg)}
    whole = [s for s in whole if all(key in listed["done"] for (_, _, x), key in new.items() if x == s)]
    if len(whole) < analyse.FEWEST:
        raise SystemExit(f"only {len(whole)} whole repeats: too few to report")
    runs = {**old, **{k: json.loads((ROOT / f"results/runs/extra/{key}.json").read_text())
                      for k, key in new.items() if k[2] in whole}}
    rows, labels = load("locked"), new_cfg["labels"]
    names = sorted({v for v, _, _ in runs})
    counts = {(v, n): stats.tables(rows, [runs[v, n, s]["answers"] for s in whole]) for v in names for n in labels}
    out = {"repeats": whole, "left_out": sorted(set(new_cfg["seeds"]) - set(whole)), **compare_all(counts, labels)}
    out["averages"] = {v: {n: analyse.average([job_scores(rows, runs[v, n, s]["answers"]) for s in whole])
                           for n in labels} for v in names}
    first = lambda v: [job_scores(rows, runs[v, 250, s]["first_stage"]["job_before_labels"]) for s in whole]
    out["before_human_labels"] = {v: analyse.average(first(v)) for v in ("same_text", "same_text_10")}
    out["same_answers_as_original"] = {n: st.mean(
        a["direct"] == b["direct"] for s in whole
        for a, b in zip(runs["same_text", n, s]["answers"], runs["same_text_10", n, s]["answers"], strict=True))
        for n in labels}
    where.write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
