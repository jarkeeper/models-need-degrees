"""Compare luna with the two blind passes. usage: codex_agreement.py <name>"""

import json
import sys

from degrees.data import ROOT
from degrees.label import PRIVATE, load_jsonl
from degrees.review import codex

name = sys.argv[1]
one, two = codex(name)
rows = [f for f in load_jsonl(PRIVATE / f"{name}_findings.jsonl") if f["id"] in one and f["id"] in two]
pairs = [(f, one[f["id"]], two[f["id"]]) for f in rows]
clean = sum(x["answer"] == y["answer"] == f["label"] and x["parts_ok"] and y["parts_ok"]
            for f, x, y in pairs)
out = {"findings": len(rows), "both_passes_agree_with_luna_and_the_names": clean,
       "share": round(clean / len(rows), 4),
       "passes_agree_with_each_other": round(sum(x["answer"] == y["answer"] for _, x, y in pairs)
                                             / len(rows), 4)}
(ROOT / f"results/codex_{name}.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
