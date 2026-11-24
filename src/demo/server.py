"""FastAPI Backend and Interactive Web UI for Incident Cause & Locus Analysis.
Accepts raw incident text, segments sentences, classifies attribution and specificity,
and flags linguistic edge cases.
"""

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
import re
from typing import Optional, List, Dict, Any
from src.data.pipeline import segment_sentences, normalize_text
from src.models.rules_v2 import RuleClassifierV2

app = FastAPI(title="Cloud Outage Cause & Attribution Analyzer")
classifier = RuleClassifierV2()

class AnalyzeRequest(BaseModel):
    text: str
    company_id: Optional[str] = "generic"

DEMO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Cloud Incident Cause & Attribution Analyzer</title>
  <style>
    :root {
      --bg: #0f172a; --panel: #1e293b; --border: #334155; --text: #f8fafc;
      --muted: #94a3b8; --primary: #38bdf8; --success: #34d399; --warning: #fbbf24;
      --danger: #f87171; --purple: #c084fc;
    }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 24px; }
    .container { max-width: 900px; margin: 0 auto; }
    h1 { font-size: 24px; font-weight: 700; color: var(--primary); margin-bottom: 8px; }
    p.sub { color: var(--muted); margin-bottom: 24px; font-size: 14px; }
    .card { background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 20px; margin-bottom: 20px; }
    label { font-size: 13px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.5px; display: block; margin-bottom: 8px; }
    select, textarea, button { width: 100%; box-sizing: border-box; background: #0b1120; border: 1px solid var(--border); border-radius: 6px; color: var(--text); padding: 10px 12px; font-size: 14px; }
    select { margin-bottom: 12px; }
    textarea { height: 110px; resize: vertical; margin-bottom: 16px; line-height: 1.5; font-family: inherit; }
    button { background: var(--primary); color: #0f172a; font-weight: 600; cursor: pointer; border: none; padding: 12px; border-radius: 6px; }
    button:hover { opacity: 0.9; }
    .results { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-top: 20px; }
    .metric-box { background: #0b1120; border: 1px solid var(--border); border-radius: 6px; padding: 14px; text-align: center; }
    .metric-label { font-size: 11px; text-transform: uppercase; color: var(--muted); margin-bottom: 6px; font-weight: 600; }
    .metric-value { font-size: 18px; font-weight: 700; }
    .pill { display: inline-block; padding: 4px 10px; border-radius: 12px; font-size: 12px; font-weight: 600; text-transform: uppercase; }
    .pill-internal { background: rgba(56, 189, 248, 0.2); color: var(--primary); border: 1px solid var(--primary); }
    .pill-external { background: rgba(251, 191, 36, 0.2); color: var(--warning); border: 1px solid var(--warning); }
    .pill-mixed { background: rgba(192, 132, 252, 0.2); color: var(--purple); border: 1px solid var(--purple); }
    .pill-unclear { background: rgba(148, 163, 184, 0.2); color: var(--muted); border: 1px solid var(--muted); }
    .pill-none { background: rgba(248, 113, 113, 0.2); color: var(--danger); border: 1px solid var(--danger); }
    .highlight-card { background: #0b1120; border: 1px solid var(--border); border-radius: 6px; padding: 16px; margin-top: 16px; line-height: 1.6; }
    mark { background: rgba(56, 189, 248, 0.3); color: #fff; padding: 2px 4px; border-radius: 4px; border-bottom: 2px solid var(--primary); }
    .badge { display: inline-block; background: #334155; color: #f8fafc; font-size: 11px; padding: 3px 8px; border-radius: 4px; margin-right: 6px; margin-bottom: 4px; }
  </style>
</head>
<body>
  <div class="container">
    <h1>Incident Cause & Attribution Analyzer</h1>
    <p class="sub">Empirical status-page NLP analyzer detecting cause disclosure, responsibility attribution, specificity (0–3), and linguistic edge cases.</p>
    
    <div class="card">
      <label for="sample-select">Load Test Case (Adversarial & Edge Cases)</label>
      <select id="sample-select" onchange="loadSample()">
        <option value="">-- Select an Adversarial / Unseen Test Case --</option>
      </select>

      <label for="company-select">Company Context</label>
      <select id="company-select">
        <option value="github">GitHub (Parent: Microsoft Azure)</option>
        <option value="cloudflare">Cloudflare (CDN / Edge)</option>
        <option value="stripe">Stripe (Payments)</option>
        <option value="slack">Slack (Parent: Salesforce)</option>
        <option value="circleci">CircleCI (Cloud Host: AWS)</option>
        <option value="openai">OpenAI (Host: Azure)</option>
        <option value="atlassian">Atlassian (Jira / Bitbucket)</option>
        <option value="generic">Generic Cloud Provider</option>
      </select>

      <label for="incident-text">Status Update Text</label>
      <textarea id="incident-text" placeholder="Paste a status page update here..."></textarea>
      
      <button onclick="analyzeText()">Analyze Status Update</button>
    </div>

    <div class="card" id="output-panel" style="display:none;">
      <label>Classification Results</label>
      <div class="results">
        <div class="metric-box">
          <div class="metric-label">Cause Stated</div>
          <div class="metric-value" id="res-cause">-</div>
        </div>
        <div class="metric-box">
          <div class="metric-label">Locus Attribution</div>
          <div class="metric-value" id="res-locus">-</div>
        </div>
        <div class="metric-box">
          <div class="metric-label">Specificity Level</div>
          <div class="metric-value" id="res-spec">-</div>
        </div>
        <div class="metric-box">
          <div class="metric-label">Epistemic Status</div>
          <div class="metric-value" id="res-epistemic">-</div>
        </div>
      </div>

      <div style="margin-top: 16px;">
        <label>Active Linguistic Flags</label>
        <div id="res-flags">None</div>
      </div>

      <div style="margin-top: 16px;">
        <label>Highlighted Cause Span</label>
        <div class="highlight-card" id="res-highlight"></div>
      </div>
    </div>
  </div>

  <script>
    const SAMPLES = [
      { text: "We have confirmed that this issue was not caused by a security incident or external cyberattack.", company: "datadog", label: "Negated Cause (External Denial)" },
      { text: "We rolled back the latest database migration and API response latency has recovered to baseline.", company: "digitalocean", label: "Remediation Evidence Only ('rolled back')" },
      { text: "The root cause has been identified by our engineering team and a mitigation is being rolled out.", company: "anthropic", label: "Claims Known, Cause Unstated" },
      { text: "Actions job processing is degraded due to an ongoing outage in Microsoft Azure East US.", company: "github", label: "Affiliate Blame (GitHub -> Azure)" },
      { text: "Build runners cannot launch due to an EC2 API throttling error on AWS host infrastructure.", company: "circleci", label: "Infrastructure Cloud Host (CircleCI on AWS)" },
      { text: "A sudden latency spike from our payment partner triggered a connection pool deadlock in our checkout service.", company: "stripe", label: "Mixed Attribution (Partner + Bug)" },
      { text: "We believe the connection errors are related to an automated database index failover under heavy traffic.", company: "slack", label: "Hedged Internal Cause ('we believe')" },
      { text: "Identified - The issue has been identified and a fix is being implemented.", company: "cloudflare", label: "Boilerplate Statuspage State (No Cause)" },
      { text: "API requests failed due to an expired TLS certificate on the main ingress gateway.", company: "openai", label: "Internal Mechanism + Trigger (Specificity 3)" },
      { text: "Connectivity was severed due to a commercial subsea fiber optic cable cut in the Mediterranean.", company: "cloudflare", label: "External Environment (Fiber Cut)" },
      { text: "Degraded performance was caused by an aggressive retry loop from an automated customer script.", company: "stripe", label: "External Customer Attribution" },
      { text: "Orchestration failures resulted from a bug in the open-source terraform-provider-aws v5.2 library.", company: "hashicorp", label: "External Dependency" },
      { text: "Elevated response times were caused by an unexpected surge in network traffic load.", company: "vercel", label: "Unclear Locus (Traffic Capacity)" },
      { text: "A configuration change was made to edge routing tables without parameter validation.", company: "atlassian", label: "Passive Voice Internal Change" },
      { text: "Out-of-memory kernel panic on primary caching nodes caused by an infinite loop in the session daemon.", company: "generic", label: "Internal Mechanism (Specificity 3)" },
      { text: "We have determined this issue is not an upstream carrier or transit provider failure.", company: "twilio", label: "Denial of Outside Party (Not External)" },
      { text: "The issue has been resolved. Detailed postmortem will be shared on our blog.", company: "cloudflare", label: "Deferred to Postmortem" },
      { text: "We found the issue. It was an expired SSL certificate on our container registry.", company: "digitalocean", label: "Cross-Sentence Cause" },
      { text: "SMS delivery delays were caused by a hardware failure at our telecommunications gateway partner.", company: "twilio", label: "External Vendor Attribution" },
      { text: "The issue was transient and has self-resolved with no further impact observed.", company: "generic", label: "Transient Self-Resolved (No Cause)" }
    ];

    const sel = document.getElementById("sample-select");
    SAMPLES.forEach((s, idx) => {
      const opt = document.createElement("option");
      opt.value = idx;
      opt.textContent = `${idx + 1}. ${s.label}`;
      sel.appendChild(opt);
    });

    function loadSample() {
      const idx = document.getElementById("sample-select").value;
      if (idx !== "") {
        document.getElementById("incident-text").value = SAMPLES[idx].text;
        document.getElementById("company-select").value = SAMPLES[idx].company;
        analyzeText();
      }
    }

    async function analyzeText() {
      const text = document.getElementById("incident-text").value.trim();
      const company_id = document.getElementById("company-select").value;
      if (!text) return;

      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, company_id })
      });
      const data = await res.json();
      
      document.getElementById("output-panel").style.display = "block";
      
      const causeEl = document.getElementById("res-cause");
      causeEl.innerHTML = data.cause_stated 
        ? '<span class="pill pill-internal">DISCLOSED</span>' 
        : '<span class="pill pill-none">NOT DISCLOSED</span>';

      const locusEl = document.getElementById("res-locus");
      const locusClass = `pill-${data.locus}`;
      const extTag = data.external_subtype !== "none" ? ` (${data.external_subtype})` : "";
      locusEl.innerHTML = `<span class="pill ${locusClass}">${data.locus.toUpperCase()}${extTag}</span>`;

      document.getElementById("res-spec").textContent = `${data.specificity} / 3`;
      document.getElementById("res-epistemic").textContent = data.epistemic.toUpperCase();

      const flagsEl = document.getElementById("res-flags");
      flagsEl.innerHTML = "";
      let hasFlags = false;
      for (const [k, v] of Object.entries(data.flags)) {
        if (v) {
          hasFlags = true;
          const b = document.createElement("span");
          b.className = "badge";
          b.textContent = k.replace(/_/g, " ");
          flagsEl.appendChild(b);
        }
      }
      if (!hasFlags) flagsEl.textContent = "None";

      document.getElementById("res-highlight").innerHTML = data.highlighted_html;
    }
  </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def index():
    return HTMLResponse(content=DEMO_HTML)

@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    sentences = segment_sentences(req.text)
    company_id = req.company_id or "generic"

    cause_sentences = []
    has_claims_known = False
    has_implied_internal = False
    has_deferred = ("postmortem" in req.text.lower() or "blog" in req.text.lower())
    is_hedged = any(w in req.text.lower() for w in ["we believe", "possibly", "suspected", "appears to be"])

    for s in sentences:
        res = classifier.classify_sentence(s, company_id)
        if res.get("claims_known_unstated"):
            has_claims_known = True
        if res.get("implied_internal"):
            has_implied_internal = True
        if res.get("has_cause"):
            cause_sentences.append((s, res))

    if not cause_sentences:
        return {
            "cause_stated": False,
            "locus": "none",
            "external_subtype": "none",
            "specificity": 0,
            "epistemic": "none",
            "cause_span": [],
            "highlighted_html": normalize_text(req.text),
            "flags": {
                "claims_known_unstated": has_claims_known,
                "implied_internal": has_implied_internal,
                "deferred_to_postmortem": has_deferred,
                "vague": False,
                "hedged": is_hedged
            }
        }

    # Best sentence
    best_sent, best_res = max(cause_sentences, key=lambda x: x[1]["specificity"])
    max_spec = max(x[1]["specificity"] for x in cause_sentences)

    # Highlight cause sentences in HTML
    highlighted = normalize_text(req.text)
    for s, _ in cause_sentences:
        highlighted = highlighted.replace(s, f"<mark>{s}</mark>")

    return {
        "cause_stated": True,
        "locus": best_res["locus"],
        "external_subtype": best_res.get("external_subtype", "none"),
        "specificity": max_spec,
        "epistemic": best_res.get("epistemic", "confirmed"),
        "cause_span": [x[0] for x in cause_sentences],
        "highlighted_html": highlighted,
        "flags": {
            "claims_known_unstated": False,
            "implied_internal": False,
            "deferred_to_postmortem": has_deferred,
            "vague": (max_spec == 1),
            "hedged": (best_res.get("epistemic") == "hedged")
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
