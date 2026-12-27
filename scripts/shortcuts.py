"""Can a word-counting model with no understanding answer these? usage: shortcuts.py <name>

Trains on luna questions and tests on doctors' validation questions, as the real model will.
"""

import json
import random
import sys
from collections import Counter

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from degrees import skills
from degrees.data import ROOT, load
from degrees.label import PRIVATE, load_jsonl


def score(train, test) -> float:
    """Rank each question's options by words in the option, the question and their overlap."""
    def rows(qs):
        opt = [o for q in qs for o in q.options]
        ask = [q.ask + " || " + o for q in qs for o in q.options]
        y = [int(i == q.answer) for q in qs for i in range(len(q.options))]
        over = [[len(set(o.lower().split()) & set(q.ask.lower().split())) / max(1, len(o.split())),
                 len(o.split()) / 50] for q in qs for o in q.options]
        return opt, ask, np.array(over), y

    a, b = TfidfVectorizer(ngram_range=(1, 2), min_df=2), TfidfVectorizer(ngram_range=(1, 2), min_df=2)
    opt, ask, over, y = rows(train)
    x = hstack([a.fit_transform(opt), b.fit_transform(ask), over])
    m = LogisticRegression(max_iter=1000, class_weight="balanced").fit(x, y)
    opt, ask, over, _ = rows(test)
    p = m.decision_function(hstack([a.transform(opt), b.transform(ask), over]))
    hits, i = {}, 0
    fixed = len({q.options[q.answer] for q in test}) <= 3
    for q in test:
        ok = int(np.argmax(p[i : i + len(q.options)]) == q.answer)
        hits.setdefault(q.options[q.answer] if fixed else "all", []).append(ok)
        i += len(q.options)
    return float(np.mean([np.mean(v) for v in hits.values()]))  # each answer type counts equally


def main(name: str) -> None:
    texts = {r["pmid"]: r["text"] for r in load_jsonl(PRIVATE / f"{name}_summaries.jsonl")}
    found = [f for f in load_jsonl(PRIVATE / f"{name}_findings.jsonl")]
    random.Random(0).shuffle(found)
    v = skills.versions(found[:6000], texts, seed=0)
    print("what fills each slot", [dict(Counter(q.kind for q in b)) for b in v["skills"]])
    human = load("validation")
    tests = skills.skill_tests(human)
    out = {}
    for k in skills.SKILLS:
        train = [q for b in v["skills"] for q in b if q.kind == k]
        common = Counter(q.options[q.answer] for q in tests[k]).most_common(1)[0][1] / len(tests[k])
        out[k] = {"questions": len(tests[k]), "guessing": round(1 / skills.OPTIONS[k], 3),
                  "commonest_answer": round(common, 3), "word_counting": round(score(train, tests[k]), 3)}
    rng = random.Random(0)
    job = [skills.job(f, r["text"], rng) for r in human if (f := skills.from_human(r))]
    out["job, question only"] = {"questions": len(job), "guessing": 0.333, "word_counting": round(
        score([q for b in v["job"] for q in b], job), 3)}
    print(json.dumps(out, indent=1))
    (ROOT / f"results/shortcuts_{name}.json").write_text(json.dumps(out, indent=1))


main(sys.argv[1])
