"""Blind local annotation tool (standard library only).

    python -m src.annotation.app --annotator A --set pilot
    python -m src.annotation.app --annotator C --set agreement --adjudicate
    python -m src.annotation.app --annotator A --spotcheck 30     # review AI labels

Labels save to data/labels/<set>_<annotator>.json after every incident. No model output
or other annotator's label is ever sent to the page, except in --adjudicate mode, which
shows only incidents where A and B disagree (originals are kept).
"""

import argparse
import json
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

from src.paths import DATA_DIR

LABELS = DATA_DIR / "labels"
CORE = ("cause_stated", "claims_known_unstated", "epistemic", "locus", "external_subtype", "specificity")
SETS = ("pilot", "agreement", "main", "locked_test")

PAGE = r"""<!doctype html><meta charset=utf-8><title>Annotate</title><style>
:root{color-scheme:light dark}body{font:15px/1.5 system-ui;margin:0;display:grid;grid-template-columns:1fr 340px;height:100vh}
#l{overflow:auto;padding:20px 28px}#r{overflow:auto;padding:16px;border-left:1px solid #8884}h2{margin:.2em 0}
.u{margin:14px 0;padding-left:12px;border-left:3px solid #8886}.m{font-size:12px;opacity:.7}
.s{cursor:pointer;border-radius:3px}.s:hover{background:#8883}.s.on{background:#ffd54a;color:#111}
label{display:block;margin-top:10px;font-weight:600}select,textarea,button{width:100%;font:inherit;padding:5px;box-sizing:border-box}
.c{font-weight:400;margin-top:4px}.c input{margin-right:6px}button{margin-top:10px;padding:9px;cursor:pointer}
#warn{color:#d33;min-height:1.4em}.dis{background:#8882;padding:8px;margin-top:8px;font-size:13px;white-space:pre-wrap}
</style><div id=l></div><div id=r><div id=p></div><div id=dis></div>
<label>Cause stated? <select id=cause_stated><option value="">–<option value=true>yes<option value=false>no</select></label>
<label>Claims cause is known, unstated? <select id=claims_known_unstated><option value=false>no<option value=true>yes</select></label>
<label>Epistemic <select id=epistemic><option>none<option>confirmed<option>hedged</select></label>
<label>Locus <select id=locus><option>none<option>internal<option>external<option>mixed<option>unclear</select></label>
<label>External subtype <select id=external_subtype><option>none<option>vendor<option>customer<option>attack<option>environment<option>infrastructure<option>affiliate<option>dependency</select></label>
<label>Specificity <select id=specificity><option value=0>0 none<option value=1>1 category only<option value=2>2 named component/entity<option value=3>3 mechanism + trigger</select></label>
<label>Flags</label>
<div class=c><input type=checkbox id=implied_internal>implied internal (remediation only)</div>
<div class=c><input type=checkbox id=deferred_to_postmortem>deferred to postmortem</div>
<div class=c><input type=checkbox id=cause_revised>cause revised</div>
<div class=c><input type=checkbox id=transient>transient / self-resolved</div>
<div class=c><input type=checkbox id=not_an_incident>planned or not an incident</div>
<label>Note <textarea id=note rows=2></textarea></label><div id=warn></div>
<button id=save>Save and next (Ctrl+Enter)</button><button id=back>Back</button>
<p class=m>Click sentences to mark the cause span. Guide: docs/annotation_guide_v2.md. Stop after 40 per sitting.</p></div>
<script>
const F=["cause_stated","claims_known_unstated","epistemic","locus","external_subtype","specificity"],B=["implied_internal","deferred_to_postmortem","cause_revised","transient","not_an_incident"];
let items,labels,done=new Set(),i=0,span=new Set(),t0;const $=x=>document.getElementById(x);
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
function show(){const x=items[i];if(!x){$("l").replaceChildren(el("h2","","All done"));return}
 const L=$("l");L.replaceChildren(el("div","m",x.company_id+" · "+x.created_at.slice(0,10)+" · impact "+x.impact),el("h2","",x.title));
 const y=labels[x.incident_id]||{};span=new Set(y.cause_span||[]);
 const ts=el("span","s"+(span.has("title")?" on":""),"[mark title as cause]");ts.onclick=()=>tog("title",ts);L.append(ts);
 x.updates.forEach((u,ui)=>{const d=el("div","u");d.append(el("div","m",u.status+" · "+u.at.slice(0,16).replace("T"," ")));
  u.sentences.forEach((s,si)=>{const k=ui+"."+si,e=el("span","s"+(span.has(k)?" on":""),s+" ");e.onclick=()=>tog(k,e);d.append(e)});L.append(d)});
 F.forEach(f=>$(f).value=String(y[f]??({cause_stated:"",claims_known_unstated:false,specificity:0}[f]??"none")));B.forEach(b=>$(b).checked=!!y[b]);$("note").value=y.note||"";
 const n=done.size;$("p").textContent=(i+1)+" / "+items.length+" · "+n+" saved";
 $("dis").replaceChildren();if(x.disagreement)$("dis").append(el("div","dis",x.disagreement));$("warn").textContent="";L.scrollTop=0;t0=Date.now()}
function tog(k,e){span.has(k)?span.delete(k):span.add(k);e.classList.toggle("on")}
function check(y){if(y.cause_stated===null)return"Answer: cause stated?";if(y.cause_stated){if(y.locus=="none"||y.specificity==0||y.epistemic=="none")return"A stated cause needs locus, specificity and epistemic.";if(!y.cause_span.length)return"Mark the cause sentence(s).";if(y.claims_known_unstated)return"Stated and claims-known-unstated are exclusive."}
 else if(y.locus!="none"||y.specificity!=0||y.epistemic!="none"||y.external_subtype!="none")return"No cause: locus, specificity, epistemic and subtype must be none/0.";
 if((y.locus=="external")&&y.external_subtype=="none")return"External needs a subtype.";return""}
$("save").onclick=async()=>{const x=items[i];if(!x)return;const y={incident_id:x.incident_id,cause_span:[...span].sort(),note:$("note").value,seconds:Math.round((Date.now()-t0)/1000)};
 F.forEach(f=>y[f]=$(f).value);y.cause_stated=y.cause_stated===""?null:y.cause_stated==="true";y.claims_known_unstated=y.claims_known_unstated==="true";y.specificity=+y.specificity;B.forEach(b=>y[b]=$(b).checked);
 const w=check(y);$("warn").textContent=w;if(w)return;const r=await fetch("/save",{method:"POST",body:JSON.stringify(y)});if(!r.ok){$("warn").textContent="Save failed";return}labels[x.incident_id]=y;done.add(x.incident_id);i++;show()};
$("back").onclick=()=>{if(i)i--;show()};addEventListener("keydown",e=>{if(e.key=="Enter"&&(e.ctrlKey||e.metaKey))$("save").click()});
fetch("/data").then(r=>r.json()).then(d=>{items=d.items;labels=d.labels;done=new Set(d.done);i=items.findIndex(x=>!done.has(x.incident_id));if(i<0)i=items.length;show()})
</script>"""


def load_items(set_name):
    inc = {}
    with open(DATA_DIR / "processed" / "incidents.jsonl", encoding="utf-8") as f:
        for line in f:
            x = json.loads(line)
            inc[x["incident_id"]] = x
    ids = [s["incident_id"] for s in json.loads((DATA_DIR / "processed" / "samples.json").read_text())[set_name]]
    keep = ("incident_id", "company_id", "created_at", "impact", "title", "updates")
    return [{k: inc[i][k] for k in keep} for i in ids]


def read_labels(set_name, who):
    p = LABELS / f"{set_name}_{who}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def spotcheck_items(annotator, n):
    """Random AI-labelled incidents across all sets (fixed seed per annotator), with the AI label prefilled."""
    import random
    pool = {}
    for s in SETS:
        p = LABELS / f"{s}_ai.json"
        if p.exists():
            pool.update({i: {**y, "set": s} for i, y in json.loads(p.read_text(encoding="utf-8"))["labels"].items()})
    ids = sorted(pool)
    random.Random(f"spot-{annotator}").shuffle(ids)
    ids = ids[:n]
    inc = {}
    with open(DATA_DIR / "processed" / "incidents.jsonl", encoding="utf-8") as f:
        for line in f:
            x = json.loads(line)
            if x["incident_id"] in ids:
                inc[x["incident_id"]] = x
    keep = ("incident_id", "company_id", "created_at", "impact", "title", "updates")
    items = [{**{k: inc[i][k] for k in keep}, "disagreement": "Prefilled with the AI label. Change anything you disagree with, then save."} for i in ids]
    return items, {i: pool[i] for i in ids}


def disagreements(items, set_name):
    a, b = read_labels(set_name, "A"), read_labels(set_name, "B")
    out = []
    for x in items:
        ya, yb = a.get(x["incident_id"]), b.get(x["incident_id"])
        if ya and yb and any(ya[f] != yb[f] for f in CORE):
            x["disagreement"] = "\n".join(f"{f}: A={ya[f]}  B={yb[f]}" for f in CORE if ya[f] != yb[f])
            out.append(x)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotator", required=True)
    ap.add_argument("--set", choices=SETS)
    ap.add_argument("--adjudicate", action="store_true")
    ap.add_argument("--spotcheck", type=int, metavar="N", help="review N AI labels (random, fixed seed per annotator); prefilled, agree or correct")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    if not a.annotator.isalnum():
        ap.error("--annotator must be letters/digits only")
    LABELS.mkdir(parents=True, exist_ok=True)
    if a.spotcheck:
        items, prefill = spotcheck_items(a.annotator, a.spotcheck)
        out = LABELS / f"spotcheck_{a.annotator}.json"
    else:
        if not a.set:
            ap.error("--set is required unless --spotcheck is used")
        items, prefill = load_items(a.set), {}
        if a.adjudicate:
            items = disagreements(items, a.set)
        out = LABELS / f"{a.set}_{'adjudicated' if a.adjudicate else a.annotator}.json"
    labels = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    shown = {**prefill, **labels}
    ids = {x["incident_id"] for x in items}

    class H(BaseHTTPRequestHandler):
        def _send(self, body, kind="application/json", code=200):
            b = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/data":
                self._send(json.dumps({"items": items, "labels": shown, "done": list(labels)}))
            else:
                self._send(PAGE, "text/html")

        def do_POST(self):
            y = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if y.get("incident_id") not in ids:
                return self._send("{}", code=400)
            y.update(annotator=a.annotator, saved_at=datetime.now(timezone.utc).isoformat())
            if a.spotcheck:
                ai = prefill[y["incident_id"]]
                y["ai_label"] = {f: ai[f] for f in CORE}
                y["agrees_with_ai"] = all(y[f] == ai[f] for f in CORE)
            labels[y["incident_id"]] = y
            shown[y["incident_id"]] = y
            tmp = out.with_suffix(".tmp")
            tmp.write_text(json.dumps(labels, indent=1, ensure_ascii=False), encoding="utf-8")
            tmp.replace(out)
            self._send("{}")

        def log_message(self, *_):
            pass

    url = f"http://127.0.0.1:{a.port}/"
    print(f"{len(items)} incidents, {len(labels)} already labelled. {url}  (Ctrl+C to stop)")
    if not a.no_browser:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        HTTPServer(("127.0.0.1", a.port), H).serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
