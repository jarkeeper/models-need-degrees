"""Ask a model every test question and keep the raw answers. Scores are made from these later."""

import random

from sklearn.metrics import f1_score

from degrees import skills
from degrees.data import CLASSES

WORD = {v: k for k, v in skills.JOB_OPTIONS.items()}


def predict_job(model, enc, rows: list[dict], device) -> list[dict]:
    """For each question: the direct answer, the answer to the swapped question (as given, not
    flipped back) and the answer built from the model's own two skill answers."""
    from degrees.train import answer, human_job

    asks, rng = [], random.Random(0)
    for r in rows:
        f = {"id": r["id"], **{k: r[k] for k in ("a", "b", "result")}}
        # direction() needs a label only to mark the right option, which is not used here
        asks += [human_job(r, rng, False), human_job(r, rng, True),
                 skills.difference({**f, "label": "up"}, r["text"], rng),
                 skills.direction({**f, "label": "up"}, r["text"], rng)]
    got = answer(model, enc, asks, device)
    picked = [q.options[g] for q, g in zip(asks, got, strict=True)]
    out = []
    for i, r in enumerate(rows):
        direct, swapped, differs, higher = picked[4 * i : 4 * i + 4]
        built = "none" if differs == "no clear difference" else "up" if higher == r["a"] else "down"
        out.append({"id": r["id"], "direct": WORD[direct], "swapped": WORD[swapped], "built": built})
    return out


def macro_f1(truth: list[str], got: list[str]) -> float:
    return float(f1_score(truth, got, labels=CLASSES, average="macro", zero_division=0))


def job_scores(rows: list[dict], got: list[dict]) -> dict[str, float]:
    if [r["id"] for r in rows] != [g["id"] for g in got]:
        raise ValueError("answers and questions are in different orders")
    y = [r["label"] for r in rows]
    fair = [(r, g) for r, g in zip(rows, got, strict=True) if not r["time_point"]]
    both = [g["direct"] == r["label"] and g["swapped"] == skills.FLIP[r["label"]] for r, g in fair]
    return {"macro_f1": macro_f1(y, [g["direct"] for g in got]),
            "both_ways": sum(both) / len(both),
            "built_macro_f1": macro_f1(y, [g["built"] for g in got])}


def skill_scores(model, enc, tests: dict[str, list], device, keep: list | None = None) -> dict[str, float]:
    """Share right, with each kind of answer counting equally where answers are fixed phrases.

    The option picked for every question is added to keep, so odd scores can be explained later.
    """
    from degrees.train import answer

    out, raw = {}, {}
    for name, qs in tests.items():
        hits, got = {}, answer(model, enc, qs, device)
        raw[name] = "".join(map(str, got))
        for q, g in zip(qs, got, strict=True):
            kind = q.options[q.answer] if name in ("parts", "statistics", "difference") else "all"
            hits.setdefault(kind, []).append(g == q.answer)
        out[name] = sum(sum(v) / len(v) for v in hits.values()) / len(hits)
    if keep is not None:
        keep.append(raw)
    return out
