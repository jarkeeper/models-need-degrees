"""Summarise the pilot: scores, gaps between versions, skills learned and kept, and measured time.

usage: pilot_report.py    Writes results/pilot.json. Validation only, seeds 0 to 2, chosen settings.
"""

import json
import statistics as st
import tomllib

from degrees.data import ROOT
from degrees.evaluate import job_scores
from degrees.label import PRIVATE, load_jsonl

RUNS = ROOT / "results/runs"
SKILLS = ["parts", "statistics", "difference", "direction", "find"]
SCORES = ["macro_f1", "both_ways", "built_macro_f1"]


taught = {("skills_first", k) for k in SKILLS} | {("skills_no_find", k) for k in SKILLS[:4]}


def load(size: str) -> dict:
    """Seeds 0 and 1 of the small size come from the tuning runs with the same settings."""
    small = tomllib.loads((ROOT / "configs/pilot_small.toml").read_text())["versions"]
    tune = tomllib.loads((ROOT / "configs/pilot_tune.toml").read_text())["versions"]
    out = {}
    for v in small:
        kept = {k: x for k, x in v.items() if k != "name"}
        same = next(t["name"] for t in tune if {k: x for k, x in t.items() if k != "name"} == kept)
        for n in (50, 250):
            for seed in (0, 1, 2):
                folder, name = "pilot_small", v["name"]
                if size == "large" and v["first"] != "none":  # job only does not depend on the size
                    folder = "pilot_large"
                elif seed < 2:
                    folder, name = "pilot_tune", same
                run = json.loads((RUNS / folder / f"{name}-{n}-{seed}.json").read_text())
                assert run["seed"] == seed and run["labels"] == n
                out[v["name"], n, seed] = run
    return out


def points(values) -> dict:
    values = [100 * v for v in values]
    return {"mean": round(st.mean(values), 1), "sd": round(st.stdev(values), 1),
            "seeds": [round(v, 1) for v in values]}


def report(size: str) -> dict:
    runs = load(size)
    names = list(dict.fromkeys(k[0] for k in runs))
    rows = [x for x in load_jsonl(PRIVATE / "human.jsonl") if x["pool"] == "validation"]
    out = {"before_human_labels": {}, "scores": {}, "skills_first_minus": {}, "skills": {}, "minutes": {}}
    for n in (50, 250):
        get = lambda name, m, s, n=n: runs[name, n, s]["scores"][m]
        out["scores"][n] = {v: {m: points(get(v, m, s) for s in range(3)) for m in SCORES} for v in names}
        out["skills_first_minus"][n] = {
            v: {m: points(get("skills_first", m, s) - get(v, m, s) for s in range(3)) for m in SCORES[:2]}
            for v in names if v != "skills_first"}
    for v in names:
        rs = [runs[v, 250, s] for s in range(3)]
        out["minutes"][v] = {"first_stage": round(st.mean(r["first_stage"].get("seconds", 0) for r in rs) / 60, 1),
                             "labels_50": round(st.mean(runs[v, 50, s]["seconds"] for s in range(3)) / 60, 1),
                             "labels_250": round(st.mean(r["seconds"] for r in rs) / 60, 1)}
        curves = [r["first_stage"].get("skills_after_each_block") for r in rs]
        if all(curves):
            early = [job_scores(rows, r["first_stage"]["job_before_labels"]) for r in rs]
            out["before_human_labels"][v] = {m: points(e[m] for e in early) for m in SCORES}
            at = lambda i, k, curves=curves: round(100 * st.mean(c[i][k] for c in curves), 1)
            out["skills"][v] = {k: {"untrained": at(0, k), "after_its_block": at(i + 1, k) if (v, k) in taught else None,
                                    "end_of_first_stage": at(-1, k),
                                    "after_250_labels": round(100 * st.mean(r["skills"][k] for r in rs), 1)}
                                for i, k in enumerate(SKILLS)}
    return out


if __name__ == "__main__":
    out = {"note": "validation only; settings were chosen on seeds 0 and 1 at 3,000 findings",
           "3000_findings": report("small"), "30000_findings": report("large")}
    (ROOT / "results/pilot.json").write_text(json.dumps(out, indent=1))
    big = out["30000_findings"]
    for k, v in big["skills"]["skills_first"].items():
        print(k, v)
    for v, m in big["scores"][250].items():
        print(v, {k: x["mean"] for k, x in m.items()}, big["minutes"][v])
