"""Sample status-page incidents with no stated cause and fetch the company's own later write-ups.

    python -m src.evaluation.blog_postmortems   # -> data/external/{sample,sources}.json
Matching is by date here; whether a match explains the incident is decided by reading
(data/external/judgements.json) and summarised by `--summarise`.
"""

import argparse
import html
import json
import random
import re
import time
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timezone

from src.evaluation.company_stats import wilson
from src.evaluation.labels import incidents
from src.models.rules_v3 import RuleClassifierV3
from src.paths import DATA_DIR, REPO_ROOT

OUT = DATA_DIR / "external"
UA = {"User-Agent": "Mozilla/5.0 (compatible; academic-research)"}
MONTHS = "january february march april may june july august september october november december".split()


def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:
        return f"ERR {e!r}"


def text(h):
    h = re.sub(r"<(script|style|nav|footer|svg)\b.*?</\1>", " ", h, flags=re.S | re.I)
    h = re.sub(r"</(p|h\d|li|div)>|<br\s*/?>", "\n", h, flags=re.I)
    return re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h)))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    inc, c = incidents(), RuleClassifierV3()
    by = defaultdict(list)
    for i, x in inc.items():
        if x["is_representative"] and x["company_id"] in ("github", "cloudflare", "stripe") and not c.classify_incident(x)["cause_stated"]:
            by[x["company_id"]].append(i)
    rng, sample = random.Random(7), {}
    for k in sorted(by):
        sample[k] = {"silent_population": len(by[k]), "ids": sorted(rng.sample(sorted(by[k]), min(30, len(by[k]))))}
    src = {"fetched_at": datetime.now(timezone.utc).isoformat(), "github_reports": {}, "cloudflare_posts": [], "stripe_rcas": ""}
    months = sorted({inc[i]["created_at"][:7] for i in sample["github"]["ids"]})
    for m in months:
        y, mo = m.split("-")
        name = MONTHS[int(mo) - 1]
        for u in (f"https://github.blog/news-insights/company-news/github-availability-report-{name}-{y}/",):
            h = get(u)
            src["github_reports"][m] = {"url": u, "text": "" if h.startswith("ERR") else text(h), "error": h if h.startswith("ERR") else None}
        time.sleep(0.5)
    for p in range(1, 6):
        h = get("https://blog.cloudflare.com/tag/post-mortem/" + (f"page/{p}/" if p > 1 else ""))
        for a in re.finditer(r'href="(/[a-z0-9\-]+/?)"[^>]*>\s*<h2[^>]*>(.*?)</h2>', h, re.S):
            src["cloudflare_posts"].append([a.group(1), text(a.group(2)).strip()])
        if p == 1:
            src["cloudflare_tag_text"] = text(h)[:6000]
        time.sleep(0.5)
    src["stripe_rcas"] = text(get("https://stripe.com/rcas"))[:1500]
    (OUT / "sample.json").write_text(json.dumps(sample, indent=1))
    (OUT / "sources.json").write_text(json.dumps(src, indent=1))
    print({k: (v["silent_population"], len(v["ids"])) for k, v in sample.items()})
    print({m: (len(v["text"]), v["error"]) for m, v in src["github_reports"].items()})
    print(src["cloudflare_posts"][:12], len(src["cloudflare_posts"]))
    print(src["stripe_rcas"][:300])


def summarise():
    s, j = json.loads((OUT / "sample.json").read_text()), json.loads((OUT / "judgements.json").read_text())
    out = {"method": j["method"], "by_company": {}}
    for k, v in s.items():
        J = j["incidents"]
        ids = [i for i in v["ids"] if not J.get(i, {}).get("exclude")]
        hit = [i for i in ids if J.get(i, {}).get("explained")]
        lo, hi = wilson(len(hit), len(ids))
        out["by_company"][k] = {"silent_population": v["silent_population"], "sampled": len(v["ids"]), "excluded_after_reading": len(v["ids"]) - len(ids), "n": len(ids),
                                "explained_externally": len(hit), "rate": len(hit) / len(ids) if ids else None, "ci95": [lo, hi],
                                "specificity": {i: J[i]["specificity"] for i in hit}}
    (REPO_ROOT / "results" / "blog_postmortems.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--summarise", action="store_true")
    summarise() if ap.parse_args().summarise else main()
