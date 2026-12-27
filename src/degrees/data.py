"""Build the human questions from Evidence Inference 2.0.

A question is kept when all five hold:
1. the row is marked valid for both label and reasoning;
2. only the title and abstract are used (everything from the first BODY heading is cut);
3. an accepted evidence span appears in that text, ignoring case, spaces and punctuation;
4. every accepted label for the question agrees;
5. the text has 80 to 600 words.

Writes data/human_questions.json (IDs, labels, pools: safe to publish) and
data/private/human.jsonl (the same rows with text: never published).
"""

import csv
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from degrees.text import contains, words

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/evidence-inference/annotations"
SPLIT_SEED = 20261227
LOCKED_TRAIN_ARTICLES = 600
CLASSES = ["up", "down", "none"]
LABELS = {"-1": "down", "0": "none", "1": "up"}
_UNIT = r"(minute|hour|day|week|month|year|visit|time ?point|session|cycle)s?"
TIME_POINT = re.compile(
    r"^\W*((at|from|the|own|their|versus) )*baseline( (value|level|score|measurement|period|data|visit)s?)?\W*$"
    r"|\bbaseline\)?( \(BLF?\))?\W*$(?<!placebo at baseline)(?<!prisms at baseline)"
    r"|^\W*(before|prior to|pre(?!-))\b|^\W*pre-(yoga|consultation)\W*$"
    r"|^\W*(pre|post)-?(treatment|operative|operation|intervention|test|dose|training|exercise|surgery)(ly)?"
    r"( (value|level|score|measurement|period|phase|state|status|time)s?)?\W*$"
    r"|^\W*(at )?(enrol?lment|admission|study entry|randomi[sz]ation|recruitment|follow-?up)\W*$"
    r"|^\W*initial (value|level|measurement)s?\W*$"
    rf"|^[\s('\"]*(at |after |in )?(the )?((\d+|first|second|third|last)[ -]?{_UNIT}|{_UNIT} \d+)"
    r"( follow-?up)?( (after|of|post|following)( the)? ?(treatment|intervention|surgery|baseline|therapy"
    r"|follow-?up|randomi[sz]ation|enrol?lment|training|injection)?)?\W*$",
    re.IGNORECASE,
)


def is_time_point(comparator: str) -> bool:
    """True when B is a moment, not a treatment: swapping A and B would make no sense."""
    return bool(TIME_POINT.search(comparator))


def cut_abstract(raw: str) -> str:
    """Title and abstract of a released .abst file, with section names kept as short labels."""
    out, keep = [], False
    for line in raw.split("\n"):
        s = line.strip()
        m = re.match(r"^(TITLE|ABSTRACT|BODY)\b", s)
        if m:
            keep = m.group(1) != "BODY"
            if not keep:
                break
            head = re.sub(r"^(TITLE|ABSTRACT)[\s.:]*", "", s).strip(" .:")
            if head:
                out.append(head.capitalize() + ":")
            continue
        if keep and s:
            out.append(s)
    return "\n".join(out)


def build() -> list[dict]:
    csv.field_size_limit(10**9)
    split = {}
    for name in ("train", "validation", "test"):
        for x in (RAW / f"splits/{name}_article_ids.txt").read_text().split():
            split[x] = name
    text = {}
    for f in sorted((RAW / "abstracts").glob("PMC*.abst")):
        text[f.stem[3:]] = cut_abstract(f.read_text(encoding="utf-8", errors="replace"))
    with open(RAW / "prompts_merged.csv", encoding="utf-8") as fh:
        prompts = {r["PromptID"]: r for r in csv.DictReader(fh)}
    rows = defaultdict(list)
    with open(RAW / "annotations_merged.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["Valid Label"] == "True" and r["Valid Reasoning"] == "True":
                rows[r["PromptID"]].append(r)
    out = []
    for pid, rs in sorted(rows.items(), key=lambda kv: int(kv[0])):
        art = rs[0]["PMCID"]
        body = text.get(art)
        if art not in split or not body or not 80 <= words(body) <= 600:
            continue
        spans = sorted({r["Annotations"].strip() for r in rs if contains(body, r["Annotations"])})
        if not spans or len({r["Label Code"] for r in rs}) != 1:
            continue
        p = prompts[pid]
        out.append(
            {
                "id": pid,
                "article": art,
                "official": split[art],
                "label": LABELS[rs[0]["Label Code"]],
                "a": p["Intervention"].strip(),
                "b": p["Comparator"].strip(),
                "result": p["Outcome"].strip(),
                "time_point": is_time_point(p["Comparator"]) or is_time_point(p["Intervention"]),
                "evidence": spans,
                "text": body,
            }
        )
    train = sorted({r["article"] for r in out if r["official"] == "train"})
    random.Random(SPLIT_SEED).shuffle(train)
    locked = set(train[:LOCKED_TRAIN_ARTICLES])
    for r in out:
        r["pool"] = (
            "locked" if r["official"] == "test" or r["article"] in locked else r["official"]
        )
    return out


def write(rows: list[dict]) -> str:
    (ROOT / "data/private").mkdir(parents=True, exist_ok=True)
    with open(ROOT / "data/private/human.jsonl", "w") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    keep = ("id", "article", "official", "pool", "label", "time_point")
    public = json.dumps([{k: r[k] for k in keep} for r in rows], indent=0)
    (ROOT / "data/human_questions.json").write_text(public)
    return hashlib.sha256(public.encode()).hexdigest()


def load(pool: str | None = None) -> list[dict]:
    with open(ROOT / "data/private/human.jsonl") as fh:
        rows = [json.loads(x) for x in fh]
    out = [r for r in rows if pool in (None, r["pool"])]
    if not out:
        raise ValueError(f"no questions in a pool called {pool!r}")
    return out


if __name__ == "__main__":
    rows = build()
    print("sha256", write(rows))
    for key in ("official", "pool"):
        for name, n in Counter(r[key] for r in rows).items():
            sub = [r for r in rows if r[key] == name]
            print(key, name, n, "questions", len({r["article"] for r in sub}), "articles",
                  dict(Counter(r["label"] for r in sub)), "time point", sum(r["time_point"] for r in sub))
