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
    r"(NCT|ISRCTN|ISRTCN|ACTRN|CTRI|ChiCTR|UMIN|DRKS|IRCT|\bNTR|Eudra[- ]?CT)"  # the registry
    r"\D{0,30}?"  # how it is introduced, such as ") number: "
    r"(\d[\d/-]*\d(?:N\d+)?)", re.IGNORECASE)


def numbers(text: str) -> set[str]:
    """Registry and digits only, however they are written. Matching too much only costs a lesson summary."""
    out = set()
    for registry, number in NUMBER.findall(text):
        registry = re.sub(r"[- ]", "", registry).upper().replace("ISRTCN", "ISRCTN")
        digits = re.sub(r"[/-]", "", number).upper()
        if registry == "EUDRACT":
            digits = digits[:10]  # the country part is often left off
        if len(digits) >= (3 if registry == "NTR" else 6):
            out.add(registry + digits)
    return out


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
