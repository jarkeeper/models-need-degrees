"""The planned comparisons, fixed before the final runs. usage: analyse.py

The main result is macro F1 at 250 labels: six comparisons, corrected together. "Right both ways round" at
250 labels, and both scores at 50, are secondary: the same six, corrected within each group, with no claims.
Nothing is read until every planned run has finished or failed twice, and nothing is scored unless the
code, data, settings and rules are the ones that were locked. A repeat with any run missing is left out for
every version, and named.
"""

import json
import statistics as st
import tomllib

from lock import FILES, sha

from degrees import stats
from degrees.data import ROOT, load
from degrees.evaluate import job_scores
from degrees.model import REVISION

PAIRS = [("basics", "job_only"), ("basics", "same_text"), ("skills_first", "job_only"),
         ("skills_first", "same_text"), ("skills_first", "basics"), ("skills_first", "job_first")]
VERSIONS = {v for p in PAIRS for v in p}
OUTCOMES = {"macro_f1": (0, stats.f1), "both_ways": (1, stats.share)}
GROUPS = [("main", 250, "macro_f1"), ("secondary", 250, "both_ways"), ("secondary", 50, "macro_f1"),
          ("secondary", 50, "both_ways")]
FEWEST = 5  # whole repeats, or nothing is reported
USEFUL = 0.03  # the smallest gap that counts as a win


def claims(tests: dict[str, dict]) -> dict[str, bool]:
    """What may be said, from the main group only. See the table in PLAN.md."""
    def beats(x, y, sign=1):
        t = tests[f"{x} - {y}"]
        return sign * t["gain"] >= USEFUL and t["p_corrected"] < 0.05

    five = beats("skills_first", "job_only") and beats("skills_first", "same_text")
    return {"basics_help": beats("basics", "job_only") and beats("basics", "same_text"),
            "all_five_skills_help": five,
            "the_two_halves_of_the_job_add_to_basics": five and beats("skills_first", "basics"),
            "skills_beat_labelling_the_job": five and beats("skills_first", "job_first"),
            "labelling_the_job_beats_skills": beats("skills_first", "job_first", -1),
            "basics_have_no_useful_gain": tests["basics - job_only"]["high"] < USEFUL,
            "all_five_skills_have_no_useful_gain": tests["skills_first - job_only"]["high"] < USEFUL}


def read(cfg: dict, name: str) -> tuple[dict, list[int]]:
    """Every run of every whole repeat, after checking that each is the run that was planned."""
    if {v["name"] for v in cfg["versions"]} != VERSIONS:
        raise SystemExit("this config does not hold the five planned versions")
    lock = json.loads((ROOT / "results/lock.json").read_text())
    for k, f in FILES.items():
        if sha(f) != lock[k]:
            raise SystemExit(f"the {k} changed after they were locked")
    complete = ROOT / f"results/{name}_complete.json"
    if not complete.exists():
        raise SystemExit("the final runs are not complete")
    listed = json.loads(complete.read_text())
    key = lambda v, n, s: f"{v['name']}-{n}-{s}"
    planned = {key(v, n, s) for v in cfg["versions"] for n in cfg["labels"] for s in cfg["seeds"]}
    if set(listed["done"]) | set(listed["failed"]) != planned:
        raise SystemExit("the list of finished runs does not cover the plan")
    whole = [s for s in cfg["seeds"]
             if all(key(v, n, s) in listed["done"] for v in cfg["versions"] for n in cfg["labels"])]
    if len(whole) < FEWEST:
        raise SystemExit(f"only {len(whole)} whole repeats: too few to report")
    base = {"code_and_data": lock["code_and_data"], "revision": REVISION,
            **{k: v for k, v in cfg.items() if k not in ("versions", "seeds", "labels")}}
    runs = {}
    for v in cfg["versions"]:
        for n in cfg["labels"]:
            for s in whole:
                r = json.loads((ROOT / f"results/runs/{name}/{key(v, n, s)}.json").read_text())
                want = ({**base, "version": v}, v, n, s, cfg["test_pool"])
                if (r["made_by"], r["version"], r["labels"], r["seed"], r["pool"]) != want:
                    raise SystemExit(f"{key(v, n, s)} is not the planned run")
                runs[v["name"], n, s] = r
    return runs, whole


def average(scores: list[dict]) -> dict:
    return {k: st.mean(x[k] for x in scores) for k in scores[0]}


def main(name: str = "final") -> dict:
    cfg = tomllib.loads((ROOT / f"configs/{name}.toml").read_text())
    runs, whole = read(cfg, name)
    rows, names = load(cfg["test_pool"]), [v["name"] for v in cfg["versions"]]
    counts = {(v, n): stats.tables(rows, [runs[v, n, s]["answers"] for s in whole])
              for v in names for n in cfg["labels"]}
    out = {"repeats": whole, "left_out": sorted(set(cfg["seeds"]) - set(whole)), "main": {}, "secondary": {}}
    for group, n, outcome in GROUPS:
        which, score = OUTCOMES[outcome]
        tests = {f"{x} - {y}": stats.compare(counts[x, n][which], counts[y, n][which], score)
                 for x, y in PAIRS}
        for k, p in stats.holm({k: t["p"] for k, t in tests.items()}).items():
            tests[k]["p_corrected"] = p
        out[group][f"{outcome} at {n}"] = tests
    out["claims"] = claims(out["main"]["macro_f1 at 250"])

    out["averages"] = {v: {n: average([job_scores(rows, runs[v, n, s]["answers"]) for s in whole])
                           for n in cfg["labels"]} for v in names}
    first = {v: [runs[v, 250, s]["first_stage"] for s in whole] for v in names if v != "job_only"}
    out["before_human_labels"] = {v: average([job_scores(rows, f["job_before_labels"]) for f in fs])
                                  for v, fs in first.items()}
    out["skills_on_validation"] = {
        v: {"after_each_lesson": [average([f["skills_after_each_block"][i] for f in fs])
                                  for i in range(len(fs[0]["skills_after_each_block"]))],
            "after_250_labels": average([runs[v, 250, s]["skills"] for s in whole])}
        for v, fs in first.items()}
    (ROOT / f"results/{name}_comparisons.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
