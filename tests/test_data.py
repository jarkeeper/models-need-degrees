import pytest

from degrees import data
from degrees.text import contains, words

pytestmark = pytest.mark.skipif(not data.RAW.exists(), reason="raw data not downloaded")


@pytest.fixture(scope="module")
def rows():
    return data.build()


def test_no_article_in_two_pools(rows):
    pools = {}
    for r in rows:
        assert pools.setdefault(r["article"], r["pool"]) == r["pool"]


def test_official_test_is_locked_and_validation_untouched(rows):
    assert all(r["pool"] == "locked" for r in rows if r["official"] == "test")
    assert all(r["pool"] == "validation" for r in rows if r["official"] == "validation")


def test_text_is_a_summary_with_its_evidence(rows):
    for r in rows:
        assert 80 <= words(r["text"]) <= 600
        assert r["evidence"] and all(contains(r["text"], e) for e in r["evidence"])


def test_build_is_repeatable(rows):
    assert [r["pool"] for r in data.build()] == [r["pool"] for r in rows]


def test_body_is_cut():
    raw = "TITLE.\nA trial\nABSTRACT.RESULTS:.\nIt went up.\nBODY.METHODS.\nsecret"
    assert data.cut_abstract(raw) == "A trial\nResults:\nIt went up."


def test_time_points():
    assert data.is_time_point("before treatment") and data.is_time_point("baseline")
    assert data.is_time_point("3 weeks after the intervention") and data.is_time_point("week 12")
    for when in ("post-treatment", "at 6-month follow-up", "12 months after randomization",
                 "at enrollment"):
        assert data.is_time_point(when)
    for treatment in ("placebo", "ribavirin for 24 weeks", "No breakfast before exercise",
                      "preoperative antibiotics", "≥65 years", "Pre-exercise meal"):
        assert not data.is_time_point(treatment)


def test_sentences_do_not_break_after_versus():
    from degrees.text import sentences
    assert len(sentences("Rates were 4% vs. 24% in all. Pain fell.")) == 2
    assert len(sentences("Dose was 2 mg (e.g. 10 days). Smith et al. 2004 agreed.")) == 2
