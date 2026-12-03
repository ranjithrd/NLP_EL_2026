"""Compare systems against a label set, with leakage-safe splits.

    python -m src.models.experiments               # silver (LLM labels) -> results/experiments_silver.json
Scores on silver are AGREEMENT WITH AN LLM ANNOTATOR, not accuracy. Re-run on human
labels once the agreement and main sets are done; never tune on locked_test.
"""

import json
import re
import warnings
from collections import Counter

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.data.build_dataset import CAUSE_RE
from src.evaluation.agreement import cohen_kappa, quadratic_weighted_kappa
from src.evaluation.labels import incidents, silver, silver_split
from src.models.rules_v2 import RuleClassifierV2
from src.models.rules_v3 import RuleClassifierV3
from src.paths import REPO_ROOT

warnings.filterwarnings("ignore")
RESULTS = REPO_ROOT / "results"
SEEDS = [0, 1, 2, 3, 4]


def mask_company(x):
    t = x["title"] + " . " + x["text"]
    return re.sub(rf"\b{re.escape(x['company_id'])}\w*", "COMPANY", t, flags=re.I)


def score(y, p, ordinal=False):
    y, p = list(y), list(p)
    r = {"n": len(y), "accuracy": accuracy_score(y, p), "macro_f1": f1_score(y, p, average="macro", zero_division=0), "kappa": cohen_kappa(y, p)}
    if ordinal:
        r["qwk"] = quadratic_weighted_kappa(y, p, 0, 3)
    labs = sorted(set(y) | set(p), key=str)
    pr, rc, f1, sup = precision_recall_fscore_support(y, p, labels=labs, zero_division=0)
    r["per_class"] = {str(l): {"precision": round(a, 3), "recall": round(b, 3), "f1": round(c, 3), "support": int(s)} for l, a, b, c, s in zip(labs, pr, rc, f1, sup)}
    r["confusion"] = {"labels": [str(l) for l in labs], "matrix": confusion_matrix(y, p, labels=labs).tolist()}
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()}


def embed(texts):
    import torch
    from transformers import AutoModel, AutoTokenizer
    name = "sentence-transformers/all-MiniLM-L6-v2"
    tok, m, out = AutoTokenizer.from_pretrained(name), AutoModel.from_pretrained(name).eval(), []
    for i in range(0, len(texts), 16):
        b = tok(texts[i:i + 16], padding=True, truncation=True, max_length=256, return_tensors="pt")
        with torch.no_grad():
            h = m(**b).last_hidden_state
        k = b["attention_mask"].unsqueeze(-1)
        v = (h * k).sum(1) / k.sum(1)
        out.append(torch.nn.functional.normalize(v, dim=1).numpy())
    return np.vstack(out)


def make(kind):
    if kind == "tfidf":
        return make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True), LogisticRegression(class_weight="balanced", max_iter=2000, C=4))
    return make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=3000, C=0.05))


def oof(X, y, groups, kind, splitter):
    X, y, p = np.array(X, dtype=object) if kind == "tfidf" else X, np.array(y), np.empty(len(y), dtype=object)
    for tr, te in splitter.split(X, y, groups):
        p[te] = Counter(y[tr]).most_common(1)[0][0] if len(set(y[tr])) < 2 else make(kind).fit(X[tr], y[tr]).predict(X[te])
    return p


def repeated(X, y, groups, kind, ordinal=False):
    runs = [score(y, oof(X, y, groups, kind, StratifiedGroupKFold(5, shuffle=True, random_state=s)), ordinal) for s in SEEDS]
    keys = ["accuracy", "macro_f1", "kappa"] + (["qwk"] if ordinal else [])
    return {"n": len(y), **{k: {"mean": round(float(np.mean([r[k] for r in runs])), 4), "sd": round(float(np.std([r[k] for r in runs], ddof=1)), 4)} for k in keys}}


def ece(y, prob, bins=10):
    y, prob, e = np.array(y, float), np.array(prob), 0.0
    for lo in np.arange(0, 1, 1 / bins):
        k = (prob > lo) & (prob <= lo + 1 / bins)
        if k.any():
            e += k.mean() * abs(y[k].mean() - prob[k].mean())
    return round(float(e), 4)


def mcnemar(y, p, q):
    from scipy.stats import binomtest
    b = sum(a == c and a != d for a, c, d in zip(y, p, q))
    c_ = sum(a != c and a == d for a, c, d in zip(y, p, q))
    return {"only_first_right": b, "only_second_right": c_, "p_exact": round(binomtest(b, b + c_).pvalue, 4) if b + c_ else 1.0}


def main():
    inc, lab = incidents(), silver()
    ids = [i for i in lab if not lab[i].get("not_an_incident")]
    xs, ys = [inc[i] for i in ids], [lab[i] for i in ids]
    dev, test = (set(s) for s in silver_split())
    groups = [x["cluster"] for x in xs]
    comp = [x["company_id"] for x in xs]
    text, masked, title = [x["title"] + " . " + x["text"] for x in xs], [mask_company(x) for x in xs], [x["title"] for x in xs]
    E, Em = embed(text), embed(masked)
    v2, v3 = RuleClassifierV2(), RuleClassifierV3()
    P2 = [v2.classify_incident({**x, "all_sentences": [s for u in x["updates"] for s in u["sentences"]]}) for x in xs]
    P3 = [v3.classify_incident(x) for x in xs]
    disc = [bool(y["cause_stated"]) for y in ys]
    out = {"labels": "silver (LLM annotator)", "n": len(ids), "label_counts": {"cause_stated": sum(disc), "locus": dict(Counter(y["locus"] for y in ys)),
           "specificity": dict(Counter(str(y["specificity"]) for y in ys)), "claims_known_unstated": sum(y["claims_known_unstated"] for y in ys)}}

    T = [k for k, i in enumerate(ids) if i in test]
    sub = lambda a: [a[k] for k in T]
    ddisc = {"majority (no cause)": [False] * len(ids), "any cue word present": [bool(CAUSE_RE.search(t)) for t in text],
             "rules v2 (inherited)": [p["cause_stated"] for p in P2], "rules v3": [p["cause_stated"] for p in P3],
             "TF-IDF + LR": list(oof(text, disc, groups, "tfidf", StratifiedGroupKFold(5, shuffle=True, random_state=0))),
             "TF-IDF + LR (company masked)": list(oof(masked, disc, groups, "tfidf", StratifiedGroupKFold(5, shuffle=True, random_state=0))),
             "TF-IDF + LR (title only)": list(oof(title, disc, groups, "tfidf", StratifiedGroupKFold(5, shuffle=True, random_state=0))),
             "MiniLM + LR": list(oof(E, disc, groups, "emb", StratifiedGroupKFold(5, shuffle=True, random_state=0)))}
    out["disclosure_test_half"] = {k: score(sub(disc), sub([bool(v) for v in p])) for k, p in ddisc.items()}
    out["disclosure_cv_all"] = {"TF-IDF + LR": repeated(text, disc, groups, "tfidf"), "TF-IDF + LR (company masked)": repeated(masked, disc, groups, "tfidf"),
                                "MiniLM + LR": repeated(E, disc, groups, "emb"), "MiniLM + LR (company masked)": repeated(Em, disc, groups, "emb")}
    n_c = len(set(comp))
    out["disclosure_leave_one_company_out"] = {"TF-IDF + LR": score(disc, oof(text, disc, comp, "tfidf", GroupKFold(n_c))), "MiniLM + LR": score(disc, oof(E, disc, comp, "emb", GroupKFold(n_c)))}
    order = sorted(range(len(xs)), key=lambda k: xs[k]["created_at"])
    cut = int(.7 * len(order))
    tr, te = order[:cut], order[cut:]
    m = make("tfidf").fit([text[k] for k in tr], [disc[k] for k in tr])
    out["disclosure_time_split"] = {"cutoff": xs[te[0]]["created_at"][:10], "TF-IDF + LR": score([disc[k] for k in te], m.predict([text[k] for k in te])),
                                    "rules v3": score([disc[k] for k in te], [P3[k]["cause_stated"] for k in te]),
                                    "TF-IDF ece": ece([disc[k] for k in te], m.predict_proba([text[k] for k in te])[:, 1])}
    out["mcnemar_rules_v3_vs"] = {k: mcnemar(sub(disc), sub(ddisc["rules v3"]), sub([bool(v) for v in ddisc[k]])) for k in ("rules v2 (inherited)", "TF-IDF + LR", "MiniLM + LR")}

    C = [k for k in range(len(ids)) if disc[k]]
    loc, spec = [ys[k]["locus"] for k in C], [int(ys[k]["specificity"]) for k in C]
    g = [groups[k] for k in C]
    out["locus_given_cause_cv"] = {"majority": score(loc, [Counter(loc).most_common(1)[0][0]] * len(loc)), "TF-IDF + LR": repeated([text[k] for k in C], loc, g, "tfidf"),
                                   "TF-IDF + LR (company masked)": repeated([masked[k] for k in C], loc, g, "tfidf"), "MiniLM + LR": repeated(E[C], loc, g, "emb")}
    out["specificity_given_cause_cv"] = {"majority": score(spec, [Counter(spec).most_common(1)[0][0]] * len(spec), True), "TF-IDF + LR": repeated([text[k] for k in C], spec, g, "tfidf", True), "MiniLM + LR": repeated(E[C], spec, g, "emb", True)}
    CT = [k for k in C if ids[k] in test]
    both = [k for k in CT if P3[k]["cause_stated"]]
    out["rules_v3_test_half_end_to_end"] = {
        "locus_all_incidents": score([ys[k]["locus"] for k in T], [P3[k]["locus"] for k in T]),
        "locus_when_both_state_cause": score([ys[k]["locus"] for k in both], [P3[k]["locus"] for k in both]),
        "specificity_all_incidents": score([int(ys[k]["specificity"]) for k in T], [P3[k]["specificity"] for k in T], True),
        "claims_known_unstated": score([bool(ys[k]["claims_known_unstated"]) for k in T], [bool(P3[k]["claims_known_unstated"]) for k in T])}
    out["rules_v2_test_half_end_to_end"] = {"locus_all_incidents": score([ys[k]["locus"] for k in T], [P2[k]["locus"] for k in T])}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "experiments_silver.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for sec in ("disclosure_test_half", "disclosure_cv_all", "locus_given_cause_cv", "specificity_given_cause_cv"):
        print("##", sec)
        for k, v in out[sec].items():
            print("  ", k, {q: v[q] for q in ("accuracy", "macro_f1", "kappa", "qwk") if q in v})


if __name__ == "__main__":
    main()
