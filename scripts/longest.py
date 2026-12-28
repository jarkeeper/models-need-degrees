"""Can the GPU train on 16 copies of the longest question the pilot has? usage: longest.py"""

import json

import torch

from degrees.label import PRIVATE
from degrees.model import Encoder, blank_loss, pretrained, question_loss, tokenizer
from degrees.skills import Question
from degrees.train import precision

import random  # isort: skip

d = json.loads((PRIVATE / "longest.json").read_text())
tokens = d.pop("tokens")
q, enc, model = Question(**{**d, "options": tuple(d["options"])}), Encoder(tokenizer()), pretrained().to("cuda")
for kind in ("question", "blanks"):
    with precision("cuda"):
        loss = (question_loss(model, enc, [enc.question(q)] * 16, [q.answer] * 16, "cuda")
                if kind == "question" else blank_loss(model, enc, [q.text] * 16, random.Random(0), "cuda"))
    loss.backward()
    print(kind, tokens, "tokens, peak GB", round(torch.cuda.max_memory_allocated() / 1e9, 1), flush=True)
