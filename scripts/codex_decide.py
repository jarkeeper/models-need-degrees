"""GPT 6.3 Astra settles the findings on the review page. usage: codex_decide.py <name>

It sees the summary, A, B and the result. It is not told what luna or the earlier passes answered.
"""

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from degrees.label import PRIVATE, RULES, numbered
from degrees.review import Review

MODEL, EFFORT, SIZE, PARALLEL = "gpt-6.3-astra", "xhigh", 2, 6
ANSWERS = ["up", "down", "none", "not_stated", "bad_parts"]
PROMPT = f"""You settle what medical trial summaries say. Work only from the text below. Do not run
commands, open files or search the web. Some of these are tricky. Think each one through: find every sentence
that mentions the result, check which groups it compares, and check which way the amount moved.

For every item, decide what the summary says happened to the result with treatment A compared with
treatment B.

{RULES}
- If the text says only "better" or "improved" and does not show which way the amount moved, answer
  "not_stated".
- "not_stated": the summary does not report how A and B compared on this result.
- "bad_parts": A, B or the result is misnamed or too vague to judge, or A and B are not two different
  treatments or groups.

Also write, for a reader who is not a doctor and does not want numbers:
- statement: one short sentence saying what the trial found, such as "People who took drug X had less
  pain than people who took a placebo." For "not_stated" or "bad_parts", say what the item tried to
  compare.
- reason: one short sentence saying why your answer is right, or what is wrong with the item.
Use everyday words. Explain or avoid medical terms and abbreviations. No numbers, no p-values, no
"A" or "B", and no em dashes.
- sure: false only for a real close call, where careful readers who follow the definitions above would
  split. Otherwise true.

Return one entry for every item id, using the ids exactly as given.

"""
FIELDS = {"id": {"type": "string"}, "answer": {"type": "string", "enum": ANSWERS},
          "statement": {"type": "string"}, "reason": {"type": "string"}, "sure": {"type": "boolean"}}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {
    "items": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                         "required": list(FIELDS), "properties": FIELDS}}}}


def batches(review: Review, ids: list[str]) -> list[tuple[str, list[str]]]:
    by, out = {}, []
    for i in ids:
        by.setdefault(review.findings[i]["pmid"], []).append(i)
    trials = list(by)
    for n in range(0, len(trials), SIZE):
        text, used = PROMPT, []
        for p in trials[n : n + SIZE]:
            text += f"=== Summary ===\n{numbered(review.summaries[p]['text'])[0]}\n\nItems\n"
            for i in by[p]:
                f = review.findings[i]
                text += f"- id {i} | A: {f['a']} | B: {f['b']} | Result: {f['result']}\n"
                used.append(i)
            text += "\n"
        out.append((text, used))
    return out


def ask(job: tuple[str, list[str]]) -> list[dict]:
    prompt, ids = job
    why = ""
    for _ in range(3):
        with tempfile.TemporaryDirectory(prefix="blind-") as tmp:
            schema, last = Path(tmp, "schema.json"), Path(tmp, "last.json")
            schema.write_text(json.dumps(SCHEMA))
            p = subprocess.run(
                ["codex", "exec", "--ephemeral", "--ignore-user-config", "--no-read-memories",
                 "--no-subagents", "--skip-git-repo-check", "-s", "read-only", "-C", tmp, "-m", MODEL,
                 "--effort", EFFORT, "--json", "--output-schema", str(schema), "-o", str(last), "-"],
                input=prompt, capture_output=True, text=True, timeout=900, check=False)
            used = [t for t in ("command_execution", "web_search", "mcp_tool_call", "file_change")
                    if f'"{t}"' in p.stdout]
            why = f"exit {p.returncode} tools {used} {p.stderr[-300:]}"
            if p.returncode == 0 and last.exists() and not used:
                got = json.loads(last.read_text())["items"]
                if sorted(x["id"] for x in got) == sorted(ids):
                    done = [json.loads(x) for x in p.stdout.splitlines() if "turn.completed" in x]
                    thought = sum(x["usage"]["reasoning_output_tokens"] for x in done)
                    return [{**x, "batch_thinking_tokens": thought} for x in got]
                why = "ids do not match"
    raise SystemExit("FAILED " + why)


def main(name: str) -> None:
    review = Review(name)
    jobs = batches(review, [x["id"] for x in review.items()])
    print(len(jobs), "batches", sum(len(i) for _, i in jobs), "items", flush=True)
    with ThreadPoolExecutor(PARALLEL) as ex:
        got = [x for part in ex.map(ask, jobs) for x in part]
    (PRIVATE / f"{name}_decided.json").write_text(json.dumps(got, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
