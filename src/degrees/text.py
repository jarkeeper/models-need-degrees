"""Small text helpers shared by every step."""

import re

_ABBREV = "".join(rf"(?<!\b{x}\.)" for x in (
    "vs", "Vs", "VS", r"i\.e", r"e\.g", "et al", "No", "approx", "ca", "Dr", "Fig", "cf", "resp"))
_SPLIT = re.compile(_ABBREV + r"(?<=[.!?])\s+(?=[A-Z0-9(\[])")


def norm(s: str) -> str:
    """Lower case, letters and digits only. Used for every "is this text in that text" test."""
    return re.sub(r"\W+", "", s.lower())


def words(s: str) -> int:
    return len(s.split())


def sentences(s: str) -> list[str]:
    out = []
    for line in s.split("\n"):
        out += [p.strip() for p in _SPLIT.split(line) if p.strip()]
    return out


def contains(text: str, piece: str) -> bool:
    n = norm(piece)
    return bool(n) and n in norm(text)
