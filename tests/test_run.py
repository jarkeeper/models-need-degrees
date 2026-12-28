"""The runner with a toy model and made-up questions: failures, second tries and locked scores."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import finish
import run

from degrees import lock

CONFIG = """test_pool = "{pool}"
seeds = [3]
labels = [50, 250]
batch = 32
label_batch = 16
versions = [
  {{ name = "job_only", first = "none", lr = 3e-05, epochs = 1 }},
]
"""


@pytest.fixture
def toy(tmp_path, monkeypatch):
    class Model:
        def to(self, _):
            return self

        def state_dict(self):
            return {}

        def load_state_dict(self, _):
            pass

    (tmp_path / "configs").mkdir()
    (tmp_path / "results").mkdir()
    monkeypatch.setattr(run, "ROOT", tmp_path)
    monkeypatch.setattr(lock, "ROOT", tmp_path)
    monkeypatch.setattr(lock, "fingerprint", lambda: "x")
    monkeypatch.setattr(lock, "current", lambda: {"code_and_data": "x", "settings": "y"})
    for name, fake in {"tokenizer": lambda: None, "Encoder": lambda _: None,
                       "load": lambda pool: [{"id": "1"}], "untrained": Model, "fit": lambda *a, **k: 1,
                       "pick_labels": lambda rows, n, seed: [n], "human_blocks": lambda rows, *_: rows,
                       "predict_job": lambda *_: [], "job_scores": lambda *_: {"macro_f1": 1.0},
                       "skill_scores": lambda *_: {}}.items():
        monkeypatch.setattr(run, name, fake)
    monkeypatch.setattr(run.skills, "skill_tests", lambda _: {})
    monkeypatch.setattr(run.torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(run.torch.cuda, "empty_cache", lambda: None)

    def go(pool="validation"):
        path = tmp_path / "configs/toy.toml"
        path.write_text(CONFIG.format(pool=pool))
        run.main(str(path))
        return tmp_path / "results/runs/toy"
    return go


def test_locked_runs_save_answers_but_no_scores(toy, tmp_path):
    (tmp_path / "results/lock.json").write_text(json.dumps(lock.current()))
    saved = json.loads((toy("locked") / "job_only-250-3.json").read_text())
    assert "answers" in saved and "scores" not in saved


def test_locked_questions_stay_shut_if_the_settings_changed(toy, tmp_path):
    (tmp_path / "results/lock.json").write_text(json.dumps({"code_and_data": "x", "settings": "older"}))
    with pytest.raises(SystemExit, match="not what was locked"):
        toy("locked")


def test_each_run_gets_its_own_two_tries(toy, tmp_path, monkeypatch):
    calls = []

    def fit(model, enc, blocks, *_, **__):  # 50 fails once, 250 fails always
        calls.append(blocks[0])
        if blocks[0] == 250 or calls.count(50) == 1 and blocks[0] == 50:
            raise RuntimeError("out of memory")
        return 1

    monkeypatch.setattr(run, "fit", fit)
    out = toy()
    with pytest.raises(SystemExit):
        finish.main("toy")  # one try each is not the end
    toy()
    toy()
    assert calls == [50, 250, 50, 250]
    assert (out / "job_only-50-3.json").exists() and not (out / "job_only-50-3.failed").exists()
    finish.main("toy")
    listed = json.loads((tmp_path / "results/toy_complete.json").read_text())
    assert listed == {"code_and_data": "x", "done": ["job_only-50-3"], "failed": ["job_only-250-3"]}


def test_a_run_that_kills_the_process_uses_up_its_tries(toy, monkeypatch):
    def killed(*_, **__):
        raise KeyboardInterrupt  # not an Exception, so nothing in the runner gets to record it

    monkeypatch.setattr(run, "fit", killed)
    for _ in range(2):  # 50 dies twice
        with pytest.raises(KeyboardInterrupt):
            toy()
    monkeypatch.setattr(run, "fit", lambda *a, **k: 1)
    out = toy()
    assert json.loads((out / "job_only-50-3.failed").read_text())["tries"] == 2
    assert (out / "job_only-250-3.json").exists()
