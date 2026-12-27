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


def test_statistics_rule():
    got = {s[:5]: real for s, real, _ in skills.p_sentences(TEXT)}
    assert got == {"Pain ": True, "Sleep": False}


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


def test_answers_are_balanced_over_positions_and_swaps(pilot):
    _, _, v = pilot
    for name in ("skills", "job", "fake"):
        for block in v[name]:
            for n in {len(q.options) for q in block}:
                pos = Counter(q.answer for q in block if len(q.options) == n)
                if sum(pos.values()) > 300:
                    assert max(pos.values()) / sum(pos.values()) < 1 / n + 0.08
    for name in ("skills", "job"):
        ab = [q.swapped for b in v[name] for q in b if q.kind in ("job", "difference", "direction")]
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
