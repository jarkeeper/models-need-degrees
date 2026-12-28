"""Record exactly what the final runs and their analysis use. usage: lock.py    Writes results/lock.json.

run.py and analyse.py refuse to touch the locked questions if the code, data or settings differ from this.
"""

import hashlib
import json
from pathlib import Path

from run import fingerprint

from degrees.data import ROOT
from degrees.label import PRIVATE

FILES = {"questions": PRIVATE / "human.jsonl", "settings": ROOT / "configs/final.toml",
         "analysis": ROOT / "scripts/analyse.py", "statistics": ROOT / "src/degrees/stats.py",
         "rules": ROOT / "PLAN.md"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    out = {"code_and_data": fingerprint(), **{k: sha(f) for k, f in FILES.items()}}
    (ROOT / "results/lock.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
