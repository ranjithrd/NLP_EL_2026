"""Inter-annotator agreement metrics:
- Observed percentage agreement
- Cohen's Kappa
- Gwet's AC1 (robust to skewed prevalence)
- Weighted Kappa (ordinal)
"""

from typing import List, Dict, Any, Tuple
import math


def observed_agreement(y1: List[Any], y2: List[Any]) -> float:
    assert len(y1) == len(y2)
    n = len(y1)
    if n == 0:
        return 0.0
    matches = sum(1 for a, b in zip(y1, y2) if a == b)
    return matches / n


def cohen_kappa(y1: List[Any], y2: List[Any]) -> float:
    assert len(y1) == len(y2)
    n = len(y1)
    if n == 0:
        return 0.0

    categories = sorted(list(set(y1).union(set(y2))))
    c1 = {c: sum(1 for x in y1 if x == c) for c in categories}
    c2 = {c: sum(1 for x in y2 if x == c) for c in categories}

    po = observed_agreement(y1, y2)
    pe = sum((c1[c] / n) * (c2[c] / n) for c in categories)

    if pe == 1.0:
        return 1.0
    return (po - pe) / (1.0 - pe)


def gwet_ac1(y1: List[Any], y2: List[Any]) -> float:
    """Computes Gwet's AC1 coefficient, which remains stable under high prevalence imbalance."""
    assert len(y1) == len(y2)
    n = len(y1)
    if n == 0:
        return 0.0

    categories = sorted(list(set(y1).union(set(y2))))
    k = len(categories)
    if k <= 1:
        return 1.0

    po = observed_agreement(y1, y2)
    # Average class probabilities across both annotators
    p_bar = {c: (sum(1 for x in y1 if x == c) + sum(1 for x in y2 if x == c)) / (2 * n) for c in categories}
    
    # Gwet chance agreement formula
    pe_gamma = sum(p_bar[c] * (1.0 - p_bar[c]) for c in categories) / (k - 1)

    if pe_gamma == 1.0:
        return 1.0
    return (po - pe_gamma) / (1.0 - pe_gamma)


def quadratic_weighted_kappa(y1: List[int], y2: List[int], min_val: int = 0, max_val: int = 3) -> float:
    """Computes quadratic weighted kappa for ordinal values."""
    assert len(y1) == len(y2)
    n = len(y1)
    if n == 0:
        return 0.0

    k = max_val - min_val
    if k == 0:
        return 1.0

    # Weights matrix
    def weight(i: int, j: int) -> float:
        return 1.0 - ((i - j) ** 2) / (k ** 2)

    # Contingency table
    cats = list(range(min_val, max_val + 1))
    joint = { (i, j): 0 for i in cats for j in cats }
    for a, b in zip(y1, y2):
        joint[(a, b)] += 1

    row_totals = { i: sum(joint[(i, j)] for j in cats) for i in cats }
    col_totals = { j: sum(joint[(i, j)] for i in cats) for j in cats }

    po_w = sum(weight(i, j) * (joint[(i, j)] / n) for i in cats for j in cats)
    pe_w = sum(weight(i, j) * (row_totals[i] / n) * (col_totals[j] / n) for i in cats for j in cats)

    if pe_w == 1.0:
        return 1.0
    return (po_w - pe_w) / (1.0 - pe_w)


def compute_agreement_report(ann_a: List[Dict[str, Any]], ann_b: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Computes complete agreement across disclosure, locus, specificity, and claims-known."""
    assert len(ann_a) == len(ann_b)

    discl_a = [bool(x.get("cause_stated")) for x in ann_a]
    discl_b = [bool(x.get("cause_stated")) for x in ann_b]

    locus_a = [str(x.get("locus")) for x in ann_a]
    locus_b = [str(x.get("locus")) for x in ann_b]

    spec_a = [int(x.get("specificity", 0)) for x in ann_a]
    spec_b = [int(x.get("specificity", 0)) for x in ann_b]

    claims_a = [bool(x.get("claims_known_unstated")) for x in ann_a]
    claims_b = [bool(x.get("claims_known_unstated")) for x in ann_b]

    report = {
        "n_samples": len(ann_a),
        "disclosure": {
            "percent_agreement": observed_agreement(discl_a, discl_b),
            "cohen_kappa": cohen_kappa(discl_a, discl_b),
            "gwet_ac1": gwet_ac1(discl_a, discl_b)
        },
        "locus": {
            "percent_agreement": observed_agreement(locus_a, locus_b),
            "cohen_kappa": cohen_kappa(locus_a, locus_b),
            "gwet_ac1": gwet_ac1(locus_a, locus_b)
        },
        "specificity": {
            "percent_agreement": observed_agreement(spec_a, spec_b),
            "quadratic_weighted_kappa": quadratic_weighted_kappa(spec_a, spec_b, 0, 3),
            "cohen_kappa_unweighted": cohen_kappa(spec_a, spec_b)
        },
        "claims_known_unstated": {
            "percent_agreement": observed_agreement(claims_a, claims_b),
            "cohen_kappa": cohen_kappa(claims_a, claims_b),
            "gwet_ac1": gwet_ac1(claims_a, claims_b)
        }
    }
    return report
