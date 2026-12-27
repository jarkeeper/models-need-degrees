"""Local page for reviewing findings. Run: uv run python -m degrees.review <name>

A plain list of the answers GPT 6.3 Astra settled on (scripts/codex_decide.py): 30 sampled findings
and every finding where luna and the two earlier Codex passes did not all agree. The reviewer flags
the wrong ones and approves the rest. They see the answers first, so this is not a blind check.
"""

import json
import random
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

from degrees.label import PRIVATE, load_jsonl, numbered

SAMPLE = 30


def read(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def codex(name: str) -> list[dict]:
    """The two passes as {finding id: item}."""
    out = []
    for n in (1, 2):
        got = {}
        for f in sorted((PRIVATE / f"codex_{name}").glob(f"pass{n}_*.json")):
            got.update({x["id"]: x for x in json.loads(f.read_text())})
        out.append(got)
    return out


def pick_sample(findings, summaries, skip) -> list[str]:
    """Half from after luna's knowledge cutoff, one per summary."""
    rng, by = random.Random(30), {}
    for f in findings:
        by.setdefault(f["pmid"], []).append(f["id"])
    out = []
    for recent in (True, False):
        pool = [p for p in sorted(by) if summaries[p]["after_cutoff"] is recent and p not in skip]
        out += [rng.choice(by[p]) for p in rng.sample(pool, SAMPLE // 2)]
    rng.shuffle(out)
    return out


class Review:
    def __init__(self, name: str):
        self.name = name
        self.summaries = {r["pmid"]: r for r in load_jsonl(PRIVATE / f"{name}_summaries.jsonl")}
        self.findings = {f["id"]: f for f in load_jsonl(PRIVATE / f"{name}_findings.jsonl")}
        self.path = PRIVATE / f"{name}_your_marks.json"
        self.marks = read(self.path, {"kind": "saw AI answers first", "review": {}})
        ids = PRIVATE / f"{name}_blind_ids.json"
        if not ids.exists():
            skip = {i.split("-")[0] for i in read(PRIVATE / "my_ids.json", [])}
            ids.write_text(json.dumps(pick_sample(self.findings.values(), self.summaries, skip)))
        self.sample = json.loads(ids.read_text())

    def item(self, i: str) -> dict:
        f = self.findings[i]
        return {"id": i, "a": f["a"], "b": f["b"], "result": f["result"],
                "sentences": numbered(self.summaries[f["pmid"]]["text"])[1]}

    def items(self) -> list[dict]:
        """The 30 first, then the rest of the disputes, each with a suggested answer."""
        one, two = codex(self.name)
        out = []
        for i, f in self.findings.items():
            if i not in one or i not in two:
                continue
            c = [one[i], two[i]]
            named = all(x["parts_ok"] for x in c)
            if i in self.sample or {f["label"]} != {x["answer"] for x in c} or not named:
                same = c[0]["answer"] == c[1]["answer"]
                wrong_names = not any(x["parts_ok"] for x in c)
                out.append({**self.item(i), "luna": f["label"], "evidence": c[0]["evidence"],
                            "sampled": i in self.sample,
                            "suggested": "bad_parts" if wrong_names else c[0]["answer"] if same else "",
                            "codex": [{k: x[k] for k in ("answer", "evidence", "parts_ok", "problem")}
                                      for x in c]})
        order = {i: n for n, i in enumerate(self.sample)}
        return sorted(out, key=lambda x: order.get(x["id"], len(order)))

    def state(self) -> dict:
        """Settled answers, the unsure ones first."""
        settled = read(PRIVATE / f"{self.name}_decided.json", [])
        items = [{**x, "sentences": self.item(x["id"])["sentences"]} for x in settled]
        return {"items": sorted(items, key=lambda x: x["sure"]),
                "wrong": self.marks.get("wrong", []), "approved": self.marks.get("approved", False)}

    def save(self, wrong: list[str], approved: bool) -> None:
        if not isinstance(approved, bool) or not set(wrong) <= set(self.findings):
            raise ValueError("unknown item")
        self.marks.update(wrong=sorted(set(wrong)), approved=approved)
        self.path.write_text(json.dumps(self.marks, indent=1))


PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Review the answers</title><style>
:root{color-scheme:light dark;--line:color-mix(in srgb,CanvasText 16%,Canvas);--soft:color-mix(in srgb,CanvasText 64%,Canvas)}
body{font:16px/1.5 system-ui;margin:0 auto;max-width:720px;padding:32px 20px 120px}
h1{font-size:24px;margin:0 0 6px;text-wrap:balance}h2{font-size:17px;margin:40px 0 4px}p{margin:0}.soft{color:var(--soft)}
article{padding:18px 0;border-bottom:1px solid var(--line)}article>p:first-child{font-size:17px;font-weight:600}
article.wrong>p:first-child{text-decoration:line-through;color:var(--soft)}
.row{display:flex;gap:14px;align-items:center;margin-top:10px}
button{font:inherit;padding:7px 12px;border:1px solid var(--line);border-radius:8px;background:Canvas;color:CanvasText;cursor:pointer}
button:hover{border-color:CanvasText}button:focus-visible{outline:2px solid Highlight;outline-offset:2px}
button.link{border:0;padding:7px 0;color:var(--soft);text-decoration:underline}
.full{margin-top:12px;color:var(--soft);font-size:15px}.full p{margin:4px 0}
footer{position:fixed;inset:auto 0 0;background:Canvas;border-top:1px solid var(--line);padding:14px 20px}
footer>div{max-width:720px;margin:auto;display:flex;gap:16px;align-items:center;justify-content:space-between}
#ok{background:CanvasText;color:Canvas;font-weight:600}
</style><h1>Do these look right?</h1><p class=soft>GPT 6.3 Astra read each trial and settled the answer. Mark any that look wrong, then approve the rest.</p>
<main id=m></main><footer><div><span id=n class=soft></span><button id=ok></button></div></footer><script>
const TITLE={unsure:['Worth a closer look','Astra said a careful reader could disagree with these.'],clear:['Clear answers',''],out:['Leave these out','The trial does not say, or the item was badly named.']};
let S;const $=i=>document.getElementById(i);
const el=(t,x,c)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;if(c)e.className=c;return e};
const group=x=>!x.sure?'unsure':['not_stated','bad_parts'].includes(x.answer)?'out':'clear';
async function save(wrong,approved){const r=await fetch('/save',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({wrong,approved})}).catch(()=>null);
if(!r||!r.ok){alert('That did not save. Is the page still running?');return}S.wrong=wrong;S.approved=approved;foot()}
function foot(){const w=S.wrong.length,n=S.items.length;$('n').textContent=S.approved?'Saved. Tell Claude you have finished.':w?`${w} marked wrong`:`${n} answers`;
$('ok').textContent=S.approved?'Approved':w?`Approve the other ${n-w}`:`Approve all ${n}`;$('ok').disabled=S.approved||!n}
function card(x){const a=el('article',null,S.wrong.includes(x.id)?'wrong':''),r=el('div',null,'row'),b=el('button'),d=el('button','Show the trial summary','link'),f=el('div',null,'full');
const name=()=>{b.textContent=S.wrong.includes(x.id)?'Undo':'Looks wrong'};name();f.hidden=true;x.sentences.forEach(y=>f.append(el('p',y)));
b.onclick=async()=>{await save(S.wrong.includes(x.id)?S.wrong.filter(i=>i!=x.id):[...S.wrong,x.id],false);a.className=S.wrong.includes(x.id)?'wrong':'';name()};
d.onclick=()=>{f.hidden=!f.hidden;d.textContent=f.hidden?'Show the trial summary':'Hide the trial summary'};
r.append(b,d);a.append(el('p',x.statement),el('p',x.reason+(!x.sure&&['not_stated','bad_parts'].includes(x.answer)?' Astra would leave this one out.':''),'soft'),r,f);return a}
fetch('/state').then(r=>r.json()).then(s=>{S=s;for(const g of['unsure','clear','out']){const l=S.items.filter(x=>group(x)==g);if(!l.length)continue;
$('m').append(el('h2',`${TITLE[g][0]} (${l.length})`),el('p',TITLE[g][1],'soft'),...l.map(card))}foot()});
$('ok').onclick=()=>save(S.wrong,true);
</script>"""


def serve(name: str, port: int = 8765) -> None:
    review = Review(name)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, body, kind):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.end_headers()
            self.wfile.write(body.encode())

        def local(self):
            return self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1")

        def do_GET(self):
            if not self.local():
                self.reply(403, "", "text/plain")
            elif self.path == "/state":
                self.reply(200, json.dumps(review.state()), "application/json")
            else:
                self.reply(200, PAGE, "text/html; charset=utf-8")

        def do_POST(self):
            if not self.local() or self.headers.get("Content-Type") != "application/json":
                self.reply(403, "", "text/plain")
                return
            try:
                got = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                review.save(got["wrong"], got["approved"])
                self.reply(200, "{}", "application/json")
            except (ValueError, KeyError, TypeError):
                self.reply(400, "{}", "application/json")

        def log_message(self, *args):
            pass

    print(f"open http://localhost:{port}", flush=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    serve(sys.argv[1] if len(sys.argv) > 1 else "pilot")
