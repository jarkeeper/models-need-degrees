"""Collect open access trial summaries from PubMed, with every Evidence Inference article removed.

Writes data/private/pubmed.jsonl (with text) and data/pubmed_ids.json (IDs only).
"""

import hashlib
import json
import random
import sys
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from degrees.data import RAW, ROOT
from degrees.text import norm, words

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
QUERY = (
    "randomized controlled trial[pt] AND hasabstract AND english[la] "
    "AND pubmed pmc open access[filter] NOT retracted publication[pt] "
    "NOT clinical trial protocol[pt]"
)
CUTOFF = (2026, 5, 18)  # gpt-6-luna's listed knowledge cutoff
SEED = 20261227
_lock, _next = threading.Lock(), [0.0]


def call(endpoint: str, **params) -> bytes:
    """One request. NCBI allows three a second without a key, so starts are spaced out."""
    body = urllib.parse.urlencode({"db": "pubmed", "tool": "degrees", **params}).encode()
    for attempt in range(5):
        with _lock:
            wait = _next[0] - time.time()
            _next[0] = max(time.time(), _next[0]) + 0.36
        if wait > 0:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(BASE + endpoint, body, timeout=90) as r:
                return r.read()
        except OSError:
            if attempt == 4:
                raise
            time.sleep(2 * (attempt + 1))
    raise AssertionError


def ids_between(start: str, end: str) -> list[str]:
    raw = call("esearch.fcgi", term=QUERY, retmode="json", retmax=9999, datetype="edat",
               mindate=start, maxdate=end)
    res = json.loads(raw)["esearchresult"]
    if int(res["count"]) > 9999:
        raise RuntimeError(f"{start} to {end} has {res['count']} results: use smaller slices")
    return res["idlist"]


def all_ids() -> list[str]:
    slices = [("1900/01/01", "2004/12/31")]
    for y in range(2005, 2027):
        slices += [(f"{y}/01/01", f"{y}/06/30"), (f"{y}/07/01", f"{y}/12/31")]
    with ThreadPoolExecutor(6) as ex:
        return sorted({i for got in ex.map(lambda s: ids_between(*s), slices) for i in got}, key=int)


def parse(xml: bytes) -> list[dict]:
    out = []
    for art in ET.fromstring(xml).iter("PubmedArticle"):
        cit = art.find("MedlineCitation")
        title = "".join(cit.find("Article/ArticleTitle").itertext()).strip()
        parts = [title]
        for t in cit.findall("Article/Abstract/AbstractText"):
            if t.get("Label"):
                parts.append(t.get("Label").capitalize() + ":")
            parts.append(" ".join("".join(t.itertext()).split()))
        ids = {x.get("IdType"): x.text for x in art.findall("PubmedData/ArticleIdList/ArticleId")}
        dates = []
        for d in art.findall("PubmedData/History/PubMedPubDate[@PubStatus='entrez']"):
            dates.append(tuple(int(d.findtext(k)) for k in ("Year", "Month", "Day")))
        out.append({"pmid": cit.findtext("PMID"), "pmc": (ids.get("pmc") or "").removeprefix("PMC"),
                    "date": list(min(dates)) if dates else None, "title": title,
                    "text": "\n".join(p for p in parts if p)})
    return out


def shingles(title: str) -> set[str]:
    n = norm(title)
    return {n[i : i + 8] for i in range(max(1, len(n) - 7))}


class Excluder:
    """Evidence Inference articles, matched by PMC ID or by a near-identical title."""

    def __init__(self):
        self.ids, self.index, self.titles = set(), {}, []
        for f in (RAW / "abstracts").glob("PMC*.abst"):
            self.ids.add(f.stem[3:])
            lines = f.read_text(errors="replace").split("\n")
            i = next((k for k, s in enumerate(lines) if s.startswith("TITLE")), None)
            if i is not None and i + 1 < len(lines) and len(norm(lines[i + 1])) > 20:
                sh = shingles(lines[i + 1])
                self.titles.append(sh)
                for x in sh:
                    self.index.setdefault(x, []).append(len(self.titles) - 1)
        for name in ("train", "validation", "test"):
            self.ids |= set((RAW / f"splits/{name}_article_ids.txt").read_text().split())

    def __call__(self, row: dict) -> bool:
        if row["pmc"] in self.ids:
            return True
        sh, hits = shingles(row["title"]), {}
        for x in sh:
            for k in self.index.get(x, ()):
                hits[k] = hits.get(k, 0) + 1
        return any(n / len(sh | self.titles[k]) > 0.8 for k, n in hits.items())


def main(want: int) -> None:
    cache = ROOT / "data/raw/pubmed_all_ids.json"
    if not cache.exists():
        cache.write_text(json.dumps(all_ids()))
    ids = json.loads(cache.read_text())
    recent = set(ids_between("2026/05/19", "2026/12/31"))
    rng = random.Random(SEED)
    rng.shuffle(ids)
    first = [i for i in ids if i in recent][:600]  # enough recent trials for the hand checks
    chosen = first + [i for i in ids if i not in set(first)][: int(want * 1.12)]
    batches = [chosen[i : i + 200] for i in range(0, len(chosen), 200)]
    with ThreadPoolExecutor(8) as ex:
        got = list(ex.map(lambda b: parse(call("efetch.fcgi", id=",".join(b), retmode="xml")), batches))
    exclude, seen, rows, why = Excluder(), set(), [], {"in Evidence Inference": 0, "length": 0, "repeat title": 0}
    for r in (r for g in got for r in g):
        if exclude(r):
            why["in Evidence Inference"] += 1
        elif not 80 <= words(r["text"]) <= 600:
            why["length"] += 1
        elif norm(r["title"]) in seen:
            why["repeat title"] += 1
        else:
            seen.add(norm(r["title"]))
            r["after_cutoff"] = bool(r["date"]) and tuple(r["date"]) > CUTOFF
            rows.append(r)
    rows = rows[:want]
    rng.shuffle(rows)
    with open(ROOT / "data/private/pubmed.jsonl", "w") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    public = json.dumps([{"pmid": r["pmid"], "pmc": r["pmc"]} for r in rows], indent=0)
    (ROOT / "data/pubmed_ids.json").write_text(public)
    print("all open access trials", len(ids), "fetched", sum(map(len, got)), "removed", why)
    print("kept", len(rows), "after cutoff", sum(r["after_cutoff"] for r in rows),
          "sha256", hashlib.sha256(public.encode()).hexdigest())


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 25000)
