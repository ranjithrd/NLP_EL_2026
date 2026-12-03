"""Sentence pipeline: cause sentence? -> locus and specificity of cause sentences -> incident.

    python -m src.models.sentences --labels silver     # or human (needs cause spans)
TF-IDF features with a +/-1 sentence window. Specificity uses an ordinal model (cumulative
logistic regressions) next to plain classification. Grouped CV by template cluster.
"""

import argparse
import json
from collections import defaultdict

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion

from src.evaluation.labels import get_labels, incidents, silver_split
from src.models.experiments import RESULTS, ece, score

MIXED_SHARE = 0.35  # both loci must hold this share of cause probability to call an incident mixed


def rows(inc, lab):
    out = []
    for i, y in lab.items():
        x, span = inc[i], set(y.get("cause_span", []))
        S = [("title", x["title"])] + [(f"{ui}.{si}", s) for ui, u in enumerate(x["updates"]) for si, s in enumerate(u["sentences"])]
        for k, (key, s) in enumerate(S):
            prev, nxt = S[k - 1][1] if k else "", S[k + 1][1] if k + 1 < len(S) else ""
            out.append({"id": i, "group": x["cluster"], "key": key, "text": s, "ctx": f"{prev} || {nxt}", "y": int(key in span), "locus": y["locus"], "spec": int(y["specificity"])})
    return out


def _text(r):
    return r["text"].lower()


def _ctx(r):
    return r["ctx"].lower()


def features(context=True):
    parts, w = [("s", TfidfVectorizer(preprocessor=_text, ngram_range=(1, 2), min_df=2, sublinear_tf=True))], {"s": 1.0}
    if context:
        parts.append(("c", TfidfVectorizer(preprocessor=_ctx, min_df=3, sublinear_tf=True)))
        w["c"] = 0.4
    return FeatureUnion(parts, transformer_weights=w)


class Ordinal:
    """P(y > k) for k = 1, 2 with one logistic regression each; prediction counts thresholds passed."""
    def fit(self, X, y):
        y = np.array(y)
        self.m = [(LogisticRegression(class_weight="balanced", max_iter=2000, C=4).fit(X, y > k) if len(set(y > k)) == 2 else bool((y > k).all())) for k in (1, 2)]
        return self

    def predict(self, X):
        p = np.stack([m.predict_proba(X)[:, 1] if not isinstance(m, bool) else np.full(X.shape[0], float(m)) for m in self.m])
        p[1] = np.minimum(p[0], p[1])
        return 1 + (p > 0.5).sum(0)


def run(R, lab, context=True, seed=0):
    ids = list(lab)
    disc = [int(lab[i]["cause_stated"]) for i in ids]
    groups = {r["id"]: r["group"] for r in R}
    by = defaultdict(list)
    for k, r in enumerate(R):
        by[r["id"]].append(k)
    prob, loc_p, spec = np.zeros(len(R)), [None] * len(R), np.zeros(len(R), int)
    for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=seed).split(ids, disc, [groups[i] for i in ids]):
        a = [k for j in tr for k in by[ids[j]]]
        b = [k for j in te for k in by[ids[j]]]
        F = features(context)
        Xa, Xb = F.fit_transform([R[k] for k in a]), F.transform([R[k] for k in b])
        clf = LogisticRegression(class_weight="balanced", max_iter=2000, C=4).fit(Xa, [R[k]["y"] for k in a])
        prob[b] = clf.predict_proba(Xb)[:, 1]
        ca = [n for n, k in enumerate(a) if R[k]["y"]]
        L = LogisticRegression(class_weight="balanced", max_iter=2000, C=4).fit(Xa[ca], [R[a[n]]["locus"] for n in ca])
        O = Ordinal().fit(Xa[ca], [R[a[n]]["spec"] for n in ca])
        for k, pl, sp in zip(b, L.predict_proba(Xb), O.predict(Xb)):
            loc_p[k], spec[k] = dict(zip(L.classes_, pl)), sp
    th = 0.5
    pred = {}
    for i in ids:
        hit = [k for k in by[i] if prob[k] >= th]
        if not hit:
            pred[i] = {"cause_stated": False, "locus": "none", "specificity": 0, "p": float(max(prob[k] for k in by[i]))}
            continue
        w = defaultdict(float)
        for k in hit:
            for l, v in loc_p[k].items():
                w[l] += prob[k] * v
        t = sum(w.values())
        locus = "mixed" if w["internal"] / t > MIXED_SHARE and w["external"] / t > MIXED_SHARE and w.get("mixed", 0) > 0 else max(w, key=w.get)
        pred[i] = {"cause_stated": True, "locus": locus, "specificity": int(max(spec[k] for k in hit)), "p": float(max(prob[k] for k in by[i]))}
    return pred, prob


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", choices=["silver", "human"], default="silver")
    a = ap.parse_args()
    inc, lab = incidents(), get_labels(a.labels)
    R = rows(inc, lab)
    test = [i for i in silver_split()[1] if i in lab] if a.labels == "silver" else list(lab)
    out = {"labels": a.labels, "incidents": len(lab), "sentences": len(R), "cause_sentences": sum(r["y"] for r in R)}
    for name, ctx in (("with_context_window", True), ("without_context", False)):
        pred, prob = run(R, lab, ctx)
        y = [r["y"] for r in R]
        C = [i for i in test if lab[i]["cause_stated"] and pred[i]["cause_stated"]]
        out[name] = {"sentence_average_precision": round(float(average_precision_score(y, prob)), 4), "sentence": score(y, [int(p >= .5) for p in prob]), "sentence_ece": ece(y, prob),
                     "incident_disclosure": score([bool(lab[i]["cause_stated"]) for i in test], [pred[i]["cause_stated"] for i in test]),
                     "incident_locus": score([lab[i]["locus"] for i in test], [pred[i]["locus"] for i in test]),
                     "specificity_both_state_cause": score([int(lab[i]["specificity"]) for i in C], [pred[i]["specificity"] for i in C], True) if C else None}
    (RESULTS / f"sentences_{a.labels}.json").write_text(json.dumps(out, indent=1))
    print({k: (v if not isinstance(v, dict) else {q: (w["kappa"] if isinstance(w, dict) else w) for q, w in v.items()}) for k, v in out.items()})


if __name__ == "__main__":
    main()
