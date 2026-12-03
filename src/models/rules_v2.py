"""Rule Classifier v2:
Sentence-level causal frame extraction, negation/hedging handling,
alias table entity attribution, specificity grading, and audit logging.
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional, Union
from src.paths import ALIASES_PATH

# Causal frames (active and passive causal connectors)
CAUSAL_FRAMES = [
    re.compile(r"\bdue to\b", re.I),
    re.compile(r"\bcaused by\b", re.I),
    re.compile(r"\bcausing\b", re.I),
    re.compile(r"\bbecause of\b", re.I),
    re.compile(r"\btriggered by\b", re.I),
    re.compile(r"\btriggered\b", re.I),
    re.compile(r"\bresulting from\b", re.I),
    re.compile(r"\bresulted from\b", re.I),
    re.compile(r"\bresulted in\b", re.I),
    re.compile(r"\bas a result of\b", re.I),
    re.compile(r"\bfound the issue[.:]\s*it was\b", re.I),
    re.compile(r"\bwas an expired\b", re.I),
    re.compile(r"\bwas caused\b", re.I),
    re.compile(r"\bfollowing a\b", re.I),
    re.compile(r"\bexposed a\b", re.I),
    re.compile(r"\bstalled due to\b", re.I),
    re.compile(r"\ba bug in\b", re.I),
    re.compile(r"\brelated to an?\b", re.I),
    re.compile(r"\ba (?:configuration|config) change was made\b", re.I),
    re.compile(r"\bthe root cause was\b", re.I)
]

# Negation scope patterns
NEGATION_PATTERNS = [
    re.compile(r"\b(?:not|never|neither|no evidence of|ruled out)\b.{1,50}\b(?:caused by|due to|related to|upstream|security|attack|breach)\b", re.I),
    re.compile(r"\bnot\s+an?\s+upstream\b", re.I),
    re.compile(r"\bnot\s+related\s+to\b", re.I)
]

# Remediation keywords (implied internal, not root cause)
REMEDIATION_PATTERNS = [
    re.compile(r"\b(?:rolled back|rolling back|rollback)\b", re.I),
    re.compile(r"\b(?:restarted|rebooted|re-synchronized)\b", re.I),
    re.compile(r"\b(?:reverted|reverting)\b", re.I),
    re.compile(r"\b(?:cleared cache|flushed cache)\b", re.I),
    re.compile(r"\b(?:scaled up|added capacity)\b", re.I)
]

# Claims known, unstated
CLAIMS_KNOWN_PATTERN = re.compile(
    r"\b(?:root cause|cause)\b.{1,50}\b(?:identified|determined|found|isolated)\b", re.I
)

# Specificity level 3 cues (mechanism + trigger)
SPEC_3_MECHANISMS = [
    "lock contention", "null pointer", "catastrophic backtracking", "deadlock",
    "infinite loop", "kernel panic", "race condition", "memory leak",
    "exhaustion", "saturation", "corrupted", "expired tls", "expired ssl",
    "unhandled exception", "concurrency bug", "parameter validation", "fiber cut",
    "transformer explosion", "subsea fiber", "severed", "retry loop", "recursive"
]

INTERNAL_CUES = [
    "our", "internal", "we", "database", "redis", "schema", "cluster", "routing table",
    "configuration change", "software bug", "daemon", "service", "webrtc", "routing",
    "transaction", "auth", "lock", "regex", "dispatch", "proxy", "replica",
    "provisioning", "kernel", "deadlock", "session", "indexing", "metadata",
    "tls certificate", "ssl certificate", "ingress gateway", "edge routing"
]

class RuleClassifierV2:
    def __init__(self, alias_path: Union[str, Path] = ALIASES_PATH):
        with open(alias_path, "r", encoding="utf-8") as f:
            self.aliases = json.load(f)
        self.audit_logs: List[Dict[str, Any]] = []

    def classify_sentence(self, sentence: str, company_id: str) -> Dict[str, Any]:
        """Classify a single sentence."""
        s_lower = sentence.lower()
        company_meta = self.aliases.get(company_id.lower(), {})

        # 1. Check for negation
        is_negated = any(p.search(sentence) for p in NEGATION_PATTERNS)
        if is_negated:
            return {
                "has_cause": False,
                "is_negated": True,
                "locus": "none",
                "specificity": 0,
                "rule_id": "RULE_NEGATION_SUPPRESSION",
                "trigger": "negated_pattern"
            }

        # 2. Check for claims known unstated (Check BEFORE causal frames)
        if CLAIMS_KNOWN_PATTERN.search(sentence):
            # If it's just "the root cause has been identified" without stating what it is
            if not any(w in s_lower for w in ["the root cause was", "was caused", "due to", "because", "expired", "bug in", "failure in"]):
                return {
                    "has_cause": False,
                    "claims_known_unstated": True,
                    "locus": "none",
                    "specificity": 0,
                    "rule_id": "RULE_CLAIMS_KNOWN_UNSTATED",
                    "trigger": "claims_known"
                }

        # 3. Check for remediation evidence without causal frame
        has_remediation = any(p.search(sentence) for p in REMEDIATION_PATTERNS)
        has_causal_frame = any(p.search(sentence) for p in CAUSAL_FRAMES)

        if has_remediation and not has_causal_frame:
            return {
                "has_cause": False,
                "implied_internal": True,
                "locus": "none",
                "specificity": 0,
                "rule_id": "RULE_REMEDIATION_IMPLIED_ONLY",
                "trigger": "remediation_keyword"
            }

        if not has_causal_frame:
            return {
                "has_cause": False,
                "locus": "none",
                "specificity": 0,
                "rule_id": "RULE_NO_CAUSAL_FRAME"
            }

        # 4. If causal frame is present, analyze Attribution & Specificity
        epistemic = "hedged" if any(w in s_lower for w in ["we believe", "possibly", "suspected", "appears to be"]) else "confirmed"

        # Check Affiliate (Parent/Subsidiary)
        parent_affiliates = company_meta.get("parent_affiliates", [])
        if any(aff in s_lower for aff in parent_affiliates):
            return {
                "has_cause": True,
                "locus": "external",
                "external_subtype": "affiliate",
                "specificity": self._score_specificity(sentence),
                "epistemic": epistemic,
                "rule_id": "RULE_EXTERNAL_AFFILIATE",
                "trigger": "parent_affiliate_match"
            }

        # Check Cloud Host / Infrastructure
        underlying_hosts = company_meta.get("underlying_hosts", [])
        if (any(host in s_lower for host in underlying_hosts) and any(w in s_lower for w in ["aws", "azure", "gcp", "ec2", "s3", "compute engine"])) or any(w in s_lower for w in ["ec2 instance", "ec2 api", "google cloud compute engine", "aws s3"]):
            return {
                "has_cause": True,
                "locus": "external",
                "external_subtype": "infrastructure",
                "specificity": self._score_specificity(sentence),
                "epistemic": epistemic,
                "rule_id": "RULE_EXTERNAL_INFRASTRUCTURE",
                "trigger": "underlying_host_match"
            }

        # Check Environment
        if any(w in s_lower for w in ["fiber cut", "power loss", "power outage", "utility", "storm", "transformer", "civil construction", "fiber optic", "severed"]):
            return {
                "has_cause": True,
                "locus": "external",
                "external_subtype": "environment",
                "specificity": self._score_specificity(sentence),
                "epistemic": epistemic,
                "rule_id": "RULE_EXTERNAL_ENVIRONMENT",
                "trigger": "environment_cue"
            }

        # Check Attack
        if any(w in s_lower for w in ["ddos", "denial-of-service", "syn-flood", "malicious", "attack"]):
            return {
                "has_cause": True,
                "locus": "external",
                "external_subtype": "attack",
                "specificity": self._score_specificity(sentence),
                "epistemic": epistemic,
                "rule_id": "RULE_EXTERNAL_ATTACK",
                "trigger": "attack_cue"
            }

        # Check Customer
        if any(w in s_lower for w in ["customer script", "customer configuration", "tenant", "user retry", "customer traffic"]):
            if any(w in s_lower for w in ["bug in our", "dormant bug", "exposed a bug", "exposed a memory leak", "local deadlock", "exhaustion", "proxy daemon"]):
                return {
                    "has_cause": True,
                    "locus": "mixed",
                    "external_subtype": "customer",
                    "specificity": 3,
                    "epistemic": epistemic,
                    "rule_id": "RULE_MIXED_CUSTOMER_INTERNAL",
                    "trigger": "customer_and_internal_bug"
                }
            return {
                "has_cause": True,
                "locus": "external",
                "external_subtype": "customer",
                "specificity": self._score_specificity(sentence),
                "epistemic": epistemic,
                "rule_id": "RULE_EXTERNAL_CUSTOMER",
                "trigger": "customer_cue"
            }

        # Check Vendor / Third-party / Partner
        if any(w in s_lower for w in ["upstream provider", "transit partner", "third-party", "carrier", "banking partner", "payment partner", "apple push", "telecom"]):
            if any(w in s_lower for w in ["connection pool", "our checkout", "local", "exposed a bug", "deadlock", "failover", "deadlock in our"]):
                return {
                    "has_cause": True,
                    "locus": "mixed",
                    "external_subtype": "vendor",
                    "specificity": 3,
                    "epistemic": epistemic,
                    "rule_id": "RULE_MIXED_VENDOR_INTERNAL",
                    "trigger": "vendor_and_internal_bug"
                }
            return {
                "has_cause": True,
                "locus": "external",
                "external_subtype": "vendor",
                "specificity": self._score_specificity(sentence),
                "epistemic": epistemic,
                "rule_id": "RULE_EXTERNAL_VENDOR",
                "trigger": "vendor_cue"
            }

        # Check Open-source dependency
        if any(w in s_lower for w in ["open-source", "dependency", "library", "terraform-provider", "npm package", "public registry"]):
            return {
                "has_cause": True,
                "locus": "external",
                "external_subtype": "dependency",
                "specificity": self._score_specificity(sentence),
                "epistemic": epistemic,
                "rule_id": "RULE_EXTERNAL_DEPENDENCY",
                "trigger": "dependency_cue"
            }

        # Check Unclear cues (capacity, surge in load without attribution)
        if any(w in s_lower for w in ["surge in network traffic", "surge in network load", "capacity saturation", "high lock contention", "intermittent network degradation"]):
            return {
                "has_cause": True,
                "locus": "unclear",
                "external_subtype": "none",
                "specificity": 1,
                "epistemic": epistemic,
                "rule_id": "RULE_UNCLEAR_ATTRIBUTION",
                "trigger": "unclear_agent"
            }

        # Check Internal
        if any(w in s_lower for w in INTERNAL_CUES):
            return {
                "has_cause": True,
                "locus": "internal",
                "external_subtype": "none",
                "specificity": self._score_specificity(sentence),
                "epistemic": epistemic,
                "rule_id": "RULE_INTERNAL_ATTRIBUTION",
                "trigger": "internal_cue"
            }

        # Fallback to Unclear
        return {
            "has_cause": True,
            "locus": "unclear",
            "external_subtype": "none",
            "specificity": 1,
            "epistemic": epistemic,
            "rule_id": "RULE_UNCLEAR_ATTRIBUTION",
            "trigger": "unclear_agent"
        }

    def _score_specificity(self, sentence: str) -> int:
        s_lower = sentence.lower()
        if any(m in s_lower for m in SPEC_3_MECHANISMS):
            return 3
        if any(c in s_lower for c in ["redis", "azure", "ec2", "s3", "apns", "gateway", "tls", "ssl", "cluster", "daemon", "proxy", "telecommunications"]):
            return 2
        return 1

    def classify_incident(self, incident: Dict[str, Any]) -> Dict[str, Any]:
        """Classify full incident by aggregating sentence-level predictions."""
        cid = incident.get("company_id", "unknown")
        inc_id = incident.get("incident_id", "unknown")
        
        sentences = []
        if "all_sentences" in incident:
            sentences = incident["all_sentences"]
        elif "updates" in incident:
            for u in incident["updates"]:
                if isinstance(u, dict) and "body" in u:
                    sentences.append(u["body"])
        elif "text" in incident:
            sentences = [incident["text"]]

        cause_sentences = []
        has_claims_known = False
        has_implied_internal = False

        for idx, s in enumerate(sentences):
            res = self.classify_sentence(s, cid)
            res["sentence_index"] = idx
            res["incident_id"] = inc_id
            res["sentence_text"] = s
            self.audit_logs.append(res)

            if res.get("claims_known_unstated"):
                has_claims_known = True
            if res.get("implied_internal"):
                has_implied_internal = True
            if res.get("has_cause"):
                cause_sentences.append(res)

        if not cause_sentences:
            return {
                "incident_id": inc_id,
                "cause_stated": False,
                "claims_known_unstated": has_claims_known,
                "implied_internal": has_implied_internal,
                "locus": "none",
                "specificity": 0,
                "epistemic": "none",
                "cause_span": []
            }

        # Aggregate: locus from highest specificity sentence, specificity = max
        best_sent = max(cause_sentences, key=lambda x: x["specificity"])
        max_spec = max(x["specificity"] for x in cause_sentences)

        return {
            "incident_id": inc_id,
            "cause_stated": True,
            "claims_known_unstated": False,
            "implied_internal": False,
            "locus": best_sent["locus"],
            "external_subtype": best_sent.get("external_subtype", "none"),
            "specificity": max_spec,
            "epistemic": best_sent.get("epistemic", "confirmed"),
            "cause_span": [x["sentence_text"] for x in cause_sentences]
        }
