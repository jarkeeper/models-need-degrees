"""Local page for reviewing findings. Run: uv run python -m degrees.review <name>

Shows Codex's answer to 30 sampled findings, then every finding where luna and the two Codex passes
do not all agree. The reviewer sees the answers first, so this is a review and not a blind check.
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
        return {"items": self.items(), "marks": self.marks["review"]}

    def mark(self, i: str, answer: str) -> None:
        if i not in self.findings or answer not in ("up", "down", "none", "not_stated", "bad_parts"):
            raise ValueError("unknown item or answer")
        self.marks["review"][i] = answer
        self.path.write_text(json.dumps(self.marks, indent=1))


PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Mark the findings</title><style>
:root{color-scheme:light dark;--line:color-mix(in srgb,CanvasText 16%,Canvas);--soft:color-mix(in srgb,CanvasText 62%,Canvas)}
body{font:16px/1.55 system-ui;margin:0 auto;max-width:760px;padding:28px 20px 170px}
h1{font-size:20px;margin:0}p{margin:6px 0}.soft{color:var(--soft)}
dl{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;margin:20px 0;padding:16px 0;border-block:1px solid var(--line)}
dt{color:var(--soft)}dd{margin:0;font-weight:600}.text p.hit{background:color-mix(in srgb,#e0a800 26%,Canvas);border-radius:4px}
footer{position:fixed;inset:auto 0 0;background:Canvas;border-top:1px solid var(--line);padding:12px 20px}
footer>div{max-width:760px;margin:auto}button{font:inherit;padding:9px 12px;margin:0 6px 6px 0;border:1px solid var(--line);border-radius:8px;background:Canvas;color:CanvasText;cursor:pointer}
.quote{background:color-mix(in srgb,#e0a800 26%,Canvas);border-radius:4px;padding:8px 10px;margin:0 0 14px}.says{font-size:20px;font-weight:600;margin:0 0 10px}button.main{background:CanvasText;color:Canvas;font-weight:600}
button:hover,button.on{border-color:CanvasText}button.on{font-weight:600}button:focus-visible{outline:2px solid Highlight}
table{border-collapse:collapse;margin:0 0 18px}td,th{text-align:left;padding:4px 18px 4px 0;font-weight:400}th{color:var(--soft)}
</style><h1 id=h></h1><p class=soft id=sub></p><main id=m></main><footer><div id=f></div></footer><script>
const L={up:'Went up',down:'Went down',none:'No clear difference',not_stated:'Not stated',bad_parts:'Names are wrong'};
let S,k=0;const $=i=>document.getElementById(i);
const el=(t,x,c)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;if(c)e.className=c;return e};
async function load(){S=await(await fetch('/state')).json();k=S.items.findIndex(x=>!S.marks[x.id]);if(k<0)k=0;draw()}
function draw(){const m=$('m'),f=$('f');m.replaceChildren();f.replaceChildren();const n=S.items.length,d=S.items.filter(x=>S.marks[x.id]).length;
const x0=S.items[k];
$('h').textContent=x0&&!x0.sampled?'Where the AIs disagree':"Review Codex's answers";
$('sub').textContent=n?(d==n?'All done. Tell Claude you have finished.':`${d} of ${n} reviewed. The first 30 are a sample, the rest are disagreements. Yellow is the sentence Codex used.`):'Nothing to review.';
if(!n)return;
const x=S.items[k],q=el('dl');for(const[a,b]of[['A',x.a],['B',x.b],['Result',x.result]])q.append(el('dt',a),el('dd',b));
m.append(el('p',`Compared with B, what happened to the result with A? (${k+1} of ${n})`),q);
m.append(el('p',x.suggested?'Codex says: '+L[x.suggested]:'Codex gave two different answers. Please choose.','says'));
if(x.evidence)m.append(el('p',x.sentences[x.evidence-1],'quote'));
{const t=el('table');for(const[a,b]of[['luna',L[x.luna]],...x.codex.map((c,i)=>['Codex '+(i+1),L[c.answer]+(c.parts_ok?'':' (names: '+c.problem+')')])]){const r=el('tr');r.append(el('th',a),el('td',b));t.append(r)}m.append(t)}
const s=el('div',null,'text');x.sentences.forEach((y,i)=>s.append(el('p',y,x.evidence==i+1?'hit':'')));m.append(s);
if(x.suggested){const b=el('button','Agree (Enter)','main');b.onclick=()=>mark(x.suggested);f.append(b)}
Object.entries(L).forEach(([v,t],i)=>{const b=el('button',`${i+1}. ${t}`,S.marks[x.id]==v?'on':'');b.onclick=()=>mark(v);f.append(b)});
f.append(el('br'));for(const[t,j]of[['Back',-1],['Next',1]]){const b=el('button',t);b.onclick=()=>go(j);f.append(b)}scrollTo(0,0)}
function go(j){k=Math.min(S.items.length-1,Math.max(0,k+j));draw()}
async function mark(v){const x=S.items[k];const r=await fetch('/mark',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:x.id,answer:v})});
if(!r.ok){alert('That did not save. Is the page still running?');return}S.marks[x.id]=v;if(S.items.every(y=>S.marks[y.id]))return draw();const w=S.items.findIndex((y,i)=>i>k&&!S.marks[y.id]);k=w<0?S.items.findIndex(y=>!S.marks[y.id]):w;draw()}
onkeydown=e=>{if(e.metaKey||e.ctrlKey||e.altKey)return;const v=Object.keys(L)[e.key-1]||(e.key=='Enter'&&S.items[k].suggested);if(v){e.preventDefault();mark(v)}else if(e.key=='ArrowLeft')go(-1);else if(e.key=='ArrowRight')go(1)};load()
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
                review.mark(got["id"], got["answer"])
                self.reply(200, "{}", "application/json")
            except (ValueError, KeyError):
                self.reply(400, "{}", "application/json")

        def log_message(self, *args):
            pass

    print(f"open http://localhost:{port}", flush=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    serve(sys.argv[1] if len(sys.argv) > 1 else "pilot")
