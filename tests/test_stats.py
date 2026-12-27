import numpy as np
import pytest

from degrees import stats
from degrees.evaluate import job_scores

ROWS = [{"id": str(i), "article": str(i // 2), "label": ("up", "down", "none")[i % 3],
         "time_point": i % 10 == 0} for i in range(300)]


def fake_run(rng, skill, article_luck):
    """Answers that are right with a chance set by skill and by how easy the article is."""
    out = []
    for r in ROWS:
        ok = rng.random() < np.clip(skill + article_luck[int(r["article"])], 0, 1)
        d = r["label"] if ok else str(rng.choice(["up", "down", "none"]))
        out.append({"id": r["id"], "direct": d, "swapped": stats.skills.FLIP[d], "built": d})
    return out


def test_fast_scores_match_the_plain_ones():
    run = fake_run(np.random.default_rng(0), 0.6, np.zeros(150))
    conf, both = stats.tables(ROWS, [run])
    plain = job_scores(ROWS, run)
    assert stats.f1(conf.sum(1))[0] == pytest.approx(plain["macro_f1"])
    assert stats.share(both.sum(1))[0] == pytest.approx(plain["both_ways"])


def test_a_model_that_always_flips_cannot_win():
    run = [{"id": r["id"], "direct": "up", "swapped": "down", "built": "up"} for r in ROWS]
    assert job_scores(ROWS, run)["both_ways"] < 0.4


def test_false_alarms_and_real_gains():
    rng = np.random.default_rng(1)

    def trial(gain):
        luck = rng.normal(0, 0.15, 150)
        x, y = [], []
        for _ in range(10):
            s = rng.normal(0, 0.03, 2)  # each run is a little lucky or unlucky
            x.append(fake_run(rng, 0.6 + gain + s[0], luck))
            y.append(fake_run(rng, 0.6 + s[1], luck))
        got = stats.compare(stats.tables(ROWS, x)[0], stats.tables(ROWS, y)[0], stats.f1, draws=500)
        return got["p"] < 0.05

    alarms = sum(trial(0.0) for _ in range(150)) / 150
    assert alarms <= 0.10  # 5% is the target; 150 tries can wander this far
    assert sum(trial(0.15) for _ in range(20)) >= 18  # about 10 points of F1


def test_holm():
    got = stats.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert got == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})


def test_luck_of_the_seeds_alone_is_not_a_gain():
    """The whole error comes from seeds here, which plain resampling gets wrong."""
    rng, conf = np.random.default_rng(5), np.zeros((10, 40, 3, 3))
    conf[..., [0, 1, 2], [0, 1, 2]] = 80
    conf[..., 0, 1] = 20
    alarms = 0
    for _ in range(300):
        x, y = conf.copy(), conf.copy()
        shift = rng.normal(0, 4, 10)[:, None]
        x[..., 0, 0] += shift
        x[..., 0, 1] -= shift
        alarms += stats.compare(x, y, stats.f1, draws=300)["p"] < 0.05
    assert 0.02 <= alarms / 300 <= 0.085
