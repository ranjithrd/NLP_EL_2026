"""raw/*.jsonl -> data/processed/{incidents.jsonl, funnel.json, samples.json}

Postmortem text is kept apart from the live update log, so "cause on the status page"
and "cause in the later postmortem" are measured separately.

    python -m src.data.build_dataset
"""

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from datetime import datetime

from src.data.pipeline import is_scheduled_maintenance, normalize_text, segment_sentences
from src.paths import DATA_DIR

RAW, OUT = DATA_DIR / "raw", DATA_DIR / "processed"
SEED = 20261124
IMPACT_RE = re.compile(r"degrad|delay|fail|error|unavailab|outage|down\b|disrupt|latenc|slow|unable|issue|interrupt|timeout|not (?:be )?able|impact|intermittent|lag|problem|affect|elevated", re.I)
CAUSE_RE = re.compile(r"\b(?:due to|caused by|because|triggered by|root cause|result(?:ed|ing)? (?:of|from|in)|stem(?:med|ming) from|attributed to|led to|traced to|following an?|upstream|third[- ]party|provider|partner|misconfigur\w*|bug|regression|rolled? ?back|revert\w*|faulty|fiber|power|overload\w*|capacity)\b", re.I)
IDENT_RE = re.compile(r"\b(?:identified|found|determined|isolated|discovered)\b.{0,60}\b(?:cause|issue|source|problem|root)\b|\b(?:cause|issue|source|problem)\b.{0,40}\b(?:identified|found|determined|isolated)\b", re.I)
EN = set("the and to of is we are for with have been this that in a on as our has may was".split())


def ts(x):
    return datetime.fromisoformat(x.replace("Z", "+00:00")) if x else None


def is_english(text):
    w = re.findall(r"[^\W\d_]+", text.lower())
    return len(w) < 8 or sum(t in EN for t in w) / len(w) >= 0.12


def shingles(text):
    w = re.findall(r"[a-z]+", text.lower())
    return frozenset(zip(w, w[1:], w[2:])) or frozenset([tuple(w)])


def normalise(rec):
    d, updates, pm = rec["raw"], [], ""
    raw_ups = sorted(d.get("incident_updates", []), key=lambda u: str(u.get("display_at") or u.get("created_at")))
    for u in raw_ups:
        body = u.get("body") or ""
        if u.get("status") == "postmortem":
            pm = pm or body
            continue
        sents = segment_sentences(body)
        if not sents:
            continue
        created, upd = ts(u.get("created_at")), ts(u.get("updated_at"))
        updates.append({"status": u.get("status") or "update", "at": u.get("display_at") or u.get("created_at"),
                        "body": normalize_text(body), "sentences": sents,
                        "edited_after_hours": round((upd - created).total_seconds() / 3600, 2) if upd and created else None})
    pm = pm or d.get("postmortem_body") or ""
    title = normalize_text(d["name"])
    start = d.get("started_at") or d.get("created_at")
    end = d.get("resolved_at") or next((u["at"] for u in updates if u["status"] == "resolved"), None) or (updates[-1]["at"] if updates else None)
    dur = (ts(end) - ts(start)).total_seconds() / 60 if start and end else None
    text = " ".join(u["body"] for u in updates)
    return {"incident_id": f"{rec['company_id']}:{rec['code']}", "company_id": rec["company_id"], "title": title,
            "impact": d.get("impact") or "unknown", "created_at": d.get("created_at"), "year": int(str(d["created_at"])[:4]),
            "duration_min": round(dur, 1) if dur is not None else None, "n_updates": len(updates),
            "n_components": len(d.get("components") or []), "updates": updates, "text": text,
            "postmortem": normalize_text(pm), "postmortem_at": d.get("postmortem_published_at"),
            "late_edit": any((u["edited_after_hours"] or 0) >= 1 for u in updates),
            "single_update": len(updates) == 1, "n_words": len(text.split()),
            "postmortem_linked": "<URL>" in text and bool(re.search(r"post-?mortem|root cause|rca|blog|incident report", text, re.I)),
            "deferred_to_postmortem": bool(re.search(r"(?:will|to) be (?:shared|published|posted|provided|available)[^.]*|(?:share|publish|post|provide)[^.]{0,60}", text, re.I)
                                           and re.search(r"post-?mortem|root cause analysis|\brca\b|incident report|more detailed analysis", text, re.I)),
            "scheduled": bool(d.get("scheduled_for"))}


def cluster(incs, threshold=0.6):
    """Template clusters per company (word-trigram Jaccard); also used as CV groups."""
    by = defaultdict(list)
    for x in incs:
        by[x["company_id"]].append(x)
    for cid, xs in by.items():
        reps = []
        for x in sorted(xs, key=lambda z: z["created_at"]):
            sh = shingles(x["text"])
            for rid, rs in reps:
                if min(len(sh), len(rs)) / max(len(sh), len(rs)) < threshold:
                    continue
                if len(sh & rs) / len(sh | rs) >= threshold:
                    x["cluster"] = rid
                    break
            else:
                x["cluster"] = x["incident_id"]
                reps.append((x["incident_id"], sh))
    sizes = Counter(x["cluster"] for x in incs)
    for x in incs:
        x["cluster_size"] = sizes[x["cluster"]]
        x["is_representative"] = x["cluster"] == x["incident_id"]


def common_cause(incs):
    """Flag days on which >=4 companies name the same upstream in their text."""
    ups = ["aws", "amazon web services", "cloudflare", "azure", "google cloud", "gcp", "fastly", "openai", "anthropic"]
    day = defaultdict(set)
    for x in incs:
        for u in ups:
            if re.search(rf"\b{u}\b", x["text"], re.I) and u != x["company_id"]:
                day[(x["created_at"][:10], u)].add(x["company_id"])
    hot = {k for k, v in day.items() if len(v) >= 4}
    for x in incs:
        x["common_cause"] = any((x["created_at"][:10], u) in hot and re.search(rf"\b{u}\b", x["text"], re.I) for u in ups)
    return sorted(f"{d} {u} ({len(day[(d, u)])} companies)" for d, u in hot)


def draw_samples(pool):
    """Disjoint stratified samples. Strata are lexical (not model labels); weights are recorded."""
    rng = random.Random(SEED)
    strata = defaultdict(list)
    for x in pool:
        s = "cause_words" if CAUSE_RE.search(x["title"] + " " + x["text"]) else "identified_words" if IDENT_RE.search(x["text"]) else "other"
        x["stratum"] = s
        strata[s].append(x)
    sets = {"locked_test": (80, 20, 20), "agreement": (110, 25, 25), "pilot": (18, 6, 6), "silver": (140, 30, 30), "main": (260, 70, 70)}
    out, sizes = {}, {k: len(v) for k, v in strata.items()}
    order = {}
    for s in ("cause_words", "identified_words", "other"):
        xs = sorted(strata[s], key=lambda z: z["incident_id"])
        rng.shuffle(xs)
        order[s] = xs
    pos = Counter()
    for name, counts in sets.items():
        items = []
        for s, n in zip(("cause_words", "identified_words", "other"), counts):
            got = order[s][pos[s]:pos[s] + n]
            pos[s] += len(got)
            items += [{"incident_id": g["incident_id"], "stratum": s, "weight": round(sizes[s] / len(got), 4)} for g in got]
        rng.shuffle(items)
        out[name] = items
    return out, sizes


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    recs = [json.loads(l) for p in sorted(RAW.glob("*.jsonl")) for l in open(p, encoding="utf-8")]
    seen, incs, funnel = set(), [], Counter(raw=len(recs))
    for r in recs:
        x = normalise(r)
        if x["incident_id"] in seen:
            funnel["drop_duplicate_id"] += 1
        elif not x["updates"]:
            funnel["drop_no_text"] += 1
        else:
            seen.add(x["incident_id"])
            incs.append(x)
    keep, planned = [], []
    for x in incs:
        probe = {"impact": x["impact"], "title": x["title"], "updates": x["updates"]}
        (planned if x["scheduled"] or is_scheduled_maintenance(probe) else keep).append(x)
    funnel["drop_planned"] = len(planned)
    english = [x for x in keep if is_english(x["text"])]
    funnel["drop_non_english"] = len(keep) - len(english)
    unplanned = [x for x in english if x["impact"] not in ("none", "unknown") or IMPACT_RE.search(x["title"] + " " + x["text"])]
    funnel["drop_no_user_impact"] = len(english) - len(unplanned)
    funnel["unplanned_user_impacting"] = len(unplanned)
    cluster(unplanned)
    hot = common_cause(unplanned)
    reps = [x for x in unplanned if x["is_representative"]]
    funnel["drop_templated_near_duplicates"] = len(unplanned) - len(reps)
    funnel["analysable"] = len(reps)
    samples, strata = draw_samples(reps)
    with open(OUT / "incidents.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for x in sorted(unplanned, key=lambda z: z["incident_id"]):
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    # Samples are drawn once. Labels refer to them, so an existing draw is never replaced.
    frozen = OUT / "samples.json"
    if frozen.exists():
        ids = {x["incident_id"] for x in unplanned}
        missing = [s["incident_id"] for v in json.loads(frozen.read_text()).values() for s in v if s["incident_id"] not in ids]
        if missing:
            raise SystemExit(f"samples.json is frozen but {len(missing)} sampled incidents are no longer in the dataset")
    else:
        frozen.write_text(json.dumps(samples, indent=1), encoding="utf-8", newline="\n")
    (OUT / "samples.sha256").write_text(hashlib.sha256(frozen.read_bytes()).hexdigest() + "  samples.json\n", encoding="utf-8")
    (OUT / "funnel.json").write_text(json.dumps({
        "funnel": dict(funnel), "strata": strata, "companies": len({x["company_id"] for x in reps}),
        "common_cause_days": hot, "years": dict(sorted(Counter(x["year"] for x in reps).items())),
        "per_company": {c: {"unplanned": sum(x["company_id"] == c for x in unplanned), "analysable": sum(x["company_id"] == c for x in reps)}
                        for c in sorted({x["company_id"] for x in unplanned})}}, indent=2), encoding="utf-8")
    print(json.dumps(json.loads((OUT / "funnel.json").read_text()), indent=1))


if __name__ == "__main__":
    main()
