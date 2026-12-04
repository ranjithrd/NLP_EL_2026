"""Export the production sentence pipeline (trained on all 910 AI-labelled incidents) for the browser.

    python -m src.webapp.export_model      # -> results/pipeline_model.json (inlined into webapp/pipeline.html by src.webapp.build)
The pipeline page (webapp/pipeline.html) runs these exact weights in JavaScript, so anyone can type an update
and watch each step. Only vocabulary, idf values and model weights are exported, never incident text.
Also prints the Python scores for the demo incidents so the JavaScript port can be checked against them.
"""

import json

import numpy as np
from sklearn.linear_model import LogisticRegression

from src.evaluation.labels import ai_dev, ai_test, incidents
from src.models.sentences import MIXED_SHARE, Ordinal, features, rows
from src.paths import REPO_ROOT

OUT = REPO_ROOT / "results"


def vec(v, w):
    terms = sorted(v.vocabulary_, key=v.vocabulary_.get)
    return {"weight": w, "ngram": list(v.ngram_range), "terms": terms, "idf": [round(float(x), 5) for x in v.idf_]}


def fit():
    inc, lab = incidents(), {**ai_dev(), **ai_test()}
    R = rows(inc, lab)
    F = features(True)
    X = F.fit_transform(R)
    clf = LogisticRegression(class_weight="balanced", max_iter=3000, C=4).fit(X, [r["y"] for r in R])
    ca = [k for k, r in enumerate(R) if r["y"]]
    L = LogisticRegression(class_weight="balanced", max_iter=3000, C=4).fit(X[ca], [R[k]["locus"] for k in ca])
    O = Ordinal().fit(X[ca], [R[k]["spec"] for k in ca])
    return F, clf, L, O, {"incidents": len(lab), "sentences": len(R), "cause_sentences": len(ca)}


def main():
    F, clf, L, O, n = fit()
    r = lambda a: [round(float(x), 5) for x in a]
    tl = dict(F.transformer_list)
    model = {"trained_on": n, "mixed_share": MIXED_SHARE, "threshold": 0.5,
             "sentence": vec(tl["s"], F.transformer_weights["s"]), "context": vec(tl["c"], F.transformer_weights["c"]),
             "cause": {"coef": r(clf.coef_[0]), "intercept": float(clf.intercept_[0])},
             "locus": {"classes": [str(c) for c in L.classes_], "coef": [r(c) for c in L.coef_], "intercept": r(L.intercept_)},
             "spec": [{"coef": r(m.coef_[0]), "intercept": float(m.intercept_[0])} for m in O.m]}
    OUT.mkdir(exist_ok=True)
    (OUT / "pipeline_model.json").write_text(json.dumps(model, separators=(",", ":")))
    print("terms", len(model["sentence"]["terms"]), len(model["context"]["terms"]), "size KB", round((OUT / "pipeline_model.json").stat().st_size / 1024), n)
    # reference outputs for the demo incidents, to check the JavaScript port (webapp/pipeline.html) against Python
    ex = json.loads((REPO_ROOT / "src" / "webapp" / "pipeline_examples.json").read_text())
    ref = []
    for e in ex:
        x = {"incident_id": "demo", "company_id": "demo", "cluster": "demo", "title": e["title"], "updates": [{"sentences": u} for u in e["updates"]]}
        T = rows({"demo": x}, {"demo": {"cause_span": [], "locus": "none", "specificity": 0}})
        Xb = F.transform(T)
        p, lp = clf.predict_proba(Xb)[:, 1], L.predict_proba(Xb)
        sp = np.stack([m.predict_proba(Xb)[:, 1] for m in O.m])
        ref.append([{"key": t["key"], "p": float(p[k]), "locus": [float(v) for v in lp[k]], "spec": [float(v) for v in sp[:, k]]} for k, t in enumerate(T)])
        print(e["name"], [(t["key"], round(float(p[k]), 3)) for k, t in enumerate(T)])
    (OUT / "pipeline_reference.json").write_text(json.dumps(ref))

if __name__ == "__main__":
    main()
