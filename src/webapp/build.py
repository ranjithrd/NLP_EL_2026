"""Build the results explorer: webapp/index.html (standalone) and webapp/artifact.html (fragment for publishing).

    python -m src.webapp.build
Reads results/final_eval.json, results/population_predictions.jsonl and data/processed/incidents.jsonl.
Only short excerpts (one sentence per incident) are embedded, never full update text.
"""

import json
import re
from collections import Counter, defaultdict

from src.data.build_dataset import IDENT_RE
from src.evaluation.company_stats import wilson
from src.evaluation.labels import incidents
from src.models.rules_v3 import RuleClassifierV3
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


def main():
    f = json.loads((R / "final_eval.json").read_text())
    pop = {}
    with open(R / "population_predictions.jsonl", encoding="utf-8") as fh:
        for line in fh:
            p = json.loads(line)
            pop[p["incident_id"]] = p
    inc, v3 = incidents(), RuleClassifierV3()
    by = defaultdict(list)
    for i in pop:
        by[inc[i]["company_id"]].append(i)
    companies = {}
    for c, ids in sorted(by.items()):
        st = [i for i in ids if pop[i]["cause_stated"]]
        k, n = len(st), len(ids)
        lo, hi = wilson(k, n)
        known = sum((pop[i]["claims_known_unstated"] if "claims_known_unstated" in pop[i] else v3.classify_incident(inc[i])["claims_known_unstated"]) for i in ids if not pop[i]["cause_stated"])
        years = {}
        for y in (2024, 2025, 2026):
            yi = [i for i in ids if inc[i]["year"] == y]
            if len(yi) >= 10:
                years[str(y)] = round(sum(pop[i]["cause_stated"] for i in yi) / len(yi), 3)
        loc = Counter(pop[i]["locus"] for i in st)
        spec = Counter(pop[i]["specificity"] for i in st)
        # examples: up to 3 labelled as stating a cause where the model also found the cause sentence (most recent first), 1 without
        ex = []
        for i in sorted((i for i in st if pop[i].get("top_key")), key=lambda i: inc[i]["created_at"], reverse=True)[:3]:
            x = inc[i]
            ex.append({"date": x["created_at"][:10], "title": clip(x["title"], 110), "quote": clip(sentence(x, pop[i]["top_key"])), "stated": True,
                       "locus": pop[i]["locus"], "spec": pop[i]["specificity"]})
        silent = sorted((i for i in ids if not pop[i]["cause_stated"]), key=lambda i: inc[i]["created_at"], reverse=True)
        for i in silent[:1]:
            x = inc[i]
            last = x["updates"][-1]["sentences"][0] if x["updates"] else ""
            ex.append({"date": x["created_at"][:10], "title": clip(x["title"], 110), "quote": clip(last), "stated": False, "locus": "none", "spec": 0})
        companies[c] = {"name": NAMES.get(c, c), "category": CATEGORY.get(c, "Other"), "n": n, "stated": k, "rate": round(k / n, 4), "ci": [round(lo, 4), round(hi, 4)],
                        "external": round((loc["external"] + loc["mixed"]) / k, 3) if k else None, "internal": round(loc["internal"] / k, 3) if k else None,
                        "spec": {str(s): round(spec[s] / k, 3) for s in (1, 2, 3)} if k else None, "known_unstated": round(known / n, 3),
                        "edited_late": round(sum(inc[i]["late_edit"] for i in ids) / n, 3), "years": years,
                        "short": SHORT.get(c), "sampled": SAMPLED.get(c), "examples": ex}
    ws, pv = f["weighted_shares"], f["prevalence"]["rules v3, all 910 labels"]["labels_only"]
    systems = []
    alias = {"sentence pipeline (±1 context)": ("sentence pipeline", "sentence pipeline (ordinal)"), "TF-IDF + LR (company masked)": ("TF-IDF (two-stage)", "TF-IDF (two-stage)"),
             "rules v4": ("rules v4", "rules v4"), "rules v3": ("rules v3", "rules v3"), "rules v2 (inherited)": ("rules v2 (inherited)", "rules v2 (inherited)")}
    for name, v in sorted(f["disclosure"].items(), key=lambda z: -z[1]["kappa"]):
        if name in ("sentence pipeline (no context)", "TF-IDF + LR (company visible)"):
            continue
        a = alias.get(name)
        systems.append({"name": name.replace(" (±1 context)", "").replace(" (inherited)", "").replace(" (company masked)", ""), "disclosure": round(v["kappa"], 3),
                        "ci": [round(x, 3) for x in v["kappa_ci95"]], "locus": round(f["locus"][a[0]]["kappa"], 3) if a else None, "spec": round(f["specificity"][a[1]]["qwk"], 3) if a else None})
    funnel = json.loads((DATA_DIR / "processed" / "funnel.json").read_text())
    pop_s = f["population"]
    data = {"generated": funnel["funnel"], "companies_total": funnel["companies"], "headline": {"rate": pv["est"], "ci": pv["ci95"], "external": ws["locus_given_cause"]["external"],
            "internal": ws["locus_given_cause"]["internal"], "spec3": ws["specificity_given_cause"]["3"], "spec1": ws["specificity_given_cause"]["1"],
            "spec2": ws["specificity_given_cause"]["2"], "known_unstated": ws["claims_known_unstated"], "hedged": ws["hedged_given_cause"]},
            "drivers": {"updates": {k: v["rate"] for k, v in pop_s["by_updates"].items()}, "impact": {k: v["rate"] for k, v in pop_s["by_impact"].items()},
                        "edited": pop_s["late_edit"]["edited"]["rate"], "not_edited": pop_s["late_edit"]["not_edited"]["rate"]},
            "systems": systems, "test_n": f["test_n"], "dev_n": f["dev_n"], "cv": {k: round(v["kappa"], 3) for k, v in f.get("cv_all_910_sentence_pipeline", {}).items()},
            "cv_spec_qwk": round(f.get("cv_all_910_sentence_pipeline", {}).get("specificity", {}).get("qwk", 0), 3),
            "companies": companies, "presets": PRESETS}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    tpl = (REPO_ROOT / "src" / "webapp" / "template.html").read_text(encoding="utf-8")
    page = tpl.replace("/*__DATA__*/null", blob)
    (OUT / "artifact.html").write_text(page, encoding="utf-8")
    (OUT / "index.html").write_text("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
                                    "<style>html{color-scheme:light}body{margin:0;font:14px system-ui,sans-serif}img{max-width:100%}[hidden]{display:none!important}</style>\n</head>\n<body>\n" + page + "\n</body>\n</html>\n", encoding="utf-8")
    print("wrote webapp/index.html", round(len(page) / 1024), "KB;", len(companies), "companies")


if __name__ == "__main__":
    main()
