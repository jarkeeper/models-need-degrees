"""The final analysis, run end to end on made-up answers with a known truth."""

import json
import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import analyse

from degrees import lock, skills

FINAL = Path(__file__).parents[1] / "configs/final.toml"
NAMES = ["job_only", "skills_first", "job_first", "same_text", "basics"]
ROWS = [{"id": str(i), "article": str(i // 3), "label": ("up", "down", "none")[i % 3],
         "time_point": i % 10 == 0} for i in range(900)]


@pytest.fixture
def made_up(tmp_path, monkeypatch):
    """Writes one file per planned run. right is each version's chance of a right answer."""
    def make(right, failed=()):
        cfg, rng = tomllib.loads(FINAL.read_text()), np.random.default_rng(0)
        folder = tmp_path / "results/runs/final"
        folder.mkdir(parents=True)
        (tmp_path / "configs").mkdir()
        (tmp_path / "configs/final.toml").write_text(FINAL.read_text())
        now = {"code_and_data": "x", "settings": "y"}
        (tmp_path / "results/lock.json").write_text(json.dumps(now))
        monkeypatch.setattr(analyse, "ROOT", tmp_path)
        monkeypatch.setattr(lock, "ROOT", tmp_path)
        monkeypatch.setattr(lock, "current", lambda: now)
        monkeypatch.setattr(lock, "fingerprint", lambda: "x")
        monkeypatch.setattr(lock, "load", lambda pool: ROWS)
        monkeypatch.setattr(analyse, "load", lambda pool: ROWS)

        def answers(p):
            out = []
            for r in ROWS:
                d = r["label"] if rng.random() < p else str(rng.choice(["up", "down", "none"]))
                out.append({"id": r["id"], "direct": d, "swapped": skills.FLIP[d], "built": d})
            return out

        for v in cfg["versions"]:
            made_by = lock.made_by(cfg, v, "x")
            for n in cfg["labels"]:
                for s in cfg["seeds"]:
                    run = f"{v['name']}-{n}-{s}"
                    if run in failed:
                        (folder / f"{run}.failed").write_text(json.dumps(
                            {"made_by": made_by, "labels": n, "seed": s, "tries": 2}))
                        continue
                    (folder / f"{run}.json").write_text(json.dumps({
                        "made_by": made_by, "pool": "locked", "version": v, "labels": n, "seed": s,
                        "steps": v["epochs"] * -(-n // 16),
                        "answers": answers(right[v["name"]]), "skills": {"parts": 0.5},
                        "first_stage": {} if v["first"] == "none" else {
                            "steps": 4690, "job_before_labels": answers(0.3),
                            "skills_after_each_block": [{"parts": 0.4}, *[{"parts": 0.9}] * 5]}}))
        (tmp_path / "results/final_complete.json").write_text(json.dumps(lock.verify("final")))
        return tmp_path / "results"
    return make


def true_claims(out):
    return {k for k, v in out["claims"].items() if v}


def test_basics_that_help_and_a_job_that_wins(made_up):
    made_up({"job_only": 0.6, "same_text": 0.6, "basics": 0.75, "skills_first": 0.85, "job_first": 0.95})
    out = analyse.main()
    assert [len(t) for g in ("main", "secondary") for t in out[g].values()] == [6] * 4
    assert true_claims(out) == {"basics_help", "all_five_skills_help", "labelling_the_job_beats_skills",
                                "the_job_lessons_beat_more_basics"}


def test_basics_alone_can_beat_all_five(made_up):
    made_up({"job_only": 0.6, "same_text": 0.6, "basics": 0.9, "skills_first": 0.75, "job_first": 0.75})
    assert true_claims(analyse.main()) == {"basics_help", "all_five_skills_help", "basics_alone_beat_all_five"}


def test_skills_that_only_work_because_of_the_job_do_not_count_as_basics(made_up):
    made_up({"job_only": 0.6, "same_text": 0.6, "basics": 0.6, "skills_first": 0.8, "job_first": 0.8})
    assert true_claims(analyse.main()) == {"all_five_skills_help", "the_job_lessons_beat_more_basics",
                                           "basics_have_no_useful_gain"}


def test_a_real_gap_under_three_points_is_not_a_win():
    t = {"gain": 0.02, "p_corrected": 0.001, "high": 0.028}
    assert not any(analyse.claims({f"{x} - {y}": {**t, "high": 0.05} for x, y in analyse.PAIRS}).values())


def test_a_repeat_with_a_failed_run_is_left_out_for_every_version(made_up):
    made_up(dict.fromkeys(NAMES, 0.6), failed=["same_text-50-7"])
    out = analyse.main()
    assert out["left_out"] == [7]
    assert len(out["main"]["macro_f1 at 250"]["basics - job_only"]["by_seed"]) == 9


def test_too_few_whole_repeats_report_nothing(made_up):
    made_up(dict.fromkeys(NAMES, 0.6), failed=[f"basics-250-{s}" for s in range(3, 9)])
    with pytest.raises(SystemExit, match="too few"):
        analyse.main()


def test_nothing_is_read_before_the_runs_are_complete(made_up):
    results = made_up(dict.fromkeys(NAMES, 0.6))
    (results / "runs/final/basics-250-3.json").unlink()
    with pytest.raises(SystemExit, match="1 still to do"):
        analyse.main()


@pytest.mark.parametrize("change", [{"evidence_only": True}, {"code_and_data": "other"}, {"batch": 64}])
@pytest.mark.parametrize("run", ["basics-250-3.json", "basics-250-4.failed"])
def test_a_run_or_a_failure_from_another_setup_is_refused(made_up, change, run):
    f = made_up(dict.fromkeys(NAMES, 0.6), failed=["basics-250-4"]) / "runs/final" / run
    r = json.loads(f.read_text())
    f.write_text(json.dumps({**r, "made_by": {**r["made_by"], **change}}))
    with pytest.raises(SystemExit, match="not the planned run"):
        analyse.main()


@pytest.mark.parametrize("change", [{"answers": []}, {"steps": 1}, {"pool": "validation"},
                                    {"first_stage": {}}])
def test_a_damaged_run_is_refused(made_up, change):
    f = made_up(dict.fromkeys(NAMES, 0.6)) / "runs/final/basics-250-3.json"
    f.write_text(json.dumps({**json.loads(f.read_text()), **change}))
    with pytest.raises((SystemExit, KeyError)):
        analyse.main()


def test_scoring_needs_the_list_of_finished_runs_and_happens_once(made_up):
    results = made_up(dict.fromkeys(NAMES, 0.6))
    listed = (results / "final_complete.json").read_text()
    (results / "final_complete.json").unlink()
    with pytest.raises(SystemExit, match="missing or does not match"):
        analyse.main()
    (results / "final_complete.json").write_text(listed)
    analyse.main()
    with pytest.raises(SystemExit, match="happens once"):
        analyse.main()


def test_the_final_config_cannot_be_pointed_at_other_questions(made_up):
    made_up(dict.fromkeys(NAMES, 0.6))
    f = lock.ROOT / "configs/final.toml"
    f.write_text(f.read_text().replace('"locked"', '"validation"'))
    with pytest.raises(SystemExit, match="nothing else"):
        analyse.main()


def test_changed_code_data_settings_or_rules_are_refused(made_up, monkeypatch):
    made_up(dict.fromkeys(NAMES, 0.6))
    monkeypatch.setattr(lock, "current", lambda: {"code_and_data": "x", "settings": "changed"})
    with pytest.raises(SystemExit, match="not what was locked: settings"):
        analyse.main()


def test_the_final_config_is_the_pilots_choice_on_new_seeds():
    cfg = tomllib.loads(FINAL.read_text())
    pilot = {n: tomllib.loads((FINAL.parent / f"pilot_{n}.toml").read_text())["versions"]
             for n in ("small", "large")}
    want = {v["name"]: v for v in pilot["small"] if v["first"] == "none"} | {
        v["name"]: v for v in pilot["large"]}
    want["basics"] = {**want["skills_first"], "name": "basics", "first": "basics"}  # not tuned on its own
    assert [v["name"] for v in cfg["versions"]] == NAMES and all(v == want[v["name"]] for v in cfg["versions"])
    assert cfg["test_pool"] == "locked" and len(cfg["seeds"]) == 10 and not {0, 1, 2} & set(cfg["seeds"])
