"""Ask gpt-6-luna for labels, with a spending cap that cannot be passed.

Two jobs:
  ask      a doctor's question (A, B, result) about a summary: used only to score luna
  extract  every finding in a summary: the raw material for skill and job questions

Sentences are numbered in the prompt and luna answers with numbers, so quoted evidence is always
word for word from the summary.
"""

import hashlib
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

from degrees.data import ROOT, is_time_point
from degrees.text import norm, sentences

MODEL = "gpt-6-luna"
PRICE = {"standard": (0.10, 0.50), "batch": (0.05, 0.25)}  # dollars per million tokens in, out
CAP = 25.00
PRIVATE = ROOT / "data/private"
LEDGER = PRIVATE / "spend.jsonl"
_lock = threading.Lock()

RULES = """Definitions
- "up": the result was clearly higher, longer or more frequent with A than with B.
- "down": the result was clearly lower, shorter or less frequent with A than with B.
- "none": the text reports no statistically significant or no clear difference between A and B.
- Judge the amount of the result itself, not whether the change is good. Less pain is "down".
- A difference counts as clear only if the text calls it significant, gives a p-value below 0.05,
  gives a 95% interval that excludes no effect, or states the difference plainly as a finding.
  If the text gives numbers but says the difference was not significant, answer "none".
- Keep A and B in the order given. "Higher in B than in A" means "down"."""

ASK = f"""You read the summary of a medical trial and answer one question about it: compared with
treatment B, what happened to the result with treatment A? Use only the summary.

{RULES}

Give the number of the one sentence that best supports the answer."""

EXTRACT = f"""You read the summary of a medical trial and list its findings. A finding compares two
treatments or groups, A and B, on one result, and the summary says how they compared.

{RULES}

How to list findings
- List up to 5 findings that the summary clearly reports. If there are none, return an empty list.
- Skip aims, plans, background, other studies, and results with no stated comparison.
- Skip changes over time within one group. B must be a treatment or group, never a time point.
- Name A, B and the result as short phrases that make sense on their own, using the summary's words.
  Spell out what "group 1" or "the intervention" was. Never put the answer in these phrases: write
  "pain score", not "reduction in pain score" and not "lower pain score".
- A and B must be two specific, different treatments or groups of people. Skip prediction models,
  "all groups", "each other" and "other groups".
- One result per finding. Do not join results that could move in different directions.
- If the text says only "better" or "improved" and does not show whether the amount of the result
  went up or down, skip it. An improved symptom score can be a lower number.
- Cover different results, and include "none" findings as readily as "up" and "down" ones.
- "evidence" is the number of the one sentence that best reports the finding, from the results if
  possible. "also" lists every other sentence that states or gives away the same finding, including
  the title and the conclusion."""

ANSWER = {"type": "string", "enum": ["up", "down", "none"]}
ASK_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["evidence", "answer"],
    "properties": {"evidence": {"type": "integer"}, "answer": ANSWER},
}
EXTRACT_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["findings"],
    "properties": {"findings": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["a", "b", "result", "evidence", "also", "answer"],
        "properties": {
            "a": {"type": "string"}, "b": {"type": "string"}, "result": {"type": "string"},
            "evidence": {"type": "integer"},
            "also": {"type": "array", "items": {"type": "integer"}},
            "answer": ANSWER}}}},
}
P_VALUE = re.compile(r"\bp(?:[ -]?values?)?\s*(=|<|>|≤|≥|⩽|⩾)\s*(0?\.\d+)(?![\d.]|\s*[x×*e]\s*[-−]?\d)", re.I)


class CapReached(RuntimeError):
    pass


def numbered(text: str) -> tuple[str, list[str]]:
    s = sentences(text)
    return "\n".join(f"[{i}] {x}" for i, x in enumerate(s, 1)), s


def request(kind: str, row: dict, effort: str) -> dict:
    """The exact request body. The same body is used for live and batch calls."""
    body, _ = numbered(row["text"])
    if kind == "ask":
        system, schema = ASK, ASK_SCHEMA
        user = f"Summary:\n{body}\n\nA: {row['a']}\nB: {row['b']}\nResult: {row['result']}"
    else:
        system, schema = EXTRACT, EXTRACT_SCHEMA
        user = f"Summary:\n{body}"
    return {
        "model": MODEL, "store": False, "max_output_tokens": 3000,
        "reasoning": {"effort": effort},
        "input": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "text": {"format": {"type": "json_schema", "name": kind, "strict": True, "schema": schema}},
    }


def recipe(kind: str, effort: str) -> dict:
    """What is needed to repeat a labelling run."""
    sample = request(kind, {"text": "T.", "a": "", "b": "", "result": ""}, effort)
    return {"model": MODEL, "effort": effort, "kind": kind, "date": datetime.now(UTC).isoformat(),
            "prompt_sha256": hashlib.sha256(json.dumps(sample, sort_keys=True).encode()).hexdigest()}


def spent() -> float:
    if not LEDGER.exists():
        return 0.0
    return sum(json.loads(x)["usd"] for x in LEDGER.read_text().splitlines())


def promised() -> float:
    """Money held for batches that were sent and not yet charged, read from disk by every process."""
    usd = 0.0
    for state in PRIVATE.glob("*/batches.json"):
        for n, part in enumerate(json.loads(state.read_text())):
            if not (state.parent / f"out_{n}.jsonl").exists():
                usd += part["rows"] * part.get("per_row", 0.00025) * 1.25
    return usd


def cost(tokens_in: int, tokens_out: int, tier: str) -> float:
    i, o = PRICE[tier]
    return (tokens_in * i + tokens_out * o) / 1e6


class Budget:
    """Holds money back before each call, so parallel calls cannot pass the cap together."""

    def __init__(self, cap: float = CAP):
        self.cap, self.used, self.held = cap, spent(), promised()

    def hold(self, usd: float) -> None:
        with _lock:
            if self.used + self.held + usd > self.cap:
                raise CapReached(f"${self.used:.2f} spent; this would pass ${self.cap:.2f}")
            self.held += usd

    def settle(self, held: float, usd: float, note: str) -> None:
        with _lock:
            self.held -= held
            self.used += usd
            PRIVATE.mkdir(parents=True, exist_ok=True)
            with open(LEDGER, "a") as fh:
                fh.write(json.dumps({"usd": usd, "note": note}) + "\n")


def client():
    from openai import OpenAI

    if "OPENAI_API_KEY" not in os.environ:
        for line in (ROOT / ".env").read_text().splitlines():
            if line.startswith("OPENAI_API_KEY="):
                os.environ["OPENAI_API_KEY"] = line.split("=", 1)[1].strip()
    return OpenAI(max_retries=10, timeout=120)


def run_live(kind: str, rows: list[dict], effort: str, budget: Budget, note: str) -> list[dict]:
    """Label rows now, 24 at a time. Returns raw outputs in the order of rows."""
    one = caller(kind, effort, budget, note)
    with ThreadPoolExecutor(24) as ex:
        return list(ex.map(one, rows))


def run_saved(kind: str, rows: list[dict], effort: str, budget: Budget, note: str, path: Path,
              threads: int = 48) -> dict[str, dict | None]:
    """Label rows now, writing each answer to path as it lands. Run again to fill in what is missing.

    Answers made with another prompt or setting are refused rather than mixed in.
    """
    made_by = recipe(kind, effort)["prompt_sha256"]
    done = {}
    if path.exists():
        for x in path.read_text().splitlines():
            try:
                r = json.loads(x)
            except json.JSONDecodeError:  # a line cut short by a crash
                continue
            if r["prompt_sha256"] != made_by:
                raise ValueError(f"{path} holds answers from another prompt")
            done[r["pmid"]] = r["out"]
    left = [r for r in rows if r["pmid"] not in done]
    one, errors, start = caller(kind, effort, budget, note), 0, time.time()
    with open(path, "a") as fh, ThreadPoolExecutor(threads) as ex:
        fh.write("\n" if done else "")
        jobs = {ex.submit(one, r): r["pmid"] for r in left}
        for n, job in enumerate(as_completed(jobs), 1):
            try:
                got = job.result()
                if got["ok"]:
                    done[jobs[job]] = got["out"]
                    fh.write(json.dumps({"pmid": jobs[job], "prompt_sha256": made_by,
                                         "out": got["out"]}, ensure_ascii=False) + "\n")
                else:
                    errors += 1
            except CapReached:
                ex.shutdown(cancel_futures=True)
                raise
            except Exception as e:
                errors += 1
                print("lost one:", type(e).__name__, str(e)[:120], flush=True)
                if errors > 200:
                    ex.shutdown(cancel_futures=True)
                    raise
            if n % 500 == 0:
                fh.flush()
                print(time.strftime("%H:%M:%S"), n, "of", len(left), "errors", errors,
                      f"spent ${budget.used:.2f}, about {(time.time() - start) / n * (len(left) - n) / 60:.0f} min left",
                      flush=True)
    return done


def caller(kind: str, effort: str, budget: Budget, note: str):
    """A function that labels one row and pays for it."""
    api = client()

    def one(row):
        body = request(kind, row, effort)
        worst = cost(len(json.dumps(body)) // 2, body["max_output_tokens"], "standard")
        budget.hold(worst)
        usd = worst  # if the call dies we cannot know the charge, so count the most it could be
        try:
            r = api.responses.create(**body)
            usd = cost(r.usage.input_tokens, r.usage.output_tokens, "standard")
            tokens = (r.usage.input_tokens, r.usage.output_tokens)
            try:
                return {"ok": True, "out": json.loads(r.output_text), "tokens": tokens}
            except json.JSONDecodeError:
                return {"ok": False, "out": None, "tokens": tokens, "status": r.status}
        finally:
            budget.settle(worst, usd, note)

    return one


def p_contradicts(sentence: str, answer: str) -> bool:
    """True when the evidence sentence has exactly one p-value and it disagrees with the answer."""
    got = P_VALUE.findall(sentence)
    if len(got) != 1:
        return False
    sign, p = got[0][0], float(got[0][1])
    if (sign == "<" and p <= 0.05) or (sign in "≤⩽" and p < 0.05):
        real = True
    elif sign == "=" and p != 0.05:
        real = p < 0.05
    elif sign in ">≥⩾" and p >= 0.05:
        real = False
    else:
        return False
    return real != (answer != "none")


def clean(row: dict, out: dict | None) -> tuple[list[dict], dict[str, int]]:
    """Turn raw output into findings, counting why any were dropped."""
    s = sentences(row["text"])
    keep, why, seen = [], {}, set()

    def drop(reason):
        why[reason] = why.get(reason, 0) + 1

    for f in (out or {}).get("findings", []):
        a, b, result = (f[k].strip() for k in ("a", "b", "result"))
        key = (frozenset((norm(a), norm(b))), norm(result))
        if not 1 <= f["evidence"] <= len(s):
            drop("sentence number out of range")
        elif not (norm(a) and norm(b) and norm(result)) or norm(a) == norm(b):
            drop("missing or equal parts")
        elif is_time_point(b) or is_time_point(a):
            drop("time point")
        elif key in seen:
            drop("repeat")
        elif p_contradicts(s[f["evidence"] - 1], f["answer"]):
            drop("p-value disagrees")
        else:
            seen.add(key)
            also = sorted({i for i in f["also"] if 1 <= i <= len(s)} - {f["evidence"]})
            keep.append({"id": f"{row['pmid']}-{len(keep) + 1}", "pmid": row["pmid"], "a": a, "b": b,
                         "result": result, "label": f["answer"], "evidence": f["evidence"],
                         "also": also})
    return keep, why


def submit_batch(kind: str, rows: list[dict], effort: str, name: str, per_row: float,
                 budget: Budget, size: int = 5000) -> None:
    """Send rows to the half-price batch service. per_row is the measured cost of one row."""
    api, folder = client(), PRIVATE / name
    folder.mkdir(parents=True, exist_ok=True)
    state = folder / "batches.json"
    done = json.loads(state.read_text()) if state.exists() else []
    budget.hold(per_row * len(rows) * 1.25)
    for n, i in enumerate(range(0, len(rows), size)):
        if n < len(done):
            continue
        f = folder / f"in_{n}.jsonl"
        with open(f, "w") as fh:
            for r in rows[i : i + size]:
                fh.write(json.dumps({"custom_id": r["pmid"], "method": "POST",
                                     "url": "/v1/responses", "body": request(kind, r, effort)}) + "\n")
        up = api.files.create(file=f, purpose="batch")
        b = api.batches.create(input_file_id=up.id, endpoint="/v1/responses",
                               completion_window="24h")
        done.append({"id": b.id, "rows": len(rows[i : i + size]), "per_row": per_row})
        state.write_text(json.dumps(done))


def poll_batch(name: str, budget: Budget) -> dict[str, dict] | None:
    """Raw outputs by PMID once every part has finished, else None."""
    api, folder = client(), PRIVATE / name
    parts = json.loads((folder / "batches.json").read_text())
    status = [api.batches.retrieve(p["id"]) for p in parts]
    print(time.strftime("%H:%M:%S"), [(b.status, b.request_counts.completed, b.request_counts.failed)
                                      for b in status], flush=True)
    busy = sum(b.status in ("validating", "in_progress", "finalizing", "cancelling") for b in status)
    refused = [n for n, b in enumerate(status) if b.status == "failed" and any(
        e.code == "token_limit_exceeded" for e in (b.errors.data if b.errors else []))]
    if refused and busy < 3:  # the queue was full, nothing ran and nothing was charged: send again
        n = refused[0]
        parts[n]["id"] = api.batches.create(input_file_id=status[n].input_file_id,
                                            endpoint="/v1/responses", completion_window="24h").id
        (folder / "batches.json").write_text(json.dumps(parts))
    if busy or refused:
        return None
    out = {}
    for n, b in enumerate(status):
        f = folder / f"out_{n}.jsonl"
        if not f.exists() and b.output_file_id:
            data = api.files.content(b.output_file_id).text
            usage = [json.loads(x)["response"]["body"].get("usage") or {} for x in data.splitlines()]
            usd = cost(sum(u.get("input_tokens", 0) for u in usage),
                       sum(u.get("output_tokens", 0) for u in usage), "batch")
            budget.settle(parts[n]["rows"] * parts[n].get("per_row", 0.00025) * 1.25, usd,
                          f"{name} part {n}")
            f.write_text(data)
        for x in f.read_text().splitlines() if f.exists() else []:
            r = json.loads(x)
            body = r["response"]["body"]
            text = "".join(c.get("text", "") for o in body.get("output", [])
                           for c in o.get("content") or [])
            try:
                out[r["custom_id"]] = json.loads(text)
            except json.JSONDecodeError:
                out[r["custom_id"]] = None
    return out


def load_jsonl(path: Path) -> list[dict]:
    with open(path) as fh:
        return [json.loads(x) for x in fh]


def save_jsonl(path: Path, rows: list[dict]) -> None:
    with open(path, "w") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
