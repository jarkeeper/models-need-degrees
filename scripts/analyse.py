"""The planned comparisons. usage: analyse.py <config name>

Six tests at 250 labels are the main result and are corrected together. The same six at 50 labels are
secondary and are corrected on their own. Every planned run must exist, or nothing is reported.
"""

import json
import sys
import tomllib

from degrees import stats
from degrees.data import ROOT, load

AGAINST = {"job_only": "job only", "fake_skills": "fake skills", "job_first": "job first"}
OUTCOMES = {"macro_f1": (0, stats.f1), "both_ways": (1, stats.share)}


def main(name: str) -> None:
    cfg = tomllib.loads((ROOT / f"configs/{name}.toml").read_text())
    rows, made, out = load(cfg["test_pool"]), set(), {}

    def runs(version, labels):
        got = []
        for seed in cfg["seeds"]:
            r = json.loads((ROOT / f"results/runs/{name}/{version}-{labels}-{seed}.json").read_text())
            made.add((r["made_by"]["code_and_data"], r["pool"]))
            got.append(r["answers"])
        return stats.tables(rows, got)

    for labels in (250, 50):
        skills, tests = runs("skills_first", labels), {}
        for other in AGAINST:
            theirs = runs(other, labels)
            for outcome, (which, score) in OUTCOMES.items():
                tests[f"{other} {outcome}"] = stats.compare(skills[which], theirs[which], score)
        fixed = stats.holm({k: v["p"] for k, v in tests.items()})
        for k, v in tests.items():
            v["p_corrected"] = fixed[k]

        def wins(other, outcome, tests=tests):
            t = tests[f"{other} {outcome}"]
            return t["gain"] > 0 and t["p_corrected"] < 0.05

        claims = {}
        for outcome in OUTCOMES:
            helps = wins("job_only", outcome) and wins("fake_skills", outcome)
            claims[outcome] = {
                "skills_help": helps, "skills_beat_labelling_the_job": helps and wins("job_first", outcome),
                "no_useful_gain_over": [o for o in AGAINST if tests[f"{o} {outcome}"]["high"] < 0.03]}
        out["main_250" if labels == 250 else "secondary_50"] = {"tests": tests, "claims": claims}
    if len(made) != 1:
        raise SystemExit("the runs were made with different code, data or questions")
    (ROOT / f"results/{name}_comparisons.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
