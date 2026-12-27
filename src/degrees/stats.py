"""Intervals and p-values. Seeds are paired between versions; articles and seeds are both resampled."""

import numpy as np

from degrees import skills
from degrees.evaluate import CLASSES


def tables(rows: list[dict], runs: list[list[dict]]) -> tuple[np.ndarray, np.ndarray]:
    """Per seed and article: counts of (truth, answer), and (right both ways, fair questions)."""
    arts = {a: i for i, a in enumerate(sorted({r["article"] for r in rows}))}
    conf = np.zeros((len(runs), len(arts), 3, 3))
    both = np.zeros((len(runs), len(arts), 2))
    for s, got in enumerate(runs):
        for r, g in zip(rows, got, strict=True):
            if r["id"] != g["id"]:
                raise ValueError("answers and questions are in different orders")
            a = arts[r["article"]]
            conf[s, a, CLASSES.index(r["label"]), CLASSES.index(g["direct"])] += 1
            if not r["time_point"]:
                both[s, a] += (g["direct"] == r["label"] and
                               g["swapped"] == skills.FLIP[r["label"]], 1)
    return conf, both


def f1(conf: np.ndarray) -> np.ndarray:
    """Macro F1 from (..., 3, 3) counts."""
    hit = np.diagonal(conf, axis1=-2, axis2=-1)
    total = conf.sum(-1) + conf.sum(-2)
    return np.divide(2 * hit, total, out=np.zeros_like(hit), where=total > 0).mean(-1)


def share(both: np.ndarray) -> np.ndarray:
    return both[..., 0] / both[..., 1]


def compare(x: np.ndarray, y: np.ndarray, score, draws: int = 10_000, seed: int = 0) -> dict:
    """x minus y, averaged over seeds, with a 95% interval and two-sided p-value.

    x and y are (seeds, articles, ...) counts from the same seeds and articles.
    """
    rng = np.random.default_rng(seed)
    seeds, arts = x.shape[:2]
    flat_x, flat_y = x.reshape(seeds, arts, -1), y.reshape(seeds, arts, -1)
    shape = x.shape[2:]
    diff = score(x.sum(1)) - score(y.sum(1))
    boot = np.empty(draws)
    for i in range(0, draws, 500):
        n = min(500, draws - i)
        w = rng.multinomial(arts, np.full(arts, 1 / arts), size=n).astype(float)
        dx = np.einsum("da,sak->dsk", w, flat_x, optimize=True).reshape(n, seeds, *shape)
        dy = np.einsum("da,sak->dsk", w, flat_y, optimize=True).reshape(n, seeds, *shape)
        per_seed = score(dx) - score(dy)
        pick = rng.integers(0, seeds, size=(n, seeds))
        centre = per_seed.mean(1)
        # few seeds make plain resampling too narrow, so the seed part is widened to match
        boot[i : i + n] = centre + (np.take_along_axis(per_seed, pick, 1).mean(1) - centre) * (
            np.sqrt(seeds / (seeds - 1)))
    low, high = np.quantile(boot, [0.025, 0.975])
    tail = min((boot <= 0).sum(), (boot >= 0).sum())
    return {"gain": float(diff.mean()), "low": float(low), "high": float(high),
            "p": float(min(1.0, 2 * (tail + 1) / (draws + 1))), "by_seed": diff.tolist()}


def holm(p: dict[str, float]) -> dict[str, float]:
    """Corrected p-values for tests that are read together."""
    out, worst = {}, 0.0
    for i, (k, v) in enumerate(sorted(p.items(), key=lambda kv: kv[1])):
        worst = max(worst, min(1.0, v * (len(p) - i)))
        out[k] = worst
    return out
