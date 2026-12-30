"""The extra check: same settings as the final runs, one shared first stage, and the rule as written."""

import json
import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import extra
import extra_score
import run
import torch

from degrees import lock, skills, stats

ROOT = Path(__file__).parents[1]


def test_only_the_passes_differ_from_the_final_runs():
    new, old = (tomllib.loads((ROOT / f"configs/{x}.toml").read_text()) for x in ("extra", "final"))
    assert {k: v for k, v in new.items() if k != "versions"} == {k: v for k, v in old.items() if k != "versions"}
    was = {v["name"]: v for v in old["versions"]}
    passes = {}
    for v in new["versions"]:
        base = was[v["name"].rsplit("_", 1)[0]]
        assert {**v, "name": 0, "epochs": 0} == {**base, "name": 0, "epochs": 0}
        passes[v["name"]] = v["epochs"]
    assert passes == {"same_text_40": 40, "same_text_10": 10, "job_only_10": 10}
    assert extra.shared(new["versions"][0]) == extra.shared(new["versions"][1])


@pytest.fixture
def toy(tmp_path, monkeypatch):
    """The rehearsal with a one-number model. Training adds the number of passes to it."""
    model = torch.nn.Linear(1, 1, bias=False)
    torch.nn.init.zeros_(model.weight)
    firsts = []

    def fit(m, enc, blocks, lr, batch, seed, device, blanks=False, after_block=None, **_):
        if blanks:
            firsts.append(seed)
            for _ in blocks:
                after_block()
        with torch.no_grad():
            m.weight += 100 if blanks else len(blocks)
        return sum(-(-len(b) // batch) for b in blocks)

    ids = [{"id": str(i)} for i in range(24)]
    for f in ("configs", "scripts", "results"):
        (tmp_path / f).mkdir()
    (tmp_path / "configs/rehearse_extra.toml").write_text((ROOT / "configs/rehearse_extra.toml").read_text())
    (tmp_path / "scripts/extra.py").write_text("x")
    monkeypatch.setattr(extra, "ROOT", tmp_path)
    monkeypatch.setattr(lock, "check", dict)
    monkeypatch.setattr(lock, "fingerprint", lambda: "code")
    monkeypatch.setattr(extra, "load", lambda _: ids)
    monkeypatch.setattr(extra, "skill_tests", lambda _: {})
    monkeypatch.setattr(extra, "Encoder", lambda _: None)
    monkeypatch.setattr(extra, "tokenizer", lambda: None)
    monkeypatch.setattr(run, "untrained", lambda: model)
    monkeypatch.setattr(run, "questions", lambda n, s, only: ([0] * n, {"job": [[0] * n] * 5}))
    monkeypatch.setattr(run, "pick_labels", lambda rows, n, seed: [0] * n)
    monkeypatch.setattr(run, "human_blocks", lambda rows, epochs, seed: [rows] * epochs)
    monkeypatch.setattr(run, "skill_scores", lambda *_: {})
    monkeypatch.setattr(run, "job_scores", lambda *_: {})
    monkeypatch.setattr(run, "predict_job", lambda m, *_: [
        {"id": r["id"], "direct": "up", "swapped": "down", "built": "up", "w": m.weight.item()} for r in ids])
    monkeypatch.setattr(run, "fit", fit)
    return tmp_path, firsts


def test_both_same_text_versions_start_from_one_saved_first_stage(toy):
    folder, firsts = toy
    extra.main("rehearse_extra")
    extra.finish("rehearse_extra")
    out = json.loads((folder / "results/rehearse_extra_complete.json").read_text())
    assert len(out["done"]) == 6 and not out["failed"] and list(out["weights"]) == ["same_text-3.pt"]
    assert firsts == [3]
    end = {k: json.loads((folder / f"results/runs/rehearse_extra/{k}.json").read_text())["answers"][0]["w"]
           for k in out["done"]}
    assert end == {"same_text_40-50-3": 103, "same_text_40-250-3": 103, "same_text_10-50-3": 102,
                   "same_text_10-250-3": 102, "job_only_10-50-3": 2, "job_only_10-250-3": 2}
    extra.main("rehearse_extra")  # everything is done, so nothing is trained again
    assert firsts == [3]


def test_a_missing_or_changed_run_is_noticed(toy):
    folder, _ = toy
    extra.main("rehearse_extra")
    f = folder / "results/runs/rehearse_extra/same_text_10-50-3.json"
    kept = f.read_text()
    f.unlink()
    with pytest.raises(SystemExit, match="1 still to do"):
        extra.verify("rehearse_extra")
    f.write_text(json.dumps({**(r := json.loads(kept)), "first_stage": {**r["first_stage"], "seconds": -1}}))
    with pytest.raises(SystemExit, match="shared first stage"):
        extra.verify("rehearse_extra")


def test_a_failed_run_gets_one_more_try_and_stops_nothing(toy, monkeypatch):
    folder, _ = toy
    real = run.human_blocks

    def sometimes(rows, epochs, seed):
        if epochs == 3 and len(rows) == 50:
            raise RuntimeError("no")
        return real(rows, epochs, seed)

    monkeypatch.setattr(run, "human_blocks", sometimes)
    for _ in range(3):
        extra.main("rehearse_extra")
    assert extra.verify("rehearse_extra")["failed"] == ["same_text_40-50-3"]
    assert json.loads((folder / "results/runs/rehearse_extra/same_text_40-50-3.failed").read_text())["tries"] == 2


@pytest.mark.parametrize(("gain", "p", "stands"), [(0.03, 0.049, True), (0.0299, 0.001, False), (0.05, 0.05, False),
                                                   (-0.05, 0.001, False)])
def test_the_rule(gain, p, stands):
    assert extra_score.decide({"skills_first - same_text_40": {"gain": gain, "p_corrected": p}}) is stands


@pytest.mark.parametrize(("harder", "stands"), [(0.75, True), (0.89, False)])
def test_the_rule_uses_the_40_pass_runs_and_six_comparisons(harder, stands, monkeypatch):
    rows = [{"id": str(i), "article": str(i // 3), "label": ("up", "down", "none")[i % 3], "time_point": False}
            for i in range(900)]
    rng, right = np.random.default_rng(0), {"same_text_40": harder, "skills_first": 0.9, "job_first": 0.95}

    def answers(p):
        for r in rows:
            d = r["label"] if rng.random() < p else str(rng.choice(["up", "down", "none"]))
            yield {"id": r["id"], "direct": d, "swapped": skills.FLIP[d]}

    names = ["job_only", "skills_first", "job_first", "same_text", "basics", "same_text_40", "same_text_10",
             "job_only_10"]
    counts = {(v, n): stats.tables(rows, [list(answers(right.get(v, 0.6))) for _ in range(5)])
              for v in names for n in (50, 250)}
    small = stats.compare
    monkeypatch.setattr(stats, "compare", lambda x, y, score: small(x, y, score, draws=500))
    out = extra_score.compare_all(counts, [50, 250])
    tests = out["rule"]["macro_f1 at 250"]
    assert len(tests) == 6 and "skills_first - same_text" not in tests
    assert out["claim_skills_beat_same_text_stands"] is stands


def test_a_rental_that_ends_early_names_what_is_missing(toy):
    folder, _ = toy
    extra.main("rehearse_extra")
    (folder / "results/runs/rehearse_extra/job_only_10-250-3.json").unlink()
    out = extra.verify("rehearse_extra", cut_short=True)
    assert out["missing"] == ["job_only_10-250-3"] and len(out["done"]) == 5
