"""Final evaluation on the locked human test set. Runs once.

    python -m src.evaluation.locked_test --i-am-done-tuning
Refuses unless both annotators finished, every disagreement is adjudicated, and no earlier
result exists. Trains on human pilot+agreement+main labels only, scores every system, and
estimates prevalence with prediction-powered inference.
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone

import numpy as np

from src.annotation.app import CORE, LABELS, read_labels
from src.evaluation.labels import human, incidents, samples
from src.evaluation.run_agreement import boot_ci
from src.evaluation.agreement import cohen_kappa
from src.models.experiments import RESULTS, make, mask_company, mcnemar, score
from src.models.rules_v2 import RuleClassifierV2
from src.models.rules_v3 import RuleClassifierV3
from src.models.rules_v4 import RuleClassifierV4

OUT = RESULTS / "locked_test.json"


def gold():
    want = [s["incident_id"] for s in samples()["locked_test"]]
    A, B, J = (read_labels("locked_test", w) for w in ("A", "B", "adjudicated"))
    if not set(want) <= set(A) or not set(want) <= set(B):
        raise SystemExit(f"Locked test not finished: A {len(A)}/{len(want)}, B {len(B)}/{len(want)}")
    open_ = [i for i in want if any(A[i][f] != B[i][f] for f in CORE) and i not in J]
    if open_:
        raise SystemExit(f"{len(open_)} disagreements still need adjudication")
    return {i: J.get(i) or A[i] for i in want}


def prevalence(inc, G, predict):
    """Disclosure rate: labels only and prediction-powered, stratified bootstrap."""
    st = {s["incident_id"]: s["stratum"] for s in samples()["locked_test"]}
    ids = [i for i in G if not G[i].get("not_an_incident")]
    reps = [i for i, x in inc.items() if x["is_representative"]]
    F = np.array([predict(inc[i]) for i in reps], float)
    N = {s: sum(inc[i]["stratum"] == s for i in reps) for s in set(st.values())}
    y, f, s = np.array([G[i]["cause_stated"] for i in ids], float), np.array([predict(inc[i]) for i in ids], float), np.array([st[i] for i in ids])
    w = np.array([N[k] / (s == k).sum() for k in s])
    hm = lambda v, ww: float((v * ww).sum() / ww.sum())
    rng, a, b = np.random.default_rng(0), [], []
    for _ in range(2000):
        ix = np.concatenate([rng.choice(np.where(s == k)[0], (s == k).sum()) for k in np.unique(s)])
        a.append(hm(y[ix], w[ix])); b.append(F.mean() + hm(y[ix] - f[ix], w[ix]))
    q = lambda v: [round(float(t), 4) for t in np.percentile(v, [2.5, 97.5])]
    return {"n": len(ids), "labels_only": {"est": round(hm(y, w), 4), "ci95": q(a)}, "prediction_powered": {"est": round(F.mean() + hm(y - f, w), 4), "ci95": q(b)}, "classifier_raw": round(float(F.mean()), 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--i-am-done-tuning", action="store_true", required=True)
    ap.parse_args()
    if OUT.exists():
        raise SystemExit(f"{OUT} exists: the locked test has been used. It is not re-run.")
    G, inc, train = gold(), incidents(), human()
    if not train:
        raise SystemExit("No human training labels.")
    ids = list(G)
    y = [bool(G[i]["cause_stated"]) for i in ids]
    sys_ = {"majority (no cause)": [False] * len(ids)}
    full = {}
    for n, c in (("rules v2", RuleClassifierV2()), ("rules v3", RuleClassifierV3()), ("rules v4", RuleClassifierV4())):
        full[n] = [c.classify_incident({**inc[i], "all_sentences": [s for u in inc[i]["updates"] for s in u["sentences"]]}) for i in ids]
        sys_[n] = [bool(p["cause_stated"]) for p in full[n]]
    tr = [i for i in train if i not in G]
    m = make("tfidf").fit([mask_company(inc[i]) for i in tr], [bool(train[i]["cause_stated"]) for i in tr])
    sys_["TF-IDF (human labels)"] = [bool(v) for v in m.predict([mask_company(inc[i]) for i in ids])]
    v3 = RuleClassifierV3()
    out = {"run_at": datetime.now(timezone.utc).isoformat(), "n": len(ids), "train_n": len(tr),
           "label_hashes": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(LABELS.glob("locked_test_*.json"))},
           "disclosure": {n: {**score(y, p), "kappa_ci95": boot_ci(cohen_kappa, y, p)} for n, p in sys_.items()},
           "mcnemar_vs_tfidf": {n: mcnemar(y, sys_["TF-IDF (human labels)"], p) for n, p in sys_.items() if n != "TF-IDF (human labels)"},
           "locus": {n: score([G[i]["locus"] for i in ids], [p["locus"] for p in P]) for n, P in full.items()},
           "specificity": {n: score([int(G[i]["specificity"]) for i in ids], [int(p["specificity"]) for p in P], True) for n, P in full.items()},
           "claims_known": {n: score([bool(G[i]["claims_known_unstated"]) for i in ids], [bool(p["claims_known_unstated"]) for p in P]) for n, P in full.items()},
           "prevalence_rules_v3": prevalence(inc, G, lambda x: v3.classify_incident(x)["cause_stated"])}
    OUT.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1)[:4000])


if __name__ == "__main__":
    main()
