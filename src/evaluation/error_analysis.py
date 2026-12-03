"""Calibration, ablations and an error sheet (up to 30 errors per system, auto-tagged).

    python -m src.evaluation.error_analysis --labels silver
The tag is a machine guess at the reason; the `human_reason` column is left for a person.
"""

import argparse
import csv
import json
import re

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from src.data.build_dataset import CAUSE_RE
from src.evaluation.labels import get_labels, incidents, silver_split
from src.models.experiments import RESULTS, ece, make, mask_company, score
from src.models.rules_v3 import RuleClassifierV3
from src.models.rules_v4 import RuleClassifierV4
from src.models.sentences import rows, run

TAGS = [("planned or third-party maintenance", r"maintenance|network upgrade"), ("effect phrased as cause (issue causing …)", r"issue causing|issue resulting in|issue that is causing"),
        ("working with a partner, fault not asserted", r"working with .{0,40}(partner|provider|vendor)"), ("provider/partner fault in unusual wording", r"upstream|provider|partner|external|carrier|third[- ]party"),
        ("narrative mechanism without a connective", r"overwhelm|exhaust|saturat|throttl|bug|regression|misconfig|failed to"), ("claims cause known", r"identified the (root )?cause|identified the root")]


def tag(text, gold, pred):
    if gold and not pred:
        for n, p in TAGS:
            if re.search(p, text, re.I):
                return "missed: " + n
        return "missed: other wording"
    for n, p in TAGS:
        if re.search(p, text, re.I):
            return "false alarm: " + n
    return "false alarm: other wording"


def reliability(y, p, bins=5):
    y, p, out = np.array(y, float), np.array(p), []
    for lo in np.linspace(0, 1, bins + 1)[:-1]:
        k = (p > lo) & (p <= lo + 1 / bins)
        if k.any():
            out.append({"bin": [round(lo, 2), round(lo + 1 / bins, 2)], "n": int(k.sum()), "mean_predicted": round(float(p[k].mean()), 3), "observed": round(float(y[k].mean()), 3)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", choices=["silver", "human"], default="silver")
    a = ap.parse_args()
    inc, lab = incidents(), get_labels(a.labels)
    ids = list(lab)
    y, g, text = [bool(lab[i]["cause_stated"]) for i in ids], [inc[i]["cluster"] for i in ids], [mask_company(inc[i]) for i in ids]
    v3, v4 = RuleClassifierV3(), RuleClassifierV4()
    P, Q = np.zeros(len(ids)), np.empty(len(ids), dtype=object)
    X = np.array(text, dtype=object)
    for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(X, y, g):
        P[te] = make("tfidf").fit(X[tr], np.array(y)[tr]).predict_proba(X[te])[:, 1]
    sent, _ = run(rows(inc, lab), lab)
    preds = {"rules_v3": [v3.classify_incident(inc[i])["cause_stated"] for i in ids], "rules_v4": [v4.classify_incident(inc[i])["cause_stated"] for i in ids],
             "tfidf_incident": list(P >= .5), "sentence_pipeline": [sent[i]["cause_stated"] for i in ids],
             "ablation: causal words only, no frame": [bool(CAUSE_RE.search(inc[i]["title"] + " " + inc[i]["text"])) for i in ids]}
    half = set(silver_split()[1]) if a.labels == "silver" else set(ids)
    T = [k for k, i in enumerate(ids) if i in half]
    out = {"labels": a.labels, "n": len(T), "agreement": {n: score([y[k] for k in T], [bool(p[k]) for k in T]) for n, p in preds.items()},
           "calibration_tfidf": {"ece": ece(y, P), "reliability": reliability(y, P), "abstain_0.35_0.65": {"share_abstained": round(float(((P > .35) & (P < .65)).mean()), 3), "kappa_on_rest": score([b for b, p in zip(y, P) if not .35 < p < .65], [bool(p >= .5) for p in P if not .35 < p < .65])["kappa"]}}}
    with open(RESULTS / f"error_sheet_{a.labels}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["system", "incident_id", "company", "gold_cause_stated", "pred", "machine_tag", "excerpt", "human_reason"])
        tags = {}
        for n in ("rules_v3", "tfidf_incident", "sentence_pipeline"):
            errs = [k for k in T if bool(preds[n][k]) != y[k]][:30]
            for k in errs:
                t = tag(inc[ids[k]]["text"], y[k], bool(preds[n][k]))
                tags.setdefault(n, {}).setdefault(t, 0)
                tags[n][t] += 1
                w.writerow([n, ids[k], inc[ids[k]]["company_id"], y[k], bool(preds[n][k]), t, inc[ids[k]]["text"][:300], ""])
    out["error_tags"] = tags
    (RESULTS / f"error_analysis_{a.labels}.json").write_text(json.dumps(out, indent=1))
    print({n: (v["accuracy"], v["kappa"]) for n, v in out["agreement"].items()})
    print(out["calibration_tfidf"], out["error_tags"])


if __name__ == "__main__":
    main()
