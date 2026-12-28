"""The planned comparisons, fixed before the final runs. usage: analyse.py <config name>

Skills first against four other versions, on two outcomes: eight tests at 250 labels are the main result
and are corrected together. The same eight at 50 labels are secondary and are corrected on their own.
Only whole seeds count: a seed with any run missing is left out for every version, and named.
"""

import json
import statistics as st
import sys
import tomllib

from degrees import stats
from degrees.data import ROOT, load
from degrees.evaluate import job_scores

CONTROLS = ["job_only", "fake_skills", "same_text"]
AGAINST = [*CONTROLS, "job_first"]
OUTCOMES = {"macro_f1": (0, stats.f1), "both_ways": (1, stats.share)}
FEWEST = 5  # whole seeds, or nothing is reported
USEFUL = 0.03


def claims(tests: dict[str, dict], outcome: str) -> dict:
    """What may be said about one outcome. See the table in PLAN.md."""
    def wins(other, sign=1):
        t = tests[f"{other} {outcome}"]
        return sign * t["gain"] > 0 and t["p_corrected"] < 0.05

    helps = all(wins(o) for o in CONTROLS)
    small = tests[f"job_only {outcome}"]["high"] < USEFUL
    out = {"skills_help": helps, "skills_beat_labelling_the_job": helps and wins("job_first"),
           "labelling_the_job_beats_skills": wins("job_first", -1), "no_useful_gain_over_job_only": small}
    return {**out, "cannot_tell_if_skills_help": not helps and not small}


def main(name: str) -> dict:
    cfg = tomllib.loads((ROOT / f"configs/{name}.toml").read_text())
    names = [v["name"] for v in cfg["versions"]]
    if set(names) != {"skills_first", *AGAINST}:
        raise SystemExit("this config does not hold the five planned versions")
    path = lambda v, n, s: ROOT / f"results/runs/{name}/{v}-{n}-{s}.json"
    whole = [s for s in cfg["seeds"] if all(path(v, n, s).exists() for v in names for n in cfg["labels"])]
    if len(whole) < FEWEST:
        raise SystemExit(f"only {len(whole)} whole seeds: too few to report")
    runs = {(v, n, s): json.loads(path(v, n, s).read_text())
            for v in names for n in cfg["labels"] for s in whole}
    if len({(r["made_by"]["code_and_data"], r["pool"]) for r in runs.values()}) != 1:
        raise SystemExit("the runs were made with different code, data or questions")
    for (v, n, s), r in runs.items():
        planned = next(x for x in cfg["versions"] if x["name"] == v)
        if (r["version"], r["labels"], r["seed"], r["pool"]) != (planned, n, s, cfg["test_pool"]):
            raise SystemExit(f"{v}-{n}-{s} is not the planned run")

    rows, out = load(cfg["test_pool"]), {"seeds": whole, "left_out": sorted(set(cfg["seeds"]) - set(whole))}
    counts = {(v, n): stats.tables(rows, [runs[v, n, s]["answers"] for s in whole])
              for v in names for n in cfg["labels"]}
    for n, label in ((250, "main_250"), (50, "secondary_50")):
        tests = {f"{o} {k}": stats.compare(counts["skills_first", n][i], counts[o, n][i], score)
                 for o in AGAINST for k, (i, score) in OUTCOMES.items()}
        for k, p in stats.holm({k: t["p"] for k, t in tests.items()}).items():
            tests[k]["p_corrected"] = p
        out[label] = {"tests": tests, "claims": {k: claims(tests, k) for k in OUTCOMES}}

    def average(scores):
        return {k: st.mean(x[k] for x in scores) for k in scores[0]}

    out["averages"] = {v: {n: average([job_scores(rows, runs[v, n, s]["answers"]) for s in whole])
                           for n in cfg["labels"]} for v in names}
    out["before_human_labels"] = {
        v: average([job_scores(rows, runs[v, 250, s]["first_stage"]["job_before_labels"]) for s in whole])
        for v in names if v != "job_only"}
    (ROOT / f"results/{name}_comparisons.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1]), indent=1))
