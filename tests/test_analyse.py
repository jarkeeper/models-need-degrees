"""The final analysis, run end to end on made-up answers with a known truth."""

import json
import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import analyse

from degrees import skills

FINAL = Path(__file__).parents[1] / "configs/final.toml"
ROWS = [{"id": str(i), "article": str(i // 3), "label": ("up", "down", "none")[i % 3],
         "time_point": i % 10 == 0} for i in range(900)]


def made_up(tmp_path, monkeypatch, right, skip=()):
    """One file per planned run. right is each version's chance of a right answer."""
    cfg, rng = tomllib.loads(FINAL.read_text()), np.random.default_rng(0)
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs/final.toml").write_text(FINAL.read_text())
    folder = tmp_path / "results/runs/final"
    folder.mkdir(parents=True)

    def answers(p):
        out = []
        for r in ROWS:
            d = r["label"] if rng.random() < p else str(rng.choice(["up", "down", "none"]))
            out.append({"id": r["id"], "direct": d, "swapped": skills.FLIP[d], "built": d})
        return out

    for v in cfg["versions"]:
        for n in cfg["labels"]:
            for s in cfg["seeds"]:
                if (v["name"], n, s) not in skip:
                    (folder / f"{v['name']}-{n}-{s}.json").write_text(json.dumps({
                        "made_by": {"code_and_data": "x"}, "pool": "locked", "version": v, "labels": n,
                        "seed": s, "answers": answers(right[v["name"]]),
                        "first_stage": {"job_before_labels": answers(0.3)}}))
    monkeypatch.setattr(analyse, "ROOT", tmp_path)
    monkeypatch.setattr(analyse, "load", lambda pool: ROWS)
    return folder


def test_known_gains_give_the_right_claims(tmp_path, monkeypatch):
    made_up(tmp_path, monkeypatch, {"skills_first": 0.75, "job_only": 0.6, "same_text": 0.6,
                                    "fake_skills": 0.3, "job_first": 0.9})
    out = analyse.main("final")
    assert len(out["main_250"]["tests"]) == 8 and out["left_out"] == []
    for c in out["main_250"]["claims"].values():
        assert c == {"skills_help": True, "skills_beat_labelling_the_job": False,
                     "labelling_the_job_beats_skills": True, "no_useful_gain_over_job_only": False,
                     "cannot_tell_if_skills_help": False}


def test_beating_only_the_fake_skills_is_not_help(tmp_path, monkeypatch):
    made_up(tmp_path, monkeypatch, {"skills_first": 0.6, "job_only": 0.6, "same_text": 0.6,
                                    "fake_skills": 0.3, "job_first": 0.6})
    for c in analyse.main("final")["main_250"]["claims"].values():
        assert not c["skills_help"] and not c["skills_beat_labelling_the_job"]


def test_a_seed_with_a_missing_run_is_left_out_for_every_version(tmp_path, monkeypatch):
    right = dict.fromkeys(["skills_first", "job_only", "same_text", "fake_skills", "job_first"], 0.6)
    folder = made_up(tmp_path, monkeypatch, right, skip={("same_text", 50, 7)})
    out = analyse.main("final")
    assert out["left_out"] == [7] and len(out["main_250"]["tests"]["job_only macro_f1"]["by_seed"]) == 9
    for s in (3, 4, 5, 6, 8):
        (folder / f"job_only-250-{s}.json").unlink()
    with pytest.raises(SystemExit, match="whole seeds"):
        analyse.main("final")


def test_the_final_config_is_the_pilots_choice_on_new_seeds():
    cfg = tomllib.loads(FINAL.read_text())
    pilot = {n: tomllib.loads((FINAL.parent / f"pilot_{n}.toml").read_text())["versions"]
             for n in ("small", "large")}
    want = {v["name"]: v for v in pilot["small"] if v["first"] == "none"} | {
        v["name"]: v for v in pilot["large"]}
    assert all(v == want[v["name"]] for v in cfg["versions"]) and len(cfg["versions"]) == 5
    assert cfg["test_pool"] == "locked" and len(cfg["seeds"]) == 10 and not {0, 1, 2} & set(cfg["seeds"])
