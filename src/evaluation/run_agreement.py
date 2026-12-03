"""Inter-annotator agreement from real label files.

    python -m src.evaluation.run_agreement --set pilot
Refuses to run unless both annotators finished independently.
"""

import argparse
import json
from collections import Counter

import numpy as np

from src.annotation.app import read_labels
from src.evaluation.agreement import cohen_kappa, gwet_ac1, observed_agreement, quadratic_weighted_kappa
from src.paths import DATA_DIR


def krippendorff_alpha(y1, y2, level="nominal"):
    cats = sorted(set(y1) | set(y2))
    ix = {c: i for i, c in enumerate(cats)}
    o = np.zeros((len(cats), len(cats)))
    for a, b in zip(y1, y2):  # two coders, no missing data: each unit contributes both orders
        o[ix[a], ix[b]] += 1
        o[ix[b], ix[a]] += 1
    n_c, n = o.sum(1), o.sum()
    d = np.zeros_like(o)
    for i in range(len(cats)):
        for j in range(len(cats)):
            if level == "nominal":
                d[i, j] = i != j
            else:  # ordinal
                lo, hi = min(i, j), max(i, j)
                d[i, j] = (n_c[lo:hi + 1].sum() - (n_c[lo] + n_c[hi]) / 2) ** 2
    de = (np.outer(n_c, n_c) * d).sum() / (n - 1)
    return 1.0 if de == 0 else 1 - (o * d).sum() / de


def boot_ci(fn, a, b, n=1000, seed=0):
    rng, a, b = np.random.default_rng(seed), np.array(a, dtype=object), np.array(b, dtype=object)
    v = []
    for _ in range(n):
        k = rng.integers(0, len(a), len(a))
        v.append(fn(list(a[k]), list(b[k])))
    return [round(float(q), 3) for q in np.percentile(v, [2.5, 97.5])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    s = ap.parse_args().set
    want = {x["incident_id"] for x in json.loads((DATA_DIR / "processed/samples.json").read_text())[s]}
    A, B = read_labels(s, "A"), read_labels(s, "B")
    if set(A) != want or set(B) != want:
        raise SystemExit(f"Not finished: A {len(A)}/{len(want)}, B {len(B)}/{len(want)}")
    ids = sorted(want)
    rep = {"set": s, "n": len(ids)}
    for f in ("cause_stated", "claims_known_unstated", "locus", "epistemic", "external_subtype", "specificity"):
        a, b = [A[i][f] for i in ids], [B[i][f] for i in ids]
        r = {"observed": observed_agreement(a, b), "cohen_kappa": cohen_kappa(a, b), "kappa_ci95": boot_ci(cohen_kappa, a, b),
             "gwet_ac1": gwet_ac1(a, b), "krippendorff_alpha": krippendorff_alpha(a, b, "ordinal" if f == "specificity" else "nominal"),
             "per_class_agreement": {str(c): 2 * sum(x == y == c for x, y in zip(a, b)) / (a.count(c) + b.count(c)) for c in sorted(set(a) | set(b), key=str)},
             "counts_A": {str(k): v for k, v in Counter(a).items()}, "counts_B": {str(k): v for k, v in Counter(b).items()}}
        if f == "specificity":
            r["quadratic_weighted_kappa"] = quadratic_weighted_kappa(a, b, 0, 3)
        rep[f] = r
    out = DATA_DIR.parent / "results" / f"agreement_{s}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
