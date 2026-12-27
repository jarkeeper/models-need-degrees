"""Uses the real tokenizer with a tiny untrained model, so it runs on a laptop."""

import random

import pytest

torch = pytest.importorskip("torch")

from degrees import skills
from degrees.data import load
from degrees.model import Encoder, tokenizer
from degrees.train import answer, fit, human_blocks, human_job, pick_labels

TEXT = "Pain was {} with drug X than with placebo. Sleep was the same in both groups."


@pytest.fixture(scope="module")
def enc():
    return Encoder(tokenizer())


def tiny():
    from transformers import ModernBertConfig, ModernBertForMaskedLM

    torch.manual_seed(0)
    return ModernBertForMaskedLM(ModernBertConfig(
        vocab_size=50368, hidden_size=64, intermediate_size=128, num_hidden_layers=2,
        num_attention_heads=4, attn_implementation="sdpa"))


def toy(n):
    rng, out = random.Random(0), []
    for i in range(n):
        label = ("up", "down")[i % 2]
        f = {"id": str(i), "a": "drug X", "b": "placebo", "result": "pain", "label": label}
        out.append(skills.job(f, TEXT.format("higher" if label == "up" else "lower") + f" Trial {i}.", rng))
    return out


def test_memorises_and_reloads(enc, tmp_path):
    qs, model = toy(32), tiny()
    fit(model, enc, [qs] * 40, 3e-3, 16, 0, "cpu")
    got = answer(model, enc, qs, "cpu")
    assert sum(g == q.answer for g, q in zip(got, qs, strict=True)) >= 31
    torch.save(model.state_dict(), tmp_path / "m.pt")
    again = tiny()
    again.load_state_dict(torch.load(tmp_path / "m.pt", weights_only=True))
    assert answer(again, enc, qs, "cpu") == got
    assert answer(again, enc, qs[::-1], "cpu", batch=5) == got[::-1]  # batching changes nothing


def test_blanks_train(enc):
    assert fit(tiny(), enc, [toy(8)] * 2, 1e-3, 4, 0, "cpu", blanks=True) == 4


def test_one_blank_per_option_and_nothing_cut(enc):
    rows = load("validation")
    qs = [human_job(r, random.Random(0), False) for r in rows]
    qs += [q for v in skills.skill_tests(rows).values() for q in v]
    longest = 0
    for q in qs:
        ids = enc.question(q)  # raises if too long
        longest = max(longest, len(ids))
        assert ids.count(enc.tok.mask_token_id) == len(q.options)
        assert ids[-1 - len(enc.body(q.text)) : -1] == enc.body(q.text)
    assert longest < 4096


def test_human_labels_are_shared_and_nested():
    rows = load("train")
    a, b = pick_labels(rows, 250, 3), pick_labels(rows, 250, 3)
    assert a == b and pick_labels(rows, 250, 4) != a
    assert pick_labels(rows, 50, 3) == a[:50]
    blocks = human_blocks(a, 4, 3)
    time_points = {r["id"] for r in a if r["time_point"]}
    assert not any(q.swapped and q.source in time_points for bl in blocks for q in bl)
    assert {r["id"] for r in a}.isdisjoint({r["id"] for r in load("locked")})
