"""Data pipeline for cloud incident status pages.
Handles normalization, sentence segmentation, deduplication, maintenance filtering,
and funnel metrics logging.
"""

import html
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

# Regex patterns for cleaning and segmentation
HTML_TAG_RE = re.compile(r"<[^>]+>")
MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^\)]+)\)")
URL_RE = re.compile(r"https?://\S+|www\.\S+")
EMOJI_RE = re.compile(
    r"[\U00010000-\U0010ffff\u2600-\u26ff\u2700-\u27bf\u200d\ufe0f]",
    flags=re.UNICODE,
)
WHITESPACE_RE = re.compile(r"\s+")
TIMESTAMP_PREFIX_RE = re.compile(r"^\s*(\d{1,2}:\d{2}\s*(?:UTC|PST|PDT|EST|EDT|GMT)?\s*[-–—:]?\s*)", re.IGNORECASE)
ABBREVIATIONS = {"e.g.", "i.e.", "etc.", "vs.", "approx.", "dept.", "fig.", "no.", "dr.", "mr.", "ms."}
VERSION_RE = re.compile(r"\bv?\d+\.\d+(?:\.\d+)*\b")


def normalize_text(text: str) -> str:
    """Strip HTML, markdown, normalize unicode/whitespace, mask URLs, strip emoji."""
    if not text:
        return ""
    # Unicode NFKC, after decoding entities such as &nbsp;
    text = unicodedata.normalize("NFKC", html.unescape(text))
    # Links become their text plus a <URL> token. Tags are stripped before the token
    # is inserted, otherwise the tag stripper would delete the token itself.
    text = re.sub(r"<a\s[^>]*href=[^>]*>(.*?)</a>", r"\1 \\ue000", text, flags=re.I | re.S)
    text = HTML_TAG_RE.sub(" ", text)
    text = MARKDOWN_LINK_RE.sub("\\1 \ue000", text)
    text = URL_RE.sub("\ue000", text)
    text = text.replace("\\ue000", "\ue000").replace("\ue000", "<URL>")
    # Strip emoji
    text = EMOJI_RE.sub("", text)
    # Normalize whitespace
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text


def segment_sentences(text: str) -> List[str]:
    """Rule-augmented sentence segmentation that does not split on timestamps,

    version numbers, abbreviations, or bullet points.
    """
    # Line breaks, paragraphs and list items always end a sentence.
    parts = re.split(r"<br\s*/?>|</p>|</li>|\r?\n", html.unescape(text or ""), flags=re.I)
    if len(parts) > 1:
        return [s for p in parts for s in segment_sentences(p)]

    cleaned = normalize_text(text)
    if not cleaned:
        return []

    # Protect timestamps, e.g. "14:05 UTC." -> replace period with placeholder
    protected = re.sub(
        r"(\b\d{1,2}:\d{2}\s*(?:UTC|PST|PDT|EST|EDT|GMT)?)\.",
        r"\1<PROTECTED_PERIOD>",
        cleaned,
        flags=re.IGNORECASE,
    )
    # Protect abbreviations
    for abbr in ABBREVIATIONS:
        protected = re.sub(
            re.escape(abbr),
            abbr.replace(".", "<PROTECTED_PERIOD>"),
            protected,
            flags=re.IGNORECASE,
        )
    # Protect version numbers
    protected = re.sub(
        r"(\bv?\d+\.\d+)\.",
        r"\1<PROTECTED_PERIOD>",
        protected,
        flags=re.IGNORECASE,
    )

    # Standard sentence split on period, exclamation, or question mark followed by space or end
    raw_sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9<\"'‘“])", protected)

    sentences = []
    for s in raw_sentences:
        s_clean = s.replace("<PROTECTED_PERIOD>", ".").strip()
        if s_clean:
            sentences.append(s_clean)

    return sentences if sentences else [cleaned]


def is_scheduled_maintenance(incident: Dict[str, Any]) -> bool:
    """Check whether incident is scheduled maintenance or planned intervention."""
    impact = str(incident.get("impact", "")).lower()
    if impact == "maintenance":
        return True

    title = str(incident.get("title", "")).lower()
    maintenance_cues = [
        "scheduled maintenance",
        "planned maintenance",
        "routine maintenance",
        "maintenance window",
        "infrastructure upgrade",
        "planned network maintenance",
        "scheduled database upgrade",
        "quarterly maintenance",
    ]
    if any(cue in title for cue in maintenance_cues):
        return True

    for u in incident.get("updates", []):
        body = str(u.get("body", "")).lower()
        if "we will be performing scheduled maintenance" in body or "during this maintenance window" in body:
            return True

    return False


def compute_text_similarity(s1: str, s2: str) -> float:
    """Compute simple Jaccard token similarity for near-duplicate clustering."""
    t1 = set(re.findall(r"\w+", s1.lower()))
    t2 = set(re.findall(r"\w+", s2.lower()))
    if not t1 or not t2:
        return 0.0
    intersection = t1.intersection(t2)
    union = t1.union(t2)
    return len(intersection) / len(union)


def deduplicate_incidents(incidents: List[Dict[str, Any]], similarity_threshold: float = 0.90) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Group near-duplicates within the same company and time window (e.g. templated datacenter entries).

    Returns (unique_incidents, collapsed_templated_incidents).
    """
    unique: List[Dict[str, Any]] = []
    collapsed: List[Dict[str, Any]] = []

    # Sort chronologically
    sorted_incidents = sorted(incidents, key=lambda x: str(x.get("created_at", "")))

    company_bins: Dict[str, List[Dict[str, Any]]] = {}
    for inc in sorted_incidents:
        cid = inc.get("company_id", "unknown")
        company_bins.setdefault(cid, []).append(inc)

    for cid, inc_list in company_bins.items():
        reps: List[Dict[str, Any]] = []
        for inc in inc_list:
            full_text = inc.get("title", "") + " " + " ".join(u.get("body", "") for u in inc.get("updates", []))
            normalized = normalize_text(full_text)
            
            matched_rep = None
            for rep in reps:
                rep_text = rep.get("title", "") + " " + " ".join(u.get("body", "") for u in rep.get("updates", []))
                sim = compute_text_similarity(normalized, normalize_text(rep_text))
                if sim >= similarity_threshold:
                    matched_rep = rep
                    break

            if matched_rep:
                inc["templated_duplicate"] = True
                inc["duplicate_of"] = matched_rep["incident_id"]
                collapsed.append(inc)
                matched_rep.setdefault("duplicate_count", 0)
                matched_rep["duplicate_count"] += 1
            else:
                inc["templated_duplicate"] = False
                reps.append(inc)
                unique.append(inc)

    return unique, collapsed


def process_dataset(raw_incidents: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Full execution of the data filtering pipeline, generating processed data and funnel log."""
    raw_count = len(raw_incidents)

    # 1. Deduplication
    unique_incidents, templated_incidents = deduplicate_incidents(raw_incidents)
    deduped_count = len(unique_incidents)

    # 2. Maintenance Filtering
    unplanned_incidents = []
    maintenance_incidents = []
    for inc in unique_incidents:
        if is_scheduled_maintenance(inc):
            maintenance_incidents.append(inc)
        else:
            unplanned_incidents.append(inc)
    unplanned_count = len(unplanned_incidents)

    # 3. Analysable & Preprocessed
    analysable_incidents = []
    for inc in unplanned_incidents:
        processed_updates = []
        has_postmortem_link = False
        all_sentences = []

        for idx, u in enumerate(inc.get("updates", [])):
            body = u.get("body", "")
            if "<URL>" in normalize_text(body) or "postmortem" in body.lower() or "blog" in body.lower():
                has_postmortem_link = True
            
            sents = segment_sentences(body)
            all_sentences.extend(sents)
            processed_updates.append({
                "update_id": u.get("update_id", f"{inc['incident_id']}_u{idx}"),
                "status": u.get("status", "update"),
                "created_at": u.get("created_at"),
                "body_raw": body,
                "body_normalized": normalize_text(body),
                "sentences": sents,
                "position_index": idx
            })

        processed_inc = dict(inc)
        processed_inc["updates"] = processed_updates
        processed_inc["postmortem_linked"] = has_postmortem_link
        processed_inc["all_sentences"] = all_sentences
        processed_inc["sentence_count"] = len(all_sentences)
        processed_inc["update_count"] = len(processed_updates)

        # Drop empty incidents
        if len(all_sentences) > 0:
            analysable_incidents.append(processed_inc)

    analysable_count = len(analysable_incidents)

    funnel = {
        "raw_count": raw_count,
        "templated_dropped": len(templated_incidents),
        "deduped_count": deduped_count,
        "maintenance_dropped": len(maintenance_incidents),
        "unplanned_count": unplanned_count,
        "analysable_count": analysable_count,
        "timestamp_utc": datetime.now(timezone.utc).isoformat()
    }

    return {
        "analysable": analysable_incidents,
        "maintenance": maintenance_incidents,
        "templated": templated_incidents,
        "funnel": funnel
    }
