"""Collect real incident histories from public Statuspage sites.

Walks <host>/history.json (three months per page) and fetches every incident's
full update log from <host>/incidents/<code>.json. Resumable: incidents already
in data/raw/<company>.jsonl are skipped. One thread and one request at a time
per host, with a pause between requests.

    python -m src.data.collect            # collect
    python -m src.data.collect --probe    # only list reachable hosts and sizes
"""

import argparse
import hashlib
import json
import random
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from src.paths import DATA_DIR

RAW_DIR = DATA_DIR / "raw"
USER_AGENT = "Mozilla/5.0 (compatible; academic-research)"
PAGES = 12           # 12 pages x 3 months = 3 years
MAX_PER_COMPANY = 800  # uniform random sample above this; fraction is logged
PAUSE = 0.35
DETAIL_CAP, CAP_EXEMPT = 320, {"github"}  # codes are random ids, so a prefix of the sorted codes is a uniform sample
SEED = 20261124

# Excluded: datadog (403), sendgrid (same page as twilio). Cloudflare, OpenAI and other
# non-Statuspage sites are collected by collect_other.py.
HOSTS = {
    "github": "www.githubstatus.com",
    "stripe": "www.stripestatus.com",
    "anthropic": "status.claude.com", "circleci": "status.circleci.com",
 "bitbucket": "bitbucket.status.atlassian.com",
    "jira": "jira-software.status.atlassian.com", "trello": "trello.status.atlassian.com",
    "twilio": "status.twilio.com",
    "vercel": "www.vercel-status.com",
    "mongodb": "status.mongodb.com", "digitalocean": "status.digitalocean.com",
    "dropbox": "status.dropbox.com", "zoom": "www.zoomstatus.com",
    "discord": "discordstatus.com", "reddit": "www.redditstatus.com",
    "linode": "status.linode.com", "netlify": "www.netlifystatus.com",
    "npm": "status.npmjs.org", "newrelic": "status.newrelic.com",
    "snowflake": "status.snowflake.com", "render": "status.render.com",
    "elastic": "status.elastic.co",
    "coinbase": "status.coinbase.com", "figma": "status.figma.com",
    "segment": "status.segment.com", "mailgun": "status.mailgun.com",
}

_lock = threading.Lock()


def say(*a):
    with _lock:
        print(*a, flush=True)


def get_json(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 401, 410):
                raise
            time.sleep((5 if e.code == 429 else 2) * (i + 1))
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"gave up: {url}")


def list_codes(host, pages=PAGES):
    found, span = {}, []
    for p in range(1, pages + 1):
        d = get_json(f"https://{host}/history.json?page={p}")
        for m in d["months"]:
            span.append(f"{m['year']}-{m['name']}")
            for inc in m["incidents"]:
                found[inc["code"]] = {"code": inc["code"], "impact": inc["impact"], "name": inc["name"]}
        time.sleep(PAUSE)
    return found, (span[-1], span[0]) if span else None


def collect(company, host):
    try:
        found, span = list_codes(host)
    except Exception as e:
        say(f"SKIP {company}: {e!r}")
        return {"company": company, "host": host, "error": repr(e)}
    (RAW_DIR / "index").mkdir(parents=True, exist_ok=True)
    (RAW_DIR / "index" / f"{company}.json").write_text(json.dumps(list(found.values()), indent=0), encoding="utf-8")
    # planned work is counted from the index and never sampled into the detail fetch
    planned = [c for c, x in found.items() if x["impact"] == "maintenance"]
    codes = sorted(c for c in found if c not in set(planned))
    eligible = len(codes)
    if eligible > MAX_PER_COMPANY:
        codes = sorted(random.Random(SEED).sample(codes, MAX_PER_COMPANY))
    if company not in CAP_EXEMPT:
        codes = codes[:DETAIL_CAP]
    out = RAW_DIR / f"{company}.jsonl"
    done = set()
    if out.exists():
        with open(out, encoding="utf-8") as f:
            done = {json.loads(line)["code"] for line in f}
    failed = []
    with open(out, "a", encoding="utf-8", newline="\n") as f:
        for c in codes:
            if c in done:
                continue
            try:
                d = get_json(f"https://{host}/incidents/{c}.json")
                f.write(json.dumps({"code": c, "company_id": company, "host": host,
                                    "fetched_at": datetime.now(timezone.utc).isoformat(), "raw": d}) + "\n")
                f.flush()
            except Exception as e:
                failed.append([c, repr(e)])
            time.sleep(PAUSE)
    say(f"DONE {company}: listed={len(found)} planned={len(planned)} eligible={eligible} targeted={len(codes)} failed={len(failed)} span={span}")
    return {"company": company, "host": host, "span": span, "listed": len(found), "planned_in_index": len(planned),
            "eligible": eligible, "targeted": len(codes), "sampling_fraction": len(codes) / eligible if eligible else None,
            "failed": failed}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    args = ap.parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if args.probe:
        def probe(item):
            try:
                d = get_json(f"https://{item[1]}/history.json?page=1", tries=1)
                return item[0], sum(len(m["incidents"]) for m in d["months"])
            except Exception as e:
                return item[0], repr(e)
        with ThreadPoolExecutor(12) as ex:
            for c, r in ex.map(probe, HOSTS.items()):
                say(c, r)
        return
    with ThreadPoolExecutor(len(HOSTS)) as ex:
        log = list(ex.map(lambda kv: collect(*kv), HOSTS.items()))
    for r in log:
        p = RAW_DIR / f"{r['company']}.jsonl"
        if p.exists():
            r["fetched"] = sum(1 for _ in open(p, encoding="utf-8"))
            r["sampling_fraction"] = r["fetched"] / r["eligible"] if r.get("eligible") else None
            r["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    (RAW_DIR / "manifest.json").write_text(json.dumps(
        {"collected_at": datetime.now(timezone.utc).isoformat(), "pages": PAGES, "max_per_company": MAX_PER_COMPANY,
         "seed": SEED, "sources": log}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
