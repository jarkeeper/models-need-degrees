"""Training. Every version goes through the same loop with the same number of examples and steps."""

import random
from contextlib import nullcontext

import torch

from degrees import skills
from degrees.model import Encoder, blank_loss, option_scores, question_loss


def precision(device):
    return torch.autocast("cuda", dtype=torch.bfloat16) if str(device) == "cuda" else nullcontext()


def seed_all(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)


def fit(model, enc: Encoder, blocks: list[list], lr: float, batch: int, seed: int, device,
        after_block=None, blanks: bool = False, micro: int = 16, log=None) -> int:
    """Train on each block in turn, shuffled inside the block, with one learning-rate schedule.

    Returns the number of steps. Only the order inside a block is random.
    """
    model.zero_grad(set_to_none=True)  # a run that failed half way may have left some behind
    seed_all(seed)
    rng = random.Random(seed)
    decay = [p for p in model.parameters() if p.requires_grad and p.ndim > 1]
    plain = [p for p in model.parameters() if p.requires_grad and p.ndim <= 1]
    opt = torch.optim.AdamW([{"params": decay, "weight_decay": 0.01},
                             {"params": plain, "weight_decay": 0.0}], lr=lr)
    total = sum(-(-len(b) // batch) for b in blocks)
    warm = max(1, total // 10)
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: min((s + 1) / warm, max(0.0, (total - s) / max(1, total - warm))))
    step = 0
    for n, block in enumerate(blocks):
        model.train()
        order = rng.sample(block, len(block))
        for i in range(0, len(order), batch):
            part = order[i : i + batch]
            part.sort(key=lambda q: len(q.text))  # similar lengths together, so less padding
            for j in range(0, len(part), micro):
                small = part[j : j + micro]
                with precision(device):
                    loss = (blank_loss(model, enc, [q.text for q in small], rng, device) if blanks
                            else question_loss(model, enc, [enc.question(q) for q in small],
                                               [q.answer for q in small], device))
                if not torch.isfinite(loss):
                    raise RuntimeError(f"loss is {loss.item()} at step {step}")
                (loss * len(small) / len(part)).backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            step += 1
            if log and step % 50 == 0:
                log(f"step {step}/{total} loss {loss.item():.3f}")
        if after_block:
            after_block(n, step)
    return step


def human_job(row: dict, rng, swapped: bool) -> skills.Question:
    f = {"id": row["id"], **{k: row[k] for k in ("a", "b", "result", "label")}}
    return skills.job(f, row["text"], rng, 0, swapped)


def pick_labels(rows: list[dict], n: int, seed: int) -> list[dict]:
    """The same human labels for every version with this seed. The 50 are the first of the 250."""
    if n > len(rows):
        raise ValueError(f"asked for {n} labels, only {len(rows)} exist")
    order = sorted(rows, key=lambda r: r["id"])
    random.Random(f"labels-{seed}").shuffle(order)
    return order[:n]


def human_blocks(rows: list[dict], epochs: int, seed: int) -> list[list[skills.Question]]:
    """One block per pass. Half the questions are swapped, never those against a time point."""
    rng, out = random.Random(f"human-{seed}"), []
    for _ in range(epochs):
        out.append([human_job(r, rng, not r["time_point"] and rng.random() < 0.5) for r in rows])
    return out


@torch.inference_mode()
def answer(model, enc: Encoder, questions: list[skills.Question], device, batch: int = 32) -> list[int]:
    """The option picked for each question, in the order given.

    Always in full precision. In half precision, rounding alone changed about 1% of answers between a
    trained model and an exact copy of it.
    """
    model.eval()
    rows = [enc.question(q) for q in questions]
    order = sorted(range(len(rows)), key=lambda i: len(rows[i]))
    out = [0] * len(rows)
    for i in range(0, len(order), batch):
        part = order[i : i + batch]
        got = option_scores(model, enc, [rows[k] for k in part], device)
        for k, s in zip(part, got, strict=True):
            out[k] = int(s.argmax())
    return out
