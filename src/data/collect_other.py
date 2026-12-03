"""Collect sites without Statuspage history.json; normalise to the collect.py record shape.

Coverage differs and is recorded in data/raw/manifest_other.json:
  latest-N snapshots : cloudflare, docker, plaid    (api/v2/incidents.json)
  ~3 months          : openai, supabase, flyio, hashicorp (data embedded in /history)
  full public feed   : slack, googlecloud
"""

import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone

from src.data.collect import RAW_DIR, USER_AGENT

API_V2 = {"cloudflare": "www.cloudflarestatus.com", "docker": "www.dockerstatus.com", "plaid": "status.plaid.com"}
EMBEDDED = {"openai": "status.openai.com", "supabase": "status.supabase.com",
            "flyio": "status.flyio.net", "hashicorp": "status.hashicorp.com"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def from_api_v2(host):
    for d in json.loads(get(f"https://{host}/api/v2/incidents.json"))["incidents"]:
        yield d["id"], d


def from_embedded(host):
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', get(f"https://{host}/history"), re.S)
    s = "".join(json.loads('"' + c + '"') for c in chunks)
    dec, seen = json.JSONDecoder(), set()
    # incident objects are the ones holding both "name" and "updates"
    for m in re.finditer(r'"updates":\[\{', s):
        depth, i = 0, m.start()
        while i >= 0:  # walk back to the brace that opens the enclosing object
            if s[i] == "}":
                depth += 1
            elif s[i] == "{":
                if depth == 0:
                    break
                depth -= 1
            i -= 1
        try:
            o, _ = dec.raw_decode(s[i:])
        except ValueError:
            continue
        if "name" not in o or o["id"] in seen:
            continue
        seen.add(o["id"])
        ups = [{"id": u["id"], "status": u.get("to_status"), "body": u.get("message_string") or "",
                "created_at": u["published_at"], "display_at": u["published_at"], "updated_at": None} for u in o["updates"]]
        worst = [x.get("worst_component_status") for x in o.get("status_summaries", [])]
        impact = "maintenance" if o.get("type") == "maintenance" else (
            "critical" if "full_outage" in worst else "major" if "partial_outage" in worst else
            "minor" if "degraded_performance" in worst else "none")
        yield o["id"], {"id": o["id"], "name": o["name"], "status": o.get("status"), "impact": impact,
                        "created_at": o["published_at"], "resolved_at": None, "incident_updates": ups,
                        "components": [{"name": c} for c in {a.get("component_id") for a in (o.get("affected_components") or []) if isinstance(a, dict)}]}


def from_slack():
    for d in json.loads(get("https://slack-status.com/api/v2.0.0/history")):
        ups = [{"id": f"{d['id']}-{i}", "status": None, "body": n["body"], "created_at": n["date_created"],
                "display_at": n["date_created"], "updated_at": None} for i, n in enumerate(d["notes"])]
        impact = {"incident": "minor", "outage": "major", "notice": "none", "maintenance": "maintenance"}.get(d["type"], "unknown")
        yield str(d["id"]), {"id": str(d["id"]), "name": d["title"], "status": d["status"], "impact": impact,
                             "created_at": d["date_created"], "resolved_at": d["date_updated"], "incident_updates": ups,
                             "components": [{"name": s} for s in d.get("services", [])]}


def from_gcp():
    for d in json.loads(get("https://status.cloud.google.com/incidents.json")):
        ups = [{"id": f"{d['id']}-{i}", "status": u.get("status"), "body": u.get("text") or "", "created_at": u["when"],
                "display_at": u["when"], "updated_at": u.get("modified")} for i, u in enumerate(d["updates"])]
        impact = {"low": "minor", "medium": "major", "high": "critical"}.get(d.get("severity"), "unknown")
        yield d["id"], {"id": d["id"], "name": d["external_desc"], "status": "resolved" if d.get("end") else "open",
                        "impact": impact, "created_at": d["begin"], "resolved_at": d.get("end"), "incident_updates": ups,
                        "components": [{"name": p["title"]} for p in d.get("affected_products", [])]}


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    jobs = ([(c, h, lambda h=h: from_api_v2(h), "latest-N snapshot") for c, h in API_V2.items()]
            + [(c, h, lambda h=h: from_embedded(h), "about three months") for c, h in EMBEDDED.items()]
            + [("slack", "slack-status.com", from_slack, "public history feed"),
               ("googlecloud", "status.cloud.google.com", from_gcp, "public history feed")])
    log = []
    for company, host, fn, coverage in jobs:
        rec = {"company": company, "host": host, "coverage": coverage}
        try:
            rows = list(fn())
            now = datetime.now(timezone.utc).isoformat()
            p = RAW_DIR / f"{company}.jsonl"
            p.write_text("".join(json.dumps({"code": c, "company_id": company, "host": host, "fetched_at": now, "raw": d}) + "\n"
                                 for c, d in rows), encoding="utf-8", newline="\n")
            dates = sorted(str(d["created_at"])[:10] for _, d in rows)
            rec.update(fetched=len(rows), span=[dates[0], dates[-1]] if dates else None,
                       sampling_fraction=1.0, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        except Exception as e:
            rec["error"] = repr(e)
        log.append(rec)
        print(rec, flush=True)
    (RAW_DIR / "manifest_other.json").write_text(json.dumps(
        {"collected_at": datetime.now(timezone.utc).isoformat(), "sources": log}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
