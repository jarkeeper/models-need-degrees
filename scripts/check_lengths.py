"""Build every question the pilot will use and check that none is too long. usage: check_lengths.py [sizes]

Also writes the longest one to data/private/longest.json, for the memory test on the GPU.
"""

import json
import sys

from run import questions

from degrees.label import PRIVATE
from degrees.model import MAX_TOKENS, Encoder, tokenizer

enc, longest = Encoder(tokenizer()), (0, None)
for size in map(int, sys.argv[1:] or ["3000", "30000"]):
    for seed in (0, 1, 2):
        _, made = questions(size, seed)
        seen = {q for blocks in made.values() for b in blocks for q in b}
        size_of = lambda q: len(q.text) + len(q.ask) + sum(map(len, q.options))
        top = max((len(enc.question(q)), i, q) for i, q in  # tokens track characters, so the top 300 do
                  enumerate(sorted(seen, key=size_of, reverse=True)[:300]))
        print(size, seed, len(seen), "questions, longest", top[0], "of", MAX_TOKENS, flush=True)
        if top[0] > longest[0]:
            longest = (top[0], top[2])
q = longest[1]
(PRIVATE / "longest.json").write_text(json.dumps(
    {"tokens": longest[0], **{k: getattr(q, k) for k in q.__dataclass_fields__}}))
