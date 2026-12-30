"""The unplanned breakdown of mistakes, on answers small enough to count by hand."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import describe

ROWS = [{"id": str(i), "label": y, "time_point": i == 4} for i, y in enumerate(["up", "down", "none", "up", "up"])]


def answers(*pairs):
    return [{"id": str(i), "direct": d, "swapped": s, "built": d} for i, (d, s) in enumerate(pairs)]


def test_each_mistake_is_counted_once():
    got = describe.kinds(ROWS, answers(("down", "up"), ("none", "none"), ("up", "down"), ("up", "up"), ("up", "up")))
    assert got["mistakes"] == 3
    assert (got["opposite_direction"], got["missed_a_real_difference"], got["said_a_difference_there_was_none"]) == (1, 1, 1)
    assert got["right_but_fails_the_swap"] == 1  # question 4 compares with a time point, so it is left out
    assert got["swap_consistent_right_or_wrong"] == 0.75


def test_copying_counts_only_where_luna_is_wrong():
    luna = {"0": "down", "1": "down", "2": "up", "3": "up", "4": "up"}
    got = describe.copied(ROWS, answers(("down", "up"), ("down", "up"), ("none", "none"), ("up", "down"), ("up", "down")), luna)
    assert got["luna_mistakes"] == 2
    assert got["gives_lunas_wrong_answer"] == 0.5 and got["right_where_luna_is_wrong"] == 0.5
    assert got["right_where_luna_is_right"] == 1


def test_answers_in_another_order_are_refused():
    with pytest.raises(ValueError):
        describe.kinds(ROWS, answers(*[("up", "down")] * 5)[::-1])


def test_a_rerun_without_lunas_answers_keeps_that_part():
    old = {"versions": {"basics": {"50": {"mistakes": 1, "luna": {"luna_mistakes": 2}}}}}
    new = {"versions": {"basics": {"50": {"mistakes": 3}, "250": {"mistakes": 4}}}}
    assert describe.keep_luna(new, old)["versions"]["basics"] == {
        "50": {"mistakes": 3, "luna": {"luna_mistakes": 2}}, "250": {"mistakes": 4}}
