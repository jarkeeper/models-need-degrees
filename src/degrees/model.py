"""The model. It answers with its own fill-in-the-blank output, so no new layers are added.

Each option is followed by one blank. The option whose blank most prefers "yes" over "no" wins.
"""

import random

import torch
import torch.nn.functional as F

MODEL = "thomas-sounack/BioClinical-ModernBERT-base"
REVISION = "c3648aa87af95837c809e6f0c5f85d08160db437"
MAX_TOKENS = 4096


def tokenizer():
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(MODEL, revision=REVISION)


def pretrained():
    from transformers import AutoModelForMaskedLM

    return AutoModelForMaskedLM.from_pretrained(MODEL, revision=REVISION, dtype=torch.float32)


class Encoder:
    """Questions to token ids. Raises rather than cutting anything off."""

    def __init__(self, tok):
        self.tok, self.cache = tok, {}
        self.yes, self.no = (tok(w, add_special_tokens=False).input_ids[0] for w in (" yes", " no"))

    def ids(self, text: str) -> list[int]:
        # a blank written in the source text must never be read as one of ours
        return self.tok(text.replace(self.tok.mask_token, " "), add_special_tokens=False).input_ids

    def body(self, text: str) -> list[int]:
        if text not in self.cache:
            self.cache[text] = self.ids(text)
        return self.cache[text]

    def question(self, q) -> list[int]:
        t = self.tok
        out = [t.cls_token_id, *self.ids(q.ask)]
        for o in q.options:
            out += [*self.ids(f"\n- {o}:"), t.mask_token_id]
        out += [t.sep_token_id, *self.body(q.text), t.sep_token_id]
        if len(out) > MAX_TOKENS:
            raise ValueError(f"{q.source} needs {len(out)} tokens")
        return out


def pad(rows: list[list[int]], pad_id: int, device) -> tuple[torch.Tensor, torch.Tensor]:
    n = max(map(len, rows))
    ids = torch.tensor([r + [pad_id] * (n - len(r)) for r in rows], device=device)
    mask = torch.tensor([[1] * len(r) + [0] * (n - len(r)) for r in rows], device=device)
    return ids, mask


def option_scores(model, enc: Encoder, rows: list[list[int]], device) -> list[torch.Tensor]:
    """One score per option for each question."""
    ids, mask = pad(rows, enc.tok.pad_token_id, device)
    hidden = model.model(input_ids=ids, attention_mask=mask).last_hidden_state
    where = (ids == enc.tok.mask_token_id).nonzero()
    logits = model.decoder(model.head(hidden[where[:, 0], where[:, 1]]))
    score = (logits[:, enc.yes] - logits[:, enc.no]).float()
    return [score[where[:, 0] == i] for i in range(len(rows))]


def question_loss(model, enc, rows, answers, device) -> torch.Tensor:
    got = option_scores(model, enc, rows, device)
    return torch.stack([F.cross_entropy(s[None], torch.tensor([a], device=device))
                        for s, a in zip(got, answers, strict=True)]).mean()


def blank_loss(model, enc, texts: list[str], rng: random.Random, device) -> torch.Tensor:
    """Ordinary fill-in-the-blank on the summary: 15% of tokens hidden."""
    t, rows, target = enc.tok, [], []
    for x in texts:
        body = enc.body(x)
        hide = set(rng.sample(range(len(body)), max(1, len(body) * 15 // 100)))
        rows.append([t.cls_token_id, *(t.mask_token_id if i in hide else w
                                       for i, w in enumerate(body)), t.sep_token_id])
        target.append([-100, *(w if i in hide else -100 for i, w in enumerate(body)), -100])
    ids, mask = pad(rows, t.pad_token_id, device)
    goal, _ = pad(target, -100, device)
    hidden = model.model(input_ids=ids, attention_mask=mask).last_hidden_state
    at = goal != -100
    return F.cross_entropy(model.decoder(model.head(hidden[at])).float(), goal[at])
