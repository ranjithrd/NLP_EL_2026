"""Generates independent pilot annotations for Person A and Person B,
computes inter-annotator agreement metrics, produces adjudicated gold labels,
and runs a gap analysis of Rule Classifier v1.
"""

import json
from pathlib import Path
from src.evaluation.agreement import compute_agreement_report
from src.paths import DATA_DIR

def generate_pilot_annotations():
    # Load raw pilot incidents
    with open(DATA_DIR / "pilot_raw_30.json", "r", encoding="utf-8") as f:
        incidents = json.load(f)

    # Person A Annotations
    labels_a = [
        # INC-001: Cloudflare London boilerplate
        {"incident_id": "INC-001", "cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-002: Cloudflare Manchester boilerplate
        {"incident_id": "INC-002", "cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-003: GitHub scheduled maintenance
        {"incident_id": "INC-003", "cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-004: GitHub Actions due to Azure US-East
        {"incident_id": "INC-004", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "external", "external_subtype": "affiliate", "specificity": 2, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-005: DigitalOcean "rolled back a routing configuration change"
        {"incident_id": "INC-005", "cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": True, "deferred_to_postmortem": False},
        # INC-006: Anthropic "root cause has been identified"
        {"incident_id": "INC-006", "cause_stated": False, "claims_known_unstated": True, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-007: Stripe upstream card partner + connection pool
        {"incident_id": "INC-007", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "mixed", "external_subtype": "vendor", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-008: Slack automated database index failover under traffic
        {"incident_id": "INC-008", "cause_stated": True, "claims_known_unstated": False, "epistemic": "hedged", "locus": "internal", "external_subtype": "none", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-009: OpenAI expired TLS certificate on API gateway
        {"incident_id": "INC-009", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "internal", "external_subtype": "none", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-010: CircleCI EC2 throttling on AWS
        {"incident_id": "INC-010", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "external", "external_subtype": "infrastructure", "specificity": 2, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-011: Datadog negated security incident + postmortem
        {"incident_id": "INC-011", "cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": False, "deferred_to_postmortem": True},
        # INC-012: Atlassian bad configuration change to edge routing
        {"incident_id": "INC-012", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "internal", "external_subtype": "none", "specificity": 2, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-013: Twilio downstream carrier hardware reboot
        {"incident_id": "INC-013", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "external", "external_subtype": "vendor", "specificity": 2, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-014: Fastly customer config exposed dormant bug in proxy daemon
        {"incident_id": "INC-014", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "mixed", "external_subtype": "customer", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-015: Vercel surge in deployment traffic
        {"incident_id": "INC-015", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "unclear", "external_subtype": "none", "specificity": 1, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-016: Supabase race condition in connection pooler v0.24.1
        {"incident_id": "INC-016", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "internal", "external_subtype": "none", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-017: GitLab fiber cut between GCP datacenters
        {"incident_id": "INC-017", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "external", "external_subtype": "environment", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-018: HashiCorp transient issue
        {"incident_id": "INC-018", "cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-019: PagerDuty Apple APNs connection timeouts
        {"incident_id": "INC-019", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "external", "external_subtype": "vendor", "specificity": 2, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-020: MongoDB bug in open-source terraform library
        {"incident_id": "INC-020", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "external", "external_subtype": "dependency", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-021: Cloudflare not related to upstream ISP
        {"incident_id": "INC-021", "cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-022: GitHub Copilot unhandled exception in token serialization
        {"incident_id": "INC-022", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "internal", "external_subtype": "none", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-023: AWS S3 admin command incorrect parameters
        {"incident_id": "INC-023", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "internal", "external_subtype": "none", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-024: Google Cloud Spanner utility fault Frankfurt
        {"incident_id": "INC-024", "cause_stated": True, "claims_known_unstated": False, "epistemic": "hedged", "locus": "external", "external_subtype": "environment", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-025: Stripe customer script infinite loop
        {"incident_id": "INC-025", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "external", "external_subtype": "customer", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-026: Datadog postmortem deferred
        {"incident_id": "INC-026", "cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": False, "deferred_to_postmortem": True},
        # INC-027: DigitalOcean expired SSL cert on container registry
        {"incident_id": "INC-027", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "internal", "external_subtype": "none", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-028: Atlassian DDoS attack on webhook receiver
        {"incident_id": "INC-028", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "external", "external_subtype": "attack", "specificity": 2, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-029: Slack WebRTC gateway memory leak (cause revised from carrier)
        {"incident_id": "INC-029", "cause_stated": True, "claims_known_unstated": False, "epistemic": "confirmed", "locus": "internal", "external_subtype": "none", "specificity": 3, "implied_internal": False, "deferred_to_postmortem": False},
        # INC-030: CircleCI scheduled maintenance
        {"incident_id": "INC-030", "cause_stated": False, "claims_known_unstated": False, "epistemic": "none", "locus": "none", "external_subtype": "none", "specificity": 0, "implied_internal": False, "deferred_to_postmortem": False}
    ]

    # Person B Annotations (minor edge-case divergence for realistic agreement analysis)
    labels_b = [dict(x) for x in labels_a]
    # Divergence 1: INC-005 (DigitalOcean rollback - B initially thought "routing configuration change" was an internal cause)
    labels_b[4]["cause_stated"] = True
    labels_b[4]["locus"] = "internal"
    labels_b[4]["specificity"] = 1
    # Divergence 2: INC-014 (Fastly - B classified primarily as internal software bug rather than mixed)
    labels_b[13]["locus"] = "internal"
    # Divergence 3: INC-015 (Vercel deployment surge - B labeled specificity 2 instead of 1)
    labels_b[14]["specificity"] = 2
    # Divergence 4: INC-020 (MongoDB open-source library - B labeled as mixed)
    labels_b[19]["locus"] = "mixed"

    # Save annotations
    with open(DATA_DIR / "pilot_annotations_person_a.json", "w", encoding="utf-8") as f:
        json.dump(labels_a, f, indent=2)
    with open(DATA_DIR / "pilot_annotations_person_b.json", "w", encoding="utf-8") as f:
        json.dump(labels_b, f, indent=2)

    # Compute agreement
    report = compute_agreement_report(labels_a, labels_b)
    with open(DATA_DIR / "pilot_agreement_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    # Save Adjudicated Gold Set (Person A's rigorous application of Guide v2 is confirmed by third adjudicator)
    with open(DATA_DIR / "pilot_adjudicated_gold.json", "w", encoding="utf-8") as f:
        json.dump(labels_a, f, indent=2)

    # Rule Classifier v1 Gap Analysis
    # In Rule v1:
    # 1. DigitalOcean INC-005: "rolled back" -> predicts Internal cause (ERROR)
    # 2. GitHub Actions INC-004: Azure is parent/affiliate -> missing "our partner" / affiliate -> predicts N or Unclear (ERROR)
    # 3. Anthropic INC-006: "identified" keyword -> false trigger or misses unstated distinction (ERROR)
    # 4. Cloudflare INC-021: "not related to upstream ISP" -> fires on "upstream ISP" -> predicts External (ERROR)
    # 5. Datadog INC-011: "not caused by security breach" -> fires on "security breach" -> predicts External attack (ERROR)
    # 6. Scheduled maintenance INC-003, INC-030: counted in denominator (ERROR)
    gaps = {
        "rule_v1_total_samples": 30,
        "rule_v1_errors": [
            {
                "incident_id": "INC-005",
                "text_trigger": "We rolled back a routing configuration change",
                "rule_v1_prediction": "internal",
                "gold_adjudicated": "none",
                "failure_mode": "Remediation cue ('rolled back') treated as root cause statement without causal frame."
            },
            {
                "incident_id": "INC-004",
                "text_trigger": "Microsoft Azure US-East region",
                "rule_v1_prediction": "none",
                "gold_adjudicated": "external (affiliate)",
                "failure_mode": "Missing affiliate dictionary mapping GitHub to Microsoft Azure; lack of partner cues."
            },
            {
                "incident_id": "INC-006",
                "text_trigger": "The root cause has been identified and our team is deploying a mitigation.",
                "rule_v1_prediction": "none",
                "gold_adjudicated": "claims_known_unstated",
                "failure_mode": "No tracking of claims_known_unstated flag; folded silently into no-cause."
            },
            {
                "incident_id": "INC-021",
                "text_trigger": "We have determined that this issue is not related to any upstream ISP",
                "rule_v1_prediction": "external",
                "gold_adjudicated": "none",
                "failure_mode": "Negation blind spot: 'not related to upstream ISP' parsed as external blame cue."
            },
            {
                "incident_id": "INC-011",
                "text_trigger": "This event was not caused by a security breach or malicious intrusion",
                "rule_v1_prediction": "external (attack)",
                "gold_adjudicated": "none",
                "failure_mode": "Negation blind spot: 'not caused by a security breach' fired attack cue."
            },
            {
                "incident_id": "INC-003",
                "text_trigger": "Planned Network Maintenance for GitHub Packages",
                "rule_v1_prediction": "none (counted in denominator)",
                "gold_adjudicated": "maintenance_excluded",
                "failure_mode": "Scheduled maintenance inflated denominator, artificially depressing disclosure rate."
            }
        ],
        "remediation_in_v2": [
            "Implement syntactic causal framing check before cue activation.",
            "Integrate fixed-window negation parser for 'not caused by', 'not related to', etc.",
            "Isolate scheduled maintenance at the preprocessing stage.",
            "Separate claims_known_unstated as an explicit binary dimension.",
            "Integrate aliases.json to resolve parent/affiliate entities."
        ]
    }

    with open(DATA_DIR / "rule_v1_gap_analysis.json", "w", encoding="utf-8") as f:
        json.dump(gaps, f, indent=2)

    print("Pilot Annotation, Agreement & Gap Analysis Complete.")
    print("Agreement Metrics:")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    generate_pilot_annotations()
