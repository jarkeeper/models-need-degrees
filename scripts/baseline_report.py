"""Step 5: how good is the job-only model, and what does it still get wrong? usage: baseline_report.py"""

import json
from collections import Counter

import numpy as np

from degrees.data import ROOT, load
from degrees.skills import FLIP

rows = {r["id"]: r for r in load("validation")}
out = {}
for name in ("baseline", "baseline_evidence"):
    for n in (50, 250, 1000):
        runs = [json.loads(p.read_text()) for p in sorted((ROOT / f"results/runs/{name}").glob(f"job_only-{n}-*.json"))]
        res = {"runs": len(runs)}
        for k in ("macro_f1", "both_ways"):
            x = [100 * r["scores"][k] for r in runs]
            res[k] = {"mean": round(float(np.mean(x)), 1), "spread": round(float(np.std(x, ddof=1)), 1),
                      "each": [round(v, 1) for v in x]}
        kinds, wrong, swap = Counter(), 0, 0
        for r in runs:
            for a in r["answers"]:
                q = rows[a["id"]]
                if a["direct"] != q["label"]:
                    wrong += 1
                    kinds["opposite direction" if FLIP[q["label"]] == a["direct"] and q["label"] != "none"
                          else "said a difference, there was none" if q["label"] == "none"
                          else "missed a real difference"] += 1
                elif not q["time_point"] and a["swapped"] != FLIP[q["label"]]:
                    swap += 1
        res["mistakes_per_run"] = {k: round(v / len(runs), 1) for k, v in kinds.items()}
        res["right_but_fails_the_swap_per_run"] = round(swap / len(runs), 1)
        res["seconds_per_run"] = round(float(np.mean([r["seconds"] for r in runs])))
        out[f"{name} {n}"] = res
print(json.dumps(out, indent=1))
(ROOT / "results/baseline.json").write_text(json.dumps(out, indent=1))
