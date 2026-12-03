"""Population analyses on real incidents. Needs data/processed and silver labels.

    python -m src.evaluation.analysis   # -> results/analysis.json, results/figures/*.png
"""

import json
import warnings
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations

import numpy as np
import pandas as pd

from src.evaluation.company_stats import fisher, holm, wilson
from src.evaluation.labels import incidents, samples, silver, silver_split
from src.models.rules_v3 import RuleClassifierV3
from src.paths import DATA_DIR, REPO_ROOT

warnings.filterwarnings("ignore")
RESULTS = REPO_ROOT / "results"
SHORT = {"cloudflare", "docker", "plaid", "openai", "supabase", "flyio", "hashicorp", "slack", "googlecloud"}  # not three-year histories
MIN_N = 30


def t(x):
    return datetime.fromisoformat(x.replace("Z", "+00:00"))


def rate(k, n):
    lo, hi = wilson(k, n)
    return {"k": int(k), "n": int(n), "rate": round(k / n, 4) if n else None, "ci95": [round(lo, 4), round(hi, 4)] if n else None}


def prevalence(inc, pred, lab, ids):
    """Disclosure rate four ways. Labels are weighted by 1/inclusion probability within strata."""
    strata_of = {s["incident_id"]: s["stratum"] for s in samples()["silver"]}
    k = [i for i in ids if i in lab and not lab[i].get("not_an_incident")]
    y, f = np.array([lab[i]["cause_stated"] for i in k], float), np.array([pred[i]["cause_stated"] for i in k], float)
    st = np.array([strata_of[i] for i in k])
    N, nk = Counter(x["stratum"] for x in inc.values() if x["is_representative"]), Counter(st)
    wt = np.array([N[s] / nk[s] for s in st])
    F = np.array([pred[i]["cause_stated"] for i in pred], float)
    hm = lambda v, ww: float((v * ww).sum() / ww.sum())
    rng, g, pp, ac = np.random.default_rng(0), [], [], []

    def est(ix):
        yy, ff, ww = y[ix], f[ix], wt[ix]
        gold, ppi = hm(yy, ww), F.mean() + hm(yy - ff, ww)
        tpr, fpr = hm(ff[yy == 1], ww[yy == 1]), hm(ff[yy == 0], ww[yy == 0])
        return gold, ppi, (F.mean() - fpr) / (tpr - fpr)
    for _ in range(2000):
        ix = np.concatenate([rng.choice(np.where(st == s)[0], (st == s).sum()) for s in np.unique(st)])
        a, b, c = est(ix)
        g.append(a), pp.append(b), ac.append(c)
    pt, ci = est(np.arange(len(y))), lambda v: [round(float(q), 4) for q in np.percentile(v, [2.5, 97.5])]
    return {"n_labelled": len(y), "n_population": len(F), "classifier_raw": round(float(F.mean()), 4), "labels_only_weighted": {"est": round(pt[0], 4), "ci95": ci(g)},
            "prediction_powered": {"est": round(pt[1], 4), "ci95": ci(pp)}, "adjusted_classify_and_count": {"est": round(pt[2], 4), "ci95": ci(ac)}}


def main():
    inc = incidents()
    clf = RuleClassifierV3()
    reps = {i: x for i, x in inc.items() if x["is_representative"]}
    pred_all = {i: clf.classify_incident(x) for i, x in inc.items()}
    pred = {i: pred_all[i] for i in reps}
    lab = silver()
    out = {"note": "Disclosure/locus are rules-v3 outputs unless stated; labels are LLM silver, not human gold."}

    # 1 prevalence
    dev, test = silver_split()
    out["disclosure_prevalence_test_half"] = prevalence(inc, pred, lab, test)  # rules never tuned on these
    out["disclosure_prevalence_all_silver"] = prevalence(inc, pred, lab, dev + test)
    out["disclosure_raw_including_templates"] = round(float(np.mean([p["cause_stated"] for p in pred_all.values()])), 4)
    multi = [i for i in reps if not reps[i]["single_update"]]
    out["disclosure_excluding_single_update"] = round(float(np.mean([pred[i]["cause_stated"] for i in multi])), 4)
    w = {s["incident_id"]: s["weight"] for s in samples()["silver"]}
    L = [i for i in lab if not lab[i].get("not_an_incident")]
    W = sum(w[i] for i in L)
    share = lambda cond, base=None: round(sum(w[i] for i in L if cond(lab[i])) / (sum(w[i] for i in L if base(lab[i])) if base else W), 4)
    out["silver_weighted_shares"] = {
        "cause_stated": share(lambda y: y["cause_stated"]), "claims_known_unstated": share(lambda y: y["claims_known_unstated"]),
        "locus_given_cause": {l: share(lambda y: y["cause_stated"] and y["locus"] == l, lambda y: y["cause_stated"]) for l in ("internal", "external", "mixed", "unclear")},
        "specificity_given_cause": {str(s): share(lambda y: y["cause_stated"] and y["specificity"] == s, lambda y: y["cause_stated"]) for s in (1, 2, 3)},
        "hedged_given_cause": share(lambda y: y["cause_stated"] and y["epistemic"] == "hedged", lambda y: y["cause_stated"]),
        "external_subtypes_count": dict(Counter(lab[i]["external_subtype"] for i in L if lab[i]["locus"] in ("external", "mixed")))}

    # 2 companies
    by = defaultdict(list)
    for i, x in reps.items():
        by[x["company_id"]].append(i)
    comp = {}
    for c, ids in sorted(by.items()):
        d = [i for i in ids if pred[i]["cause_stated"]]
        ext = [i for i in d if pred[i]["locus"] in ("external", "mixed")]
        noaff = [i for i in ext if pred[i]["external_subtype"] != "affiliate"]
        all_c = [i for i in inc if inc[i]["company_id"] == c]
        comp[c] = {"disclosure": rate(len(d), len(ids)), "disclosure_with_templates": rate(sum(pred_all[i]["cause_stated"] for i in all_c), len(all_c)),
                   "external_or_mixed_given_cause": rate(len(ext), len(d)), "external_excl_affiliates": rate(len(noaff), len(d)),
                   "single_update_share": round(np.mean([reps[i]["single_update"] for i in ids]), 3), "late_edit_share": round(np.mean([reps[i]["late_edit"] for i in ids]), 3),
                   "short_history": c in SHORT, "ranked": len(ids) >= MIN_N and c not in SHORT}
    out["companies"] = comp
    R = [c for c in comp if comp[c]["ranked"]]
    tests = [(a, b, *fisher(comp[a]["disclosure"]["k"], comp[a]["disclosure"]["n"], comp[b]["disclosure"]["k"], comp[b]["disclosure"]["n"])) for a, b in combinations(R, 2)]
    adj = holm([x[3] for x in tests])
    out["pairwise_fisher_holm"] = {"pairs": len(tests), "significant_at_05": sum(p < .05 for p in adj)}

    # 3 regression
    import statsmodels.formula.api as smf
    df = pd.DataFrame([{"y": int(pred[i]["cause_stated"]), "company": x["company_id"], "impact": x["impact"], "log_dur": np.log1p(max(x["duration_min"] or 0, 0)),
                        "log_updates": np.log(x["n_updates"]), "log_comp": np.log1p(x["n_components"]), "year": x["year"], "late_edit": int(x["late_edit"]), "cc": int(x["common_cause"])}
                       for i, x in reps.items() if x["company_id"] in R])
    df["impact"] = df["impact"].where(df["impact"].isin(["none", "minor", "major", "critical"]), "none")
    df = df[df["year"] >= 2024]  # 2023 holds one month only
    m = smf.logit("y ~ C(impact, Treatment('minor')) + log_dur + log_updates + log_comp + C(year) + late_edit + cc + C(company)", df).fit(disp=0, maxiter=500, method="newton", cov_type="cluster", cov_kwds={"groups": df["company"].astype("category").cat.codes})
    ci = m.conf_int()
    out["regression_disclosure"] = {"n": len(df), "converged": bool(m.mle_retvals["converged"]), "pseudo_r2": round(float(m.prsquared), 3), "se": "clustered by company; company fixed effects",
        "odds_ratios": {k: {"or": round(float(np.exp(v)), 3), "ci95": [round(float(np.exp(ci.loc[k, 0])), 3), round(float(np.exp(ci.loc[k, 1])), 3)], "p": round(float(m.pvalues[k]), 4)} for k, v in m.params.items() if "company" not in k and k != "Intercept"}}

    ng = [i for i in reps if reps[i]["company_id"] != "github"]
    out["disclosure_excluding_github"] = rate(sum(pred[i]["cause_stated"] for i in ng), len(ng))
    out["disclosure_by_year_excluding_github"] = {str(y): rate(sum(pred[i]["cause_stated"] for i in ng if reps[i]["year"] == y), sum(reps[i]["year"] == y for i in ng)) for y in (2024, 2025, 2026)}
    cr = [comp[c]["disclosure"]["rate"] for c in R]
    out["company_spread"] = {"ranked_companies": len(R), "median_rate": round(float(np.median(cr)), 4), "min": min(cr), "max": max(cr), "unweighted_mean": round(float(np.mean(cr)), 4)}
    # 4 year strata
    out["disclosure_by_year"] = {str(y): rate(sum(pred[i]["cause_stated"] for i in reps if reps[i]["year"] == y), sum(reps[i]["year"] == y for i in reps)) for y in sorted({x["year"] for x in reps.values()})}
    out["disclosure_by_impact"] = {k: rate(sum(pred[i]["cause_stated"] for i in reps if reps[i]["impact"] == k), sum(reps[i]["impact"] == k for i in reps)) for k in ("none", "minor", "major", "critical")}
    out["disclosure_by_n_updates"] = {n: rate(sum(pred[i]["cause_stated"] for i in reps if f(reps[i]["n_updates"])), sum(f(reps[i]["n_updates"]) for i in reps)) for n, f in (("1", lambda n: n == 1), ("2-3", lambda n: 2 <= n <= 3), ("4-6", lambda n: 4 <= n <= 6), ("7+", lambda n: n >= 7))}

    # 5 time to cause
    first, stat = [], Counter()
    for i in reps:
        if pred[i]["cause_stated"]:
            k = pred[i]["first_cause_update"]
            u = reps[i]["updates"][max(k, 0)]
            stat["title" if k < 0 else u["status"]] += 1
            if k >= 0 and (u["edited_after_hours"] or 0) < 1:
                first.append((max(0, (t(u["at"]) - t(reps[i]["updates"][0]["at"])).total_seconds() / 60), k + 1))
    out["time_to_cause"] = {"n_unedited": len(first), "median_minutes_from_first_update": round(float(np.median([a for a, _ in first])), 1), "iqr_minutes": [round(float(q), 1) for q in np.percentile([a for a, _ in first], [25, 75])],
                            "median_update_index": float(np.median([b for _, b in first])), "status_at_first_cause": dict(stat)}

    # 6 claims known: does a cause ever follow? (sentence-level, so it can precede a stated cause)
    ck = {}
    for i, x in reps.items():
        for ui, u in enumerate(x["updates"]):
            if any(clf.classify_sentence(s, x["company_id"]).get("claims_known") for s in u["sentences"]):
                ck[i] = ui
                break
    later = [i for i in ck if pred[i]["cause_stated"]]
    out["claims_cause_known"] = {"incidents_claiming_cause_known": len(ck), "share_of_analysable": round(len(ck) / len(reps), 4), "cause_stated_somewhere": rate(len(later), len(ck)),
                                 "with_published_postmortem": rate(sum(bool(reps[i]["postmortem"]) for i in ck), len(ck))}

    # 7 late edits
    le = [i for i in reps if reps[i]["late_edit"]]
    nl = [i for i in reps if not reps[i]["late_edit"]]
    out["late_edits"] = {"note": "an update changed >=1h after posting; original wording is not recoverable", "share": rate(len(le), len(reps)), "disclosure_if_late_edited": rate(sum(pred[i]["cause_stated"] for i in le), len(le)), "disclosure_if_not": rate(sum(pred[i]["cause_stated"] for i in nl), len(nl))}

    # 8 postmortems attached to the incident page
    silent = [i for i in reps if not pred[i]["cause_stated"]]
    has = [i for i in silent if len(reps[i]["postmortem"].split()) >= 30]
    pm_by = {c: rate(sum(len(reps[i]["postmortem"].split()) >= 30 for i in by[c] if not pred[i]["cause_stated"]), sum(not pred[i]["cause_stated"] for i in by[c])) for c in by}
    d = [(t(reps[i]["postmortem_at"]) - t(reps[i]["updates"][0]["at"])).total_seconds() / 86400 for i in has if reps[i]["postmortem_at"]]
    out["postmortem_crosscheck"] = {"scope": "postmortems attached on the status page itself; external blogs not searched", "status_page_silent": len(silent), "silent_with_attached_postmortem": rate(len(has), len(silent)),
        "median_days_to_postmortem": round(float(np.median(d)), 2) if d else None, "iqr_days": [round(float(q), 2) for q in np.percentile(d, [25, 75])] if d else None, "n_dated": len(d),
        "any_incident_with_postmortem": rate(sum(len(x["postmortem"].split()) >= 30 for x in reps.values()), len(reps)),
        "by_company_silent_explained": {c: r for c, r in sorted(pm_by.items(), key=lambda z: -(z[1]["rate"] or 0)) if r["k"]}, "ids": has}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "analysis.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    with open(DATA_DIR / "processed" / "rules_v3_predictions.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for i in sorted(pred_all):
            f.write(json.dumps(pred_all[i], ensure_ascii=False) + "\n")
    return out


if __name__ == "__main__":
    o = main()
    print(json.dumps({k: v for k, v in o.items() if k not in ("companies",)}, indent=1, default=str)[:9000])
