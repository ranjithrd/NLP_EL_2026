"""Zero-shot baseline with a real local model through Ollama.

    python -m src.models.llm_baseline --model llama3.2:1b
"""

import argparse
import json
import urllib.request

from src.evaluation.labels import incidents, silver, silver_split
from src.models.experiments import RESULTS, score

PROMPT = """You label cloud status-page incidents. Read the incident and answer in JSON.
cause_stated: true only if the text says WHY the incident happened (e.g. "caused by an expired certificate", "due to an upstream provider outage"). Descriptions of impact, "the issue has been identified", "a fix was implemented", or "root cause identified" without saying what it was are false.
locus: "internal" (the company's own systems or changes), "external" (provider, partner, customer, attack, power, fibre), "mixed", "unclear", or "none" when cause_stated is false.
specificity: 0 no cause, 1 vague category, 2 named component or party, 3 mechanism and trigger.

Company: {c}
Title: {t}
Updates:
{u}
"""
SCHEMA = {"type": "object", "required": ["cause_stated", "locus", "specificity"], "properties": {
    "cause_stated": {"type": "boolean"}, "locus": {"type": "string", "enum": ["internal", "external", "mixed", "unclear", "none"]}, "specificity": {"type": "integer", "enum": [0, 1, 2, 3]}}}


def ask(model, x):
    u = "\n".join(f"[{q['status']}] {q['body']}" for q in x["updates"])
    u = u if len(u) < 6000 else u[:2500] + "\n...\n" + u[-3500:]
    body = {"model": model, "stream": False, "format": SCHEMA, "options": {"temperature": 0, "seed": 0, "num_ctx": 4096},
            "messages": [{"role": "user", "content": PROMPT.format(c=x["company_id"], t=x["title"], u=u)}]}
    req = urllib.request.Request("http://localhost:11434/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(json.loads(r.read())["message"]["content"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="llama3.2:1b")
    a = ap.parse_args()
    inc, lab = incidents(), silver()
    preds, failed = {}, []
    for n, i in enumerate(lab):
        try:
            preds[i] = ask(a.model, inc[i])
        except Exception as e:
            failed.append([i, repr(e)])
        if n % 25 == 0:
            print(n, flush=True)
    test = [i for i in silver_split()[1] if i in preds]
    full = list(preds)
    out = {"labels": "silver (LLM annotator)", "model": a.model, "n": len(full), "failed": failed,
           "disclosure_all": score([lab[i]["cause_stated"] for i in full], [bool(preds[i]["cause_stated"]) for i in full]),
           "disclosure_test_half": score([lab[i]["cause_stated"] for i in test], [bool(preds[i]["cause_stated"]) for i in test]),
           "locus_all": score([lab[i]["locus"] for i in full], [preds[i]["locus"] if preds[i]["cause_stated"] else "none" for i in full]), "predictions": preds}
    (RESULTS / f"llm_{a.model.replace(':', '_')}_silver.json").write_text(json.dumps(out, indent=1))
    print({k: out[k]["macro_f1"] for k in ("disclosure_all", "disclosure_test_half", "locus_all")})


if __name__ == "__main__":
    main()
