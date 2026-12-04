"""Build the results explorer, webapp/index.html. Every figure comes from the production sentence pipeline.

    python -m src.webapp.build
Reads results/final_eval.json, results/pipeline_predictions.jsonl, results/population_methods.json and data/processed/incidents.jsonl.
Only short excerpts (one sentence per incident) are embedded, never full update text.
"""

import json
import re
from collections import Counter, defaultdict

from src.data.build_dataset import IDENT_RE
from src.evaluation.company_stats import wilson
from src.evaluation.labels import incidents
from src.paths import DATA_DIR, REPO_ROOT

R = REPO_ROOT / "results"
OUT = REPO_ROOT / "webapp"
NAMES = {"github": "GitHub", "stripe": "Stripe", "anthropic": "Anthropic", "circleci": "CircleCI", "bitbucket": "Bitbucket", "jira": "Jira", "trello": "Trello", "twilio": "Twilio",
         "vercel": "Vercel", "mongodb": "MongoDB Atlas", "digitalocean": "DigitalOcean", "dropbox": "Dropbox", "zoom": "Zoom", "discord": "Discord", "reddit": "Reddit", "linode": "Linode (Akamai)",
         "netlify": "Netlify", "npm": "npm", "newrelic": "New Relic", "snowflake": "Snowflake", "render": "Render", "elastic": "Elastic Cloud", "coinbase": "Coinbase", "figma": "Figma",
         "segment": "Segment", "mailgun": "Mailgun", "cloudflare": "Cloudflare", "docker": "Docker", "plaid": "Plaid", "openai": "OpenAI", "supabase": "Supabase", "flyio": "Fly.io",
         "hashicorp": "HashiCorp", "slack": "Slack", "googlecloud": "Google Cloud"}
CATEGORY = {"github": "Developer tools", "circleci": "Developer tools", "bitbucket": "Developer tools", "npm": "Developer tools", "docker": "Developer tools", "hashicorp": "Developer tools",
            "jira": "Collaboration", "trello": "Collaboration", "slack": "Collaboration", "zoom": "Collaboration", "discord": "Collaboration", "figma": "Collaboration", "dropbox": "Collaboration",
            "vercel": "Hosting and cloud", "netlify": "Hosting and cloud", "render": "Hosting and cloud", "flyio": "Hosting and cloud", "digitalocean": "Hosting and cloud", "linode": "Hosting and cloud",
            "cloudflare": "Hosting and cloud", "googlecloud": "Hosting and cloud",
            "mongodb": "Data and observability", "snowflake": "Data and observability", "elastic": "Data and observability", "supabase": "Data and observability", "newrelic": "Data and observability", "segment": "Data and observability",
            "stripe": "Payments and finance", "plaid": "Payments and finance", "coinbase": "Payments and finance",
            "twilio": "Messaging", "mailgun": "Messaging", "openai": "AI", "anthropic": "AI", "reddit": "Consumer"}
PRESETS = {"Typical SaaS startup": ["github", "vercel", "stripe", "slack", "mongodb", "twilio"], "AI product": ["openai", "anthropic", "supabase", "vercel", "github"],
           "Developer platform": ["github", "circleci", "docker", "npm", "render"], "Payments and fintech": ["stripe", "plaid", "coinbase", "twilio"],
           "Atlassian shop": ["jira", "bitbucket", "trello", "zoom"]}
SHORT = {"cloudflare": "latest 50 incidents only", "docker": "latest 25 incidents only", "plaid": "latest 25 incidents only", "openai": "about three months only",
         "supabase": "about three months only", "flyio": "about three months only", "hashicorp": "about three months only", "slack": "short public feed", "googlecloud": "short public feed"}
SAMPLED = {"twilio": 0.05, "anthropic": 0.35, "coinbase": 0.51, "zoom": 0.59}


def sentence(x, key):
    if key == "title":
        return x["title"]
    u, s = map(int, key.split("."))
    return x["updates"][u]["sentences"][s]


def clip(t, n=240):
    t = re.sub(r"\s+", " ", t.replace("<URL>", "[link]")).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def stats(ids, P, inc):
    """Disclosure, responsibility and specificity for a set of incidents, from the pipeline's per-incident results P."""
    st = [i for i in ids if P[i]["cause_stated"]]
    k, n = len(st), len(ids)
    lo, hi = wilson(k, n)
    loc, spec = Counter(P[i]["locus"] for i in st), Counter(P[i]["specificity"] for i in st)
    years = {}
    for y in (2024, 2025, 2026):
        yi = [i for i in ids if inc[i]["year"] == y]
        if len(yi) >= 10:
            years[str(y)] = round(sum(P[i]["cause_stated"] for i in yi) / len(yi), 3)
    return {"stated": k, "rate": round(k / n, 4), "ci": [round(lo, 4), round(hi, 4)],
            "external": round((loc["external"] + loc["mixed"]) / k, 3) if k else None, "internal": round(loc["internal"] / k, 3) if k else None,
            "spec": {str(s): round(spec[s] / k, 3) for s in (1, 2, 3)} if k else None, "years": years}


def main():
    f = json.loads((R / "final_eval.json").read_text())
    P = {}
    with open(R / "pipeline_predictions.jsonl", encoding="utf-8") as fh:  # the production sentence pipeline on every incident
        for line in fh:
            p = json.loads(line)
            P[p["incident_id"]] = p
    meta = json.loads((R / "population_methods.json").read_text())
    inc = incidents()
    by = defaultdict(list)
    for i in P:
        by[inc[i]["company_id"]].append(i)
    companies = {}
    for c, ids in sorted(by.items()):
        st = [i for i in ids if P[i]["cause_stated"]]
        # examples: up to 3 incidents where the pipeline found a cause, quoting the sentence it picked (most recent first), 1 without
        ex = []
        for i in sorted(st, key=lambda i: inc[i]["created_at"], reverse=True)[:3]:
            x = inc[i]
            ex.append({"date": x["created_at"][:10], "title": clip(x["title"], 110), "quote": clip(sentence(x, P[i]["top_key"])), "stated": True,
                       "locus": P[i]["locus"], "spec": P[i]["specificity"], "p": P[i]["p"]})
        silent = sorted((i for i in ids if not P[i]["cause_stated"]), key=lambda i: inc[i]["created_at"], reverse=True)
        for i in silent[:1]:
            x = inc[i]
            last = x["updates"][-1]["sentences"][0] if x["updates"] else ""
            ex.append({"date": x["created_at"][:10], "title": clip(x["title"], 110), "quote": clip(last), "stated": False, "locus": "none", "spec": 0, "p": P[i]["p"]})
        companies[c] = {"name": NAMES.get(c, c), "category": CATEGORY.get(c, "Other"), "n": len(ids), **stats(ids, P, inc),
                        "edited_late": round(sum(inc[i]["late_edit"] for i in ids) / len(ids), 3), "short": SHORT.get(c), "sampled": SAMPLED.get(c), "examples": ex}
    reps = list(P)
    rate = lambda ids: round(sum(P[i]["cause_stated"] for i in ids) / len(ids), 4) if ids else None
    upd = (("1", lambda n: n == 1), ("2-3", lambda n: 2 <= n <= 3), ("4-6", lambda n: 4 <= n <= 6), ("7+", lambda n: n >= 7))
    head = stats(reps, P, inc)
    st = [i for i in reps if P[i]["cause_stated"]]
    head["external_only"] = round(sum(P[i]["locus"] == "external" for i in st) / len(st), 4)
    ag, cv = meta["agreement_with_unseen_labels"]["sentence"], f["cv_all_910_sentence_pipeline"]
    funnel = json.loads((DATA_DIR / "processed" / "funnel.json").read_text())
    data = {"generated": funnel["funnel"], "companies_total": funnel["companies"], "headline": head,
            "drivers": {"updates": {k: rate([i for i in reps if g(inc[i]["n_updates"])]) for k, g in upd},
                        "impact": {k: rate([i for i in reps if inc[i]["impact"] == k]) for k in ("none", "minor", "major", "critical")},
                        "edited": rate([i for i in reps if inc[i]["late_edit"]]), "not_edited": rate([i for i in reps if not inc[i]["late_edit"]])},
            "reliability": {"trained_on": meta["trained_on"], "unseen_n": ag["n"], "unseen_kappa": ag["disclosure_kappa"], "unseen_ci": ag["disclosure_kappa_ci95"],
                            "unseen_locus": ag["locus_kappa"], "unseen_spec": ag["specificity_qwk"], "label_rate": ag["label_rate_on_unseen"], "pipeline_rate": ag["rate_on_unseen"],
                            "test_n": f["test_n"], "test_kappa": round(f["disclosure"]["sentence pipeline (±1 context)"]["kappa"], 3), "cv_kappa": round(cv["disclosure"]["kappa"], 3)},
            "companies": companies, "presets": PRESETS}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    tpl = (REPO_ROOT / "src" / "webapp" / "template.html").read_text(encoding="utf-8")
    page = tpl.replace("/*__DATA__*/null", blob)
    (OUT / "index.html").write_text("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
                                    "<style>html{color-scheme:light}body{margin:0;font:14px system-ui,sans-serif}img{max-width:100%}[hidden]{display:none!important}</style>\n</head>\n<body>\n" + page + "\n</body>\n</html>\n", encoding="utf-8")
    print("wrote webapp/index.html", round(len(page) / 1024), "KB;", len(companies), "companies; headline", head["rate"])
    # the pipeline page runs the exported model in the browser (python -m src.webapp.export_model writes it)
    src = REPO_ROOT / "src" / "webapp"
    pp = ((src / "pipeline_template.html").read_text(encoding="utf-8").replace("/*__CORE__*/", (src / "pipeline_core.js").read_text(encoding="utf-8"))
          .replace("/*__MODEL__*/null", (R / "pipeline_model.json").read_text()).replace("/*__EXAMPLES__*/null", (src / "pipeline_examples.json").read_text())
          .replace("/*__REL__*/null", json.dumps(data["reliability"])))
    (OUT / "pipeline.html").write_text(pp, encoding="utf-8")
    print("wrote webapp/pipeline.html", round(len(pp) / 1024), "KB")


if __name__ == "__main__":
    main()
