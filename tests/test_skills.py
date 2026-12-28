import random
from collections import Counter

import pytest

from degrees import data, skills
from degrees.label import PRIVATE, load_jsonl
from degrees.text import norm, sentences

TEXT = ("Drug X for pain.\nBackground:\nPain is common in many adults today.\nMethods:\n"
        "We gave 100 adults drug X or placebo for 4 weeks.\nResults:\n"
        "Pain was lower with drug X than with placebo (p = 0.01).\n"
        "Sleep quality was similar in both groups at 4 weeks (p = 0.40).\n"
        "A total of 12 adults left the trial before week 4.\nHeadache occurred in 5 adults in all.\n"
        "Conclusions:\nDrug X reduced pain in these adults over four weeks.")
F = {"id": "1-1", "pmid": "1", "a": "drug X", "b": "placebo", "result": "pain", "label": "down",
     "evidence": 7, "also": []}


def test_swapping_twice_returns_the_original():
    assert all(skills.FLIP[skills.FLIP[x]] == x for x in skills.FLIP)
    q = skills.job(F, TEXT, random.Random(0), swapped=True)
    assert q.options[q.answer] == skills.JOB_OPTIONS["up"]
    d = [skills.direction(F, TEXT, random.Random(0), s) for s in (False, True)]
    assert all(q.options[q.answer] == "placebo" for q in d)


def test_wrong_options_never_state_the_result():
    wrong = skills.distractors(F, TEXT)
    assert not any("reduced pain" in x or "Pain was lower" in x or x == "Drug X for pain." for x in wrong)
    assert len(wrong) >= 3


def test_statistics_rule_and_that_it_gives_nothing_away():
    assert [(p, real) for p, real, _ in skills.p_values(TEXT)] == [("p = 0.01", True), ("p = 0.40", False)]
    assert skills.p_values("Pain fell (p ≤ 0.05). Sleep rose (p = 0.6e-3). Both (p = 0.3 x 10-4).") == []
    q = skills.statistics(F, TEXT, random.Random(0))
    assert "pain" not in q.ask.lower() and "sleep" not in q.ask.lower()


def test_numbers_that_report_the_result_are_not_wrong_options():
    extra = "Pain averaged 2 with drug X versus 6 with placebo at the end."
    assert extra not in skills.distractors(F, TEXT.replace("Headache", extra + "\nHeadache"))
    f = {**F, "result": "BMI"}
    assert skills.states_result("BMI was lower with drug X than placebo.", f)


def test_shape_never_hints_at_the_answer():
    for label in ("up", "down", "none"):
        for seed in range(20):
            made = skills.skill_slots({**F, "label": label}, TEXT, seed)
            assert [len(q.options) for q in made] == [3, 2, 2, 2, 4]


def test_a_name_that_plays_two_parts_is_not_asked_about():
    other = {**F, "id": "1-2", "a": "placebo", "b": "drug X", "result": "sleep"}
    unclear = skills.unclear_names([F, other])["1"]
    assert unclear == {"placebo", "drugx"}
    asks = [skills.skill_slots(F, TEXT, s, unclear=unclear)[0].ask for s in range(20)]
    assert all('"pain"' in x for x in asks)


@pytest.fixture(scope="module")
def pilot():
    if not (PRIVATE / "pilot_findings.jsonl").exists():
        pytest.skip("no luna findings yet")
    texts = {r["pmid"]: r["text"] for r in load_jsonl(PRIVATE / "pilot_summaries.jsonl")}
    found = load_jsonl(PRIVATE / "pilot_findings.jsonl")
    return found, texts, skills.versions(found, texts, seed=1)


def test_versions_are_matched(pilot):
    _, _, v = pilot
    for block in range(5):
        base = [(q.source, len(q.options)) for q in v["skills"][block]]
        assert [(q.source, len(q.options)) for q in v["fake"][block]] == base
        assert [q.source for q in v["job"][block]] == [s for s, _ in base]
        assert [q.source for q in v["skills_no_find"][block]] == [s for s, _ in base]
        assert [q.text for q in v["job"][block]] == [q.text for q in v["skills"][block]]
    assert not any(q.kind == "find" for b in v["skills_no_find"] for q in b)
    assert [[q.source for q in b] for b in v["basics"]] == [[q.source for q in b] for b in v["skills"]]
    for k in (0, 1, 4):  # the shared lessons are word for word the same
        assert v["basics"][k] == v["skills"][k]
    assert {q.kind for k in (2, 3) for q in v["basics"][k]} == {"parts"}
    assert v["basics"][4] and not {"difference", "direction"} & {q.kind for b in v["basics"] for q in b}


def test_answers_are_balanced_over_positions_and_swaps(pilot):
    _, _, v = pilot
    for name in ("skills", "job", "fake"):
        for block in v[name]:
            for n in {len(q.options) for q in block}:
                pos = Counter(q.answer for q in block if len(q.options) == n)
                if sum(pos.values()) > 300:
                    assert max(pos.values()) / sum(pos.values()) < 1 / n + 0.08
    for name in ("skills", "job"):
        ab = [q.swapped for b in v[name] for q in b if q.kind in ("job", "difference", "direction", "find")]
        assert 0.45 < sum(ab) / len(ab) < 0.55


def test_every_find_question_is_fair(pilot):
    found, _texts, v = pilot
    by = {f["id"]: f for f in found}
    for q in (q for b in v["skills"] for q in b if q.kind == "find"):
        f, s = by[q.source], sentences(q.text)
        banned = {norm(s[i - 1]) for i in f["also"]} | {norm(s[0])}
        wrong = [o for i, o in enumerate(q.options) if i != q.answer]
        assert norm(q.options[q.answer]) == norm(s[f["evidence"] - 1])
        assert not banned & {norm(o) for o in wrong} and len(set(q.options)) == 4


def test_no_finding_comes_from_a_human_article(pilot):
    if not data.RAW.exists():
        pytest.skip("raw data not downloaded")
    human = {r["article"] for r in data.load()}
    assert not human & {r["pmc"] for r in load_jsonl(PRIVATE / "pubmed.jsonl")}
