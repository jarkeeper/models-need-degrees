"""Lesson summaries that share a trial number with a doctors' question, so may report the same trial.

usage: python -m degrees.linked    Writes data/linked_trials.json: PubMed IDs only, safe to publish.
Every article behind a doctors' question is searched in full. Papers with no trial number cannot be checked.
"""

import json
import re

from degrees.data import RAW, ROOT, load
from degrees.label import PRIVATE, load_jsonl

FILE = ROOT / "data/linked_trials.json"
NUMBER = re.compile(
    r"NCT\s?\d{8}|ISRCTN\s?\d{6,8}|ACTRN\s?\d{14}|CTRI/\d{4}/\d+/\d+|ChiCTR[-\w]*\d{6,}|UMIN\s?\d{9}"
    r"|DRKS\s?\d{8}|IRCT\w*\d{8,}|(?:NTR|EudraCT)\W{0,3}\d{3,4}[-\d]*", re.IGNORECASE)


def numbers(text: str) -> set[str]:
    return {re.sub(r"[\s:]", "", x).upper() for x in NUMBER.findall(text)}


def main() -> None:
    articles, theirs = {r["article"] for r in load()}, {}
    for a in articles:
        for folder, end in (("txt_files", "txt"), ("xml_files", "nxml"), ("abstracts", "abst")):
            f = RAW / folder / f"PMC{a}.{end}"
            if f.exists():
                for x in numbers(f.read_text(errors="replace")):
                    theirs.setdefault(x, set()).add(a)
    linked = {r["pmid"] for r in load_jsonl(PRIVATE / "full_summaries.jsonl")
              if numbers(r["text"]) & set(theirs)}
    FILE.write_text(json.dumps(sorted(linked, key=int)))
    print(len(linked), "lesson summaries share a trial number with a doctors' question")


if __name__ == "__main__":
    main()
