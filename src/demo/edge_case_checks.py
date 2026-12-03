"""Edge-case checks on 20 handwritten sentences (not unseen: they are also the demo presets).
A regression check for rules v3, not evidence of accuracy.
"""

import json
from pathlib import Path
from src.demo.server import analyze, AnalyzeRequest
from src.paths import REPO_ROOT

TEST_CASES = [
    {"name": "Negated Cause", "text": "We have confirmed that this issue was not caused by a security incident or external cyberattack.", "company": "datadog", "exp_discl": False, "exp_locus": "none"},
    {"name": "Remediation Only", "text": "We rolled back the latest database migration and API response latency has recovered to baseline.", "company": "digitalocean", "exp_discl": False, "exp_locus": "none", "exp_flag": "implied_internal"},
    {"name": "Claims Known Unstated", "text": "The root cause has been identified by our engineering team and a mitigation is being rolled out.", "company": "anthropic", "exp_discl": False, "exp_locus": "none", "exp_flag": "claims_known_unstated"},
    {"name": "Affiliate Blame", "text": "Actions job processing is degraded due to an ongoing outage in Microsoft Azure East US.", "company": "github", "exp_discl": True, "exp_locus": "external", "exp_subtype": "affiliate"},
    {"name": "Cloud Host", "text": "Build runners cannot launch due to an EC2 API throttling error on AWS host infrastructure.", "company": "circleci", "exp_discl": True, "exp_locus": "external", "exp_subtype": "infrastructure"},
    {"name": "Mixed Attribution", "text": "A sudden latency spike from our payment partner triggered a connection pool deadlock in our checkout service.", "company": "stripe", "exp_discl": True, "exp_locus": "mixed"},
    {"name": "Hedged Internal Cause", "text": "We believe the connection errors are related to an automated database index failover under heavy traffic.", "company": "slack", "exp_discl": True, "exp_locus": "internal", "exp_epistemic": "hedged"},
    {"name": "Statuspage Boilerplate", "text": "Identified - The issue has been identified and a fix is being implemented.", "company": "cloudflare", "exp_discl": False, "exp_locus": "none"},
    {"name": "Internal Spec 3", "text": "API requests failed due to an expired TLS certificate on the main ingress gateway.", "company": "openai", "exp_discl": True, "exp_locus": "internal", "exp_spec": 2},
    {"name": "Subsea Fiber Cut", "text": "Connectivity was severed due to a commercial subsea fiber optic cable cut in the Mediterranean.", "company": "cloudflare", "exp_discl": True, "exp_locus": "external", "exp_subtype": "environment"},
    {"name": "Customer Script Loop", "text": "Degraded performance was caused by an aggressive retry loop from an automated customer script.", "company": "stripe", "exp_discl": True, "exp_locus": "external", "exp_subtype": "customer"},
    {"name": "Open-Source Dependency", "text": "Orchestration failures resulted from a bug in the open-source terraform-provider-aws v5.2 library.", "company": "hashicorp", "exp_discl": True, "exp_locus": "external", "exp_subtype": "dependency"},
    {"name": "Unclear Traffic Surge", "text": "Elevated response times were caused by an unexpected surge in network traffic load.", "company": "vercel", "exp_discl": True, "exp_locus": "unclear"},
    {"name": "Passive Voice Internal", "text": "A configuration change was made to edge routing tables without parameter validation.", "company": "atlassian", "exp_discl": True, "exp_locus": "internal"},
    {"name": "Kernel Panic Spec 3", "text": "Out-of-memory kernel panic on primary caching nodes caused by an infinite loop in the session daemon.", "company": "generic", "exp_discl": True, "exp_locus": "internal", "exp_spec": 3},
    {"name": "Denial Outside Party", "text": "We have determined this issue is not an upstream carrier or transit provider failure.", "company": "twilio", "exp_discl": False, "exp_locus": "none"},
    {"name": "Deferred Postmortem", "text": "The issue has been resolved. Detailed postmortem will be shared on our blog.", "company": "cloudflare", "exp_discl": False, "exp_locus": "none", "exp_flag": "deferred_to_postmortem"},
    {"name": "Cross-Sentence Cause", "text": "We found the issue. It was an expired SSL certificate on our container registry.", "company": "digitalocean", "exp_discl": True, "exp_locus": "internal"},
    {"name": "Carrier Hardware Failure", "text": "SMS delivery delays were caused by a hardware failure at our telecommunications gateway partner.", "company": "twilio", "exp_discl": True, "exp_locus": "external", "exp_subtype": "vendor"},
    {"name": "Transient Self-Resolved", "text": "The issue was transient and has self-resolved with no further impact observed.", "company": "generic", "exp_discl": False, "exp_locus": "none"}
]

def run_tests():
    passed = 0
    results = []

    for idx, tc in enumerate(TEST_CASES, 1):
        req = AnalyzeRequest(text=tc["text"], company_id=tc["company"])
        res = analyze(req)

        discl_match = (res["cause_stated"] == tc["exp_discl"])
        locus_match = (res["locus"] == tc["exp_locus"])
        
        is_pass = discl_match and locus_match
        if is_pass:
            passed += 1

        results.append({
            "test_num": idx,
            "name": tc["name"],
            "passed": is_pass,
            "input_text": tc["text"],
            "pred_discl": res["cause_stated"],
            "pred_locus": res["locus"],
            "pred_spec": res["specificity"],
            "pred_subtype": res["external_subtype"],
            "flags": res["flags"]
        })

    print(f"=== Edge-case checks: {passed} / {len(TEST_CASES)} Passed ===")
    
    with open(REPO_ROOT / "results" / "edge_case_checks.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    run_tests()
