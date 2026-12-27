"""Two blind Codex reviews of luna's findings.

usage: codex_review.py <summaries.jsonl> <findings.jsonl> <output name>   (all under data/private)

Codex sees the numbered summary and the names of A, B and the result. It never sees luna's answer,
luna's evidence, or the other pass. Each batch is a fresh session in an empty folder, and any batch
in which Codex ran a command or searched the web is rejected.
"""

import json
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from degrees.label import PRIVATE, RULES, load_jsonl, numbered

MODEL, EFFORT, PER_BATCH, PARALLEL = "gpt-6.3-astra", "xhigh", 5, 6
PROMPT = f"""You are checking comparisons against medical trial summaries. Work only from the text
below. Do not run commands, open files or search the web.

For every item, decide what the summary says happened to the result with treatment A compared with
treatment B.

{RULES}
- "not_stated": the summary does not report how A and B compared on this result.
- If the text says only "better" or "improved" and does not show which way the amount moved, answer
  "not_stated".

Think each one through: find every sentence that mentions the result, check which groups it compares,
and check which way the amount moved.

Also give:
- evidence: the number of the one sentence that best supports your answer, or 0 if not stated.
- parts_ok: false if A, B or the result is misnamed, is too vague to identify, is not a treatment or
  group (for example a time point), or if the phrase itself gives away the answer. Otherwise true.
- problem: a few words when parts_ok is false, otherwise an empty string.

Return one entry for every item id, using the ids exactly as given.

"""
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["items"],
    "properties": {"items": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["id", "answer", "evidence", "parts_ok", "problem"],
        "properties": {"id": {"type": "string"},
                       "answer": {"type": "string", "enum": ["up", "down", "none", "not_stated"]},
                       "evidence": {"type": "integer"}, "parts_ok": {"type": "boolean"},
                       "problem": {"type": "string"}}}}}}


def batches(summaries: list[dict], findings: list[dict], seed: int) -> list[tuple[str, list[str]]]:
    """(prompt, ids) for each batch. Only A, B and the result are copied from a finding."""
    rng, by = random.Random(seed), {}
    for f in findings:
        by.setdefault(f["pmid"], []).append({k: f[k] for k in ("id", "a", "b", "result")})
    rows = [s for s in summaries if s["pmid"] in by]
    rng.shuffle(rows)
    out = []
    for i in range(0, len(rows), PER_BATCH):
        text, ids = PROMPT, []
        for s in rows[i : i + PER_BATCH]:
            text += f"=== Summary ===\n{numbered(s['text'])[0]}\n\nItems\n"
            items = by[s["pmid"]]
            rng.shuffle(items)
            for f in items:
                text += f"- id {f['id']} | A: {f['a']} | B: {f['b']} | Result: {f['result']}\n"
                ids.append(f["id"])
            text += "\n"
        out.append((text, ids))
    return out


def run(job: tuple[Path, str, list[str]]) -> str:
    dest, prompt, ids = job
    if dest.exists():
        return "kept"
    for _ in range(2):
        with tempfile.TemporaryDirectory(prefix="blind-") as tmp:
            schema, last = Path(tmp, "schema.json"), Path(tmp, "last.json")
            schema.write_text(json.dumps(SCHEMA))
            p = subprocess.run(
                ["codex", "exec", "--ephemeral", "--ignore-user-config", "--no-read-memories",
                 "--no-subagents", "--skip-git-repo-check", "-s", "read-only", "-C", tmp,
                 "-m", MODEL, "--effort", EFFORT, "--json",
                 "--output-schema", str(schema), "-o", str(last), "-"],
                input=prompt, capture_output=True, text=True, timeout=900, check=False)
            used = [t for t in ("command_execution", "web_search", "mcp_tool_call", "file_change")
                    if f'"{t}"' in p.stdout]
            why = f"exit {p.returncode} tools {used} {p.stderr[-300:]}"
            if p.returncode == 0 and last.exists() and not used:
                got = json.loads(last.read_text())["items"]
                if sorted(x["id"] for x in got) == sorted(ids):
                    dest.write_text(json.dumps(got))
                    return "done"
                why = "ids do not match"
    return "FAILED " + why


def main() -> None:
    summaries, findings = (load_jsonl(PRIVATE / a) for a in sys.argv[1:3])
    name, jobs = sys.argv[3], []
    folder = PRIVATE / f"codex_{name}"
    folder.mkdir(exist_ok=True)
    for n in (1, 2):
        jobs += [(folder / f"pass{n}_{i:03d}.json", *b)
                 for i, b in enumerate(batches(summaries, findings, seed=1000 + n))]
    if len(sys.argv) > 4:
        jobs = jobs[: int(sys.argv[4])]
    with ThreadPoolExecutor(PARALLEL) as ex:
        for j, r in zip(jobs, ex.map(run, jobs), strict=True):
            print(j[0].name, len(j[2]), r, flush=True)


if __name__ == "__main__":
    main()
