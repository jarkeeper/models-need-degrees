"""Step 4: can the real model learn at all, how fast is it, and how much memory does it use?

usage: gpu_check.py    Uses training questions only.
"""

import dataclasses
import json
import random
import time

import torch

from degrees.data import ROOT, load
from degrees.model import Encoder, pretrained, tokenizer
from degrees.train import answer, fit, human_job

rng, enc = random.Random(0), Encoder(tokenizer())
rows = random.Random(1).sample(load("train"), 832)
qs = [human_job(r, rng, False) for r in rows]
few, unseen, many = qs[:32], qs[32:320], qs[320:832]


def right(model, some) -> float:
    return round(sum(g == q.answer for g, q in zip(answer(model, enc, some, "cuda"), some, strict=True))
                 / len(some), 3)


out = {"gpu": torch.cuda.get_device_name(), "torch": torch.__version__}
model = pretrained().to("cuda")
out["untrained_on_unseen"] = right(model, unseen)
fit(model, enc, [few] * 30, 3e-5, 16, 0, "cuda")
out["memorised_32"] = right(model, few)
torch.save(model.state_dict(), "/tmp/check.pt")
again = pretrained().to("cuda")
again.load_state_dict(torch.load("/tmp/check.pt", weights_only=True))
out["reload_gives_same_answers"] = answer(again, enc, unseen, "cuda") == answer(model, enc, unseen, "cuda")
del again

model = pretrained().to("cuda")
torch.cuda.reset_peak_memory_stats()
torch.cuda.synchronize()
start = time.time()
fit(model, enc, [many], 3e-5, 32, 0, "cuda")
torch.cuda.synchronize()
out["train_questions_per_second"] = round(len(many) / (time.time() - start), 1)
out["peak_memory_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 1)
out["after_one_pass_of_512_on_unseen"] = right(model, unseen)
start = time.time()
answer(model, enc, unseen, "cuda")
out["answer_questions_per_second"] = round(len(unseen) / (time.time() - start), 1)

model = pretrained().to("cuda")
answers = [q.answer for q in many]
rng.shuffle(answers)
fit(model, enc, [[dataclasses.replace(q, answer=a) for q, a in zip(many, answers, strict=True)]] * 2,
    3e-5, 32, 0, "cuda")
out["scrambled_answers_on_unseen"] = right(model, unseen)
print(json.dumps(out, indent=1))
(ROOT / "results/gpu_check.json").write_text(json.dumps(out, indent=1))
