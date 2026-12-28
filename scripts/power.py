"""Before any GPU time: how often would our test raise a false alarm, and how often would it catch a
real gain, with the real locked questions? usage: power.py  (four processes, under a minute)"""

import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from degrees import stats
from degrees.data import ROOT, load

# SPREAD is set so that repeats differ by 2.6 points on 600 questions, as the baseline's five runs with
# 250 labels did (results/baseline.json). It was 0.015, a guess, before the baseline.
ART, LAB, BASE, SPREAD, TRIES = None, None, 0.84, 0.022, 160


def runs(rng, right, easy, seeds):
    """(seeds, articles, 3, 3) counts. Models share which questions and articles are easy."""
    out = np.zeros((seeds, ART.max() + 1, 3, 3))
    for s in range(seeds):
        p = np.clip(right + rng.normal(0, SPREAD) + easy + rng.normal(0, 0.10, len(LAB)), 0, 1)
        ok = rng.random(len(LAB)) < p
        got = np.where(ok, LAB, (LAB + rng.integers(1, 3, len(LAB))) % 3)
        np.add.at(out[s], (ART, LAB, got), 1)
    return out


def trial(job):
    global ART, LAB
    if ART is None:
        rows = load("locked")
        ids = {a: i for i, a in enumerate(sorted({r["article"] for r in rows}))}
        ART = np.array([ids[r["article"]] for r in rows])
        LAB = np.array([stats.CLASSES.index(r["label"]) for r in rows])
    seed, gain, seeds = job
    rng = np.random.default_rng(seed)
    easy = rng.normal(0, 0.15, ART.max() + 1)[ART] + rng.normal(0, 0.15, len(ART))
    r = stats.compare(runs(rng, BASE + gain, easy, seeds), runs(rng, BASE, easy, seeds), stats.f1, 300)
    return r["p"], r["high"] - r["low"], r["gain"]


def main():
    grid = [(g, s) for s in (10,) for g in (0.0, 0.04, 0.06, 0.08, 0.1)]
    jobs = [(1000 * i + t, g, s) for i, (g, s) in enumerate(grid) for t in range(TRIES)]
    with ProcessPoolExecutor(4) as ex:
        got = list(ex.map(trial, jobs, chunksize=4))
    out = []
    for i, (g, s) in enumerate(grid):
        p, w, seen = zip(*got[i * TRIES : (i + 1) * TRIES], strict=True)
        out.append({"gain_put_in": g * 100, "average_f1_gain_points": round(float(np.mean(seen)) * 100, 2),
                    "seeds": s, "tries": TRIES,
                    "p_below_0.05": float(np.mean(np.array(p) < 0.05)),
                    "counted_as_a_win": float(np.mean((np.array(p) < 0.05 / 6) & (np.array(seen) >= 0.03))),
                    "interval_width_points": round(float(np.mean(w)) * 100, 2)})
        print(out[-1])
    (ROOT / "results/power.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
