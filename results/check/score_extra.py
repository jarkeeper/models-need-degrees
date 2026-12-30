"""Score the extra runs again with separate code, written before any extra run had finished.

usage: score_extra.py    Uses none of the project's scoring or statistics code. Reads the raw answers, the doctors'
labels in data/human_questions.json and the method in EXTRA_CHECK.md, then compares with extra_comparisons.json.
"""

import json
import math
from pathlib import Path

import numpy as np
from scipy import stats as sp

ROOT = Path(__file__).parents[2]
KEY = {q["id"]: q for q in json.loads((ROOT / "data/human_questions.json").read_text())}
UP, DOWN, NONE = 0, 1, 2
CODE, TURNED = {"up": UP, "down": DOWN, "none": NONE}, np.array([DOWN, UP, NONE])


def where(version):
    return ("extra", version) if version[-3:] in ("_10", "_40") else ("final", version)


def answers(version, n, seed):
    folder, name = where(version)
    got = json.loads((ROOT / f"results/runs/{folder}/{name}-{n}-{seed}.json").read_text())["answers"]
    return [a["id"] for a in got], np.array([[CODE[a["direct"]], CODE[a["swapped"]]] for a in got])


def f1(truth, said, weight):
    """Macro F1 with a weight per question, by classes one at a time."""
    total = 0.0
    for c in (UP, DOWN, NONE):
        t, s = truth == c, said == c
        hit, n_t, n_s = weight @ (t & s), weight @ t, weight @ s
        total = total + 2 * hit / (n_t + n_s)
    return total / 3


def both(truth, said, weight, fair):
    ok = (said[:, 0] == truth) & (said[:, 1] == TURNED[truth]) & fair
    return (weight @ ok) / (weight @ fair)


def main():
    mine = json.loads((ROOT / "results/extra_comparisons.json").read_text())
    seeds, wrong, checked = mine["repeats"], 0, 0
    ids = answers("job_first", 50, seeds[0])[0]
    truth = np.array([CODE[KEY[i]["label"]] for i in ids])
    fair = np.array([not KEY[i]["time_point"] for i in ids])
    arts, art = np.unique([KEY[i]["article"] for i in ids], return_inverse=True)
    rng = np.random.default_rng(2026)
    draws = 2000
    weights = np.stack([np.bincount(rng.integers(0, len(arts), len(arts)), minlength=len(arts)) for _ in range(draws)])
    weights = weights[:, art].astype(float)
    one = np.ones((1, len(ids)))
    cache = {}

    def scores(version, n, outcome):
        if (version, n, outcome) not in cache:
            point, boot = [], []
            for s in seeds:
                order, said = answers(version, n, s)
                assert order == ids
                for w, out in ((one, point), (weights, boot)):
                    out.append(f1(truth, said[:, 0], w) if outcome == "macro_f1" else both(truth, said, w, fair))
            cache[version, n, outcome] = np.concatenate(point), np.stack(boot, 1)
        return cache[version, n, outcome]

    for v, by_n in mine["averages"].items():
        for n, a in by_n.items():
            for outcome in ("macro_f1", "both_ways"):
                checked += 1
                wrong += abs(scores(v, int(n), outcome)[0].mean() - a[outcome]) > 1e-9
    rule = {}
    for group in ("rule", "same_rule_other_outcomes", "others_uncorrected"):
        for title, tests in mine[group].items():
            outcome, n = title.split(" at ")
            for pair, t in tests.items():
                x, y = pair.split(" - ")
                (px, bx), (py, by) = scores(x, int(n), outcome), scores(y, int(n), outcome)
                d, b, k = px - py, bx - by, len(seeds)
                # variance from articles, plus variance from the few repeats
                error = b.mean(1).var(ddof=1) + d.var(ddof=1) / k
                part = d.var(ddof=1) / k
                df = error**2 / (part**2 / (k - 1) + (error - part) ** 2 / (len(arts) - 1))
                reach = sp.t.ppf(0.975, df) * math.sqrt(error)
                low, high = d.mean() - reach, d.mean() + reach
                checked += 1
                wrong += abs(d.mean() - t["gain"]) > 1e-9
                far = max(abs(low - t["low"]), abs(high - t["high"]))
                if far > 0.004:
                    print("interval differs by", round(100 * far, 2), "points:", title, pair)
                if group == "rule":
                    rule[pair] = d.mean(), 2 * sp.t.sf(abs(d.mean()) / math.sqrt(error), df), low, high
    print(checked, "averages and gaps checked,", wrong, "wrong")
    p, worst = {}, 0
    for i, (pair, (_, q, *_)) in enumerate(sorted(rule.items(), key=lambda kv: kv[1][1])):
        worst = max(worst, min(1, q * (len(rule) - i)))
        p[pair] = worst
    assert len(rule) == 6
    gap, _, low, high = rule["skills_first - same_text_40"]
    stands = bool(gap >= 0.03 and p["skills_first - same_text_40"] < 0.05)
    print(f"skills first over same text with 40 passes: {100 * gap:.3f} ({100 * low:.1f} to {100 * high:.1f}), "
          f"corrected p {p['skills_first - same_text_40']:.2g}. The claim stands: {stands}")
    assert stands == mine["claim_skills_beat_same_text_stands"] and not wrong


if __name__ == "__main__":
    main()
