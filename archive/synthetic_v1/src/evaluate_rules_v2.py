"""Evaluates Rule Classifier v2 on the agreement dataset and saves audit logs.
"""

import json
from pathlib import Path
from src.models.rules_v2 import RuleClassifierV2
from src.evaluation.agreement import observed_agreement, cohen_kappa, quadratic_weighted_kappa
from src.paths import DATA_DIR

def evaluate_rules_v2():
    with open(DATA_DIR / "agreement_160_raw.json", "r", encoding="utf-8") as f:
        incidents = json.load(f)
    with open(DATA_DIR / "agreement_160_adjudicated.json", "r", encoding="utf-8") as f:
        gold = json.load(f)

    clf = RuleClassifierV2()
    preds = [clf.classify_incident(inc) for inc in incidents]

    # Save predictions & audit logs
    with open(DATA_DIR / "rules_v2_predictions.json", "w", encoding="utf-8") as f:
        json.dump(preds, f, indent=2)
    with open(DATA_DIR / "rules_v2_audit_log.json", "w", encoding="utf-8") as f:
        json.dump(clf.audit_logs, f, indent=2)

    y_gold_discl = [g["cause_stated"] for g in gold]
    y_pred_discl = [p["cause_stated"] for p in preds]

    y_gold_locus = [g["locus"] for g in gold]
    y_pred_locus = [p["locus"] for p in preds]

    y_gold_spec = [g["specificity"] for g in gold]
    y_pred_spec = [p["specificity"] for p in preds]

    eval_results = {
        "disclosure": {
            "accuracy": observed_agreement(y_gold_discl, y_pred_discl),
            "cohen_kappa": cohen_kappa(y_gold_discl, y_pred_discl)
        },
        "locus": {
            "accuracy": observed_agreement(y_gold_locus, y_pred_locus),
            "cohen_kappa": cohen_kappa(y_gold_locus, y_pred_locus)
        },
        "specificity": {
            "accuracy": observed_agreement(y_gold_spec, y_pred_spec),
            "quadratic_weighted_kappa": quadratic_weighted_kappa(y_gold_spec, y_pred_spec, 0, 3)
        }
    }

    print("Rule Classifier v2 Evaluation Results on Dev Set:")
    print(json.dumps(eval_results, indent=2))

    with open(DATA_DIR / "rules_v2_eval_metrics.json", "w", encoding="utf-8") as f:
        json.dump(eval_results, f, indent=2)

if __name__ == "__main__":
    evaluate_rules_v2()
