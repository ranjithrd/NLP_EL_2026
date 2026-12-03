"""Final evaluation on AI labels: train on dev (790), test once on the locked set (120).

    python -m src.evaluation.final_eval      # -> results/final_eval.json, results/error_sheet_final.csv
Labels are AI-generated (Claude) and team spot-checked; see data/labels/*_ai.json.
"""

import csv
import json
import re
from collections import Counter, defaultdict

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold

from src.data.build_dataset import CAUSE_RE
from src.evaluation.agreement import cohen_kappa
from src.evaluation.company_stats import wilson
from src.evaluation.error_analysis import reliability, tag
from src.evaluation.labels import ai_dev, ai_test, incidents, samples
from src.evaluation.run_agreement import boot_ci
from src.models.experiments import RESULTS, ece, make, mask_company, mcnemar, score
from src.models.rules_v2 import RuleClassifierV2
from src.models.rules_v3 import RuleClassifierV3
from src.models.rules_v4 import RuleClassifierV4
from src.models.sentences import MIXED_SHARE, Ordinal, features, rows

LOCI = ("internal", "external", "mixed", "unclear")


def sentence_fit_predict(inc, dev, test, context=True):
    R, T = rows(inc, dev), rows(inc, {i: {**y, "cause_span": []} for i, y in test.items()})
    F = features(context)
    Xa, Xb = F.fit_transform(R), F.transform(T)
    clf = LogisticRegression(class_weight="balanced", max_iter=3000, C=4).fit(Xa, [r["y"] for r in R])
    ca = [k for k, r in enumerate(R) if r["y"]]
    L = LogisticRegression(class_weight="balanced", max_iter=3000, C=4).fit(Xa[ca], [R[k]["locus"] for k in ca])
    O = Ordinal().fit(Xa[ca], [R[k]["spec"] for k in ca])
    prob, lp, sp = clf.predict_proba(Xb)[:, 1], L.predict_proba(Xb), O.predict(Xb)
    by = defaultdict(list)
    for k, r in enumerate(T):
        by[r["id"]].append(k)
    out = {}
    for i in test:
        hit = [k for k in by[i] if prob[k] >= .5]
        if not hit:
            out[i] = {"cause_stated": False, "locus": "none", "specificity": 0, "p": float(prob[by[i]].max()), "cause_keys": []}
            continue
        w = defaultdict(float)
        for k in hit:
            for l, v in zip(L.classes_, lp[k]):
                w[l] += prob[k] * v
        t = sum(w.values())
        loc = "mixed" if w["internal"] / t > MIXED_SHARE and w["external"] / t > MIXED_SHARE else max(w, key=w.get)
        top = max(hit, key=lambda k: prob[k])
        out[i] = {"cause_stated": True, "locus": loc, "specificity": int(max(sp[k] for k in hit)), "p": float(prob[by[i]].max()),
                  "cause_keys": [T[k]["key"] for k in sorted(hit, key=lambda k: -prob[k])], "top_key": T[top]["key"]}
    return out


def prevalence(inc, lab, pop_pred, lab_pred):
    """Weighted labels-only and prediction-powered disclosure rate with a stratified bootstrap."""
    st = {s["incident_id"]: s["stratum"] for v in samples().values() for s in v}
    reps = [i for i, x in inc.items() if x["is_representative"]]
    N = Counter(inc[i]["stratum"] for i in reps)
    ids = [i for i in lab if not lab[i].get("not_an_incident")]
    s = np.array([st[i] for i in ids])
    n = Counter(s)
    w = np.array([N[k] / n[k] for k in s])
    y = np.array([lab[i]["cause_stated"] for i in ids], float)
    f = np.array([lab_pred[i] for i in ids], float)
    F = np.array([pop_pred[i] for i in reps], float)
    hm = lambda v, ww: float((v * ww).sum() / ww.sum())
    rng, A, B = np.random.default_rng(0), [], []
    for _ in range(2000):
        ix = np.concatenate([rng.choice(np.where(s == k)[0], (s == k).sum()) for k in np.unique(s)])
        A.append(hm(y[ix], w[ix])); B.append(F.mean() + hm(y[ix] - f[ix], w[ix]))
    q = lambda v: [round(float(t), 4) for t in np.percentile(v, [2.5, 97.5])]
    return {"n_labelled": len(ids), "labels_only": {"est": round(hm(y, w), 4), "ci95": q(A)},
            "prediction_powered": {"est": round(F.mean() + hm(y - f, w), 4), "ci95": q(B)}, "classifier_raw": round(float(F.mean()), 4)}


SHORT = {"cloudflare", "docker", "plaid", "openai", "supabase", "flyio", "hashicorp", "slack", "googlecloud"}


def population(inc, reps, pop, system="sentence pipeline trained on all 910 AI labels"):
    """Disclosure, responsibility and specificity across all analysable incidents, by company, year and more."""
    from scipy.stats import fisher_exact
    from src.evaluation.company_stats import holm
    rate = lambda ids: (lambda k, n: {"k": k, "n": n, "rate": round(k / n, 4) if n else None, "ci95": [round(v, 4) for v in wilson(k, n)] if n else None})(sum(pop[i]["cause_stated"] for i in ids), len(ids))
    out = {"system": system, "overall": rate(reps)}
    stated = [i for i in reps if pop[i]["cause_stated"]]
    out["locus_given_cause"] = {l: round(sum(pop[i]["locus"] == l for i in stated) / len(stated), 4) for l in LOCI}
    out["specificity_given_cause"] = {str(k): round(sum(pop[i]["specificity"] == k for i in stated) / len(stated), 4) for k in (1, 2, 3)}
    by = defaultdict(list)
    for i in reps:
        by[inc[i]["company_id"]].append(i)
    comp = {}
    for c, ids in sorted(by.items()):
        st = [i for i in ids if pop[i]["cause_stated"]]
        comp[c] = {**rate(ids), "external_share_of_stated": round(sum(pop[i]["locus"] in ("external", "mixed") for i in st) / len(st), 4) if st else None,
                   "mean_specificity_of_stated": round(float(np.mean([pop[i]["specificity"] for i in st])), 2) if st else None,
                   "ranked": len(ids) >= 30 and c not in SHORT}
    out["companies"] = comp
    R = [c for c in comp if comp[c]["ranked"]]
    ps = []
    for a in range(len(R)):
        for b in range(a + 1, len(R)):
            x, y = comp[R[a]], comp[R[b]]
            ps.append(fisher_exact([[x["k"], x["n"] - x["k"]], [y["k"], y["n"] - y["k"]]])[1])
    out["pairwise_fisher_holm"] = {"pairs": len(ps), "significant_at_05": int(sum(p < .05 for p in holm(ps)))}
    cr = [comp[c]["rate"] for c in R]
    out["company_spread"] = {"ranked": len(R), "median": round(float(np.median(cr)), 4), "min": min(cr), "max": max(cr)}
    ng = [i for i in reps if inc[i]["company_id"] != "github"]
    out["excluding_github"] = rate(ng)
    out["by_year"] = {str(y): rate([i for i in reps if inc[i]["year"] == y]) for y in (2024, 2025, 2026)}
    out["by_year_excluding_github"] = {str(y): rate([i for i in ng if inc[i]["year"] == y]) for y in (2024, 2025, 2026)}
    out["by_impact"] = {k: rate([i for i in reps if inc[i]["impact"] == k]) for k in ("none", "minor", "major", "critical")}
    out["by_updates"] = {n: rate([i for i in reps if f(inc[i]["n_updates"])]) for n, f in (("1", lambda n: n == 1), ("2-3", lambda n: 2 <= n <= 3), ("4-6", lambda n: 4 <= n <= 6), ("7+", lambda n: n >= 7))}
    out["late_edit"] = {"edited": rate([i for i in reps if inc[i]["late_edit"]]), "not_edited": rate([i for i in reps if not inc[i]["late_edit"]])}
    try:
        import pandas as pd
        import statsmodels.formula.api as smf
        df = pd.DataFrame([{"y": int(pop[i]["cause_stated"]), "company": inc[i]["company_id"], "impact": inc[i]["impact"] if inc[i]["impact"] in ("none", "minor", "major", "critical") else "none",
                            "log_dur": np.log1p(max(inc[i]["duration_min"] or 0, 0)), "log_updates": np.log(inc[i]["n_updates"]), "year": inc[i]["year"], "late_edit": int(inc[i]["late_edit"])}
                           for i in reps if inc[i]["company_id"] in R and inc[i]["year"] >= 2024])
        m = smf.logit("y ~ C(impact, Treatment('minor')) + log_dur + log_updates + C(year) + late_edit + C(company)", df).fit(disp=0, method="newton", maxiter=300, cov_type="cluster", cov_kwds={"groups": df["company"].astype("category").cat.codes})
        ci = m.conf_int()
        out["regression"] = {"n": len(df), "converged": bool(m.mle_retvals["converged"]), "pseudo_r2": round(float(m.prsquared), 3),
                             "odds_ratios": {k: [round(float(np.exp(v)), 3), round(float(np.exp(ci.loc[k, 0])), 3), round(float(np.exp(ci.loc[k, 1])), 3), round(float(m.pvalues[k]), 4)] for k, v in m.params.items() if "company" not in k and k != "Intercept"}}
    except ImportError as e:
        out["regression"] = f"skipped: {e}"
    return out


def main():
    inc, dev, test = incidents(), ai_dev(), ai_test()
    D, T = list(dev), list(test)
    yD, yT = [bool(dev[i]["cause_stated"]) for i in D], [bool(test[i]["cause_stated"]) for i in T]
    txt = lambda i: mask_company(inc[i])
    v2, v3, v4 = RuleClassifierV2(), RuleClassifierV3(), RuleClassifierV4()
    R = {n: {i: c.classify_incident({**inc[i], "all_sentences": [s for u in inc[i]["updates"] for s in u["sentences"]]}) for i in T}
         for n, c in (("rules v2 (inherited)", v2), ("rules v3", v3), ("rules v4", v4))}
    tf = make("tfidf").fit([txt(i) for i in D], yD)
    pT = tf.predict_proba([txt(i) for i in T])[:, 1]
    tf_raw = make("tfidf").fit([inc[i]["title"] + " . " + inc[i]["text"] for i in D], yD)
    tf_title = make("tfidf").fit([inc[i]["title"] for i in D], yD)
    sent = sentence_fit_predict(inc, dev, test)
    sent_noctx = sentence_fit_predict(inc, dev, test, context=False)
    disc = {"majority (no cause)": [False] * len(T), "any causal word (no frame)": [bool(CAUSE_RE.search(inc[i]["title"] + " " + inc[i]["text"])) for i in T],
            **{n: [bool(R[n][i]["cause_stated"]) for i in T] for n in R},
            "TF-IDF + LR (company masked)": list(pT >= .5), "TF-IDF + LR (company visible)": [bool(v) for v in tf_raw.predict([inc[i]["title"] + " . " + inc[i]["text"] for i in T])],
            "TF-IDF + LR (title only)": [bool(v) for v in tf_title.predict([inc[i]["title"] for i in T])],
            "sentence pipeline (±1 context)": [sent[i]["cause_stated"] for i in T], "sentence pipeline (no context)": [sent_noctx[i]["cause_stated"] for i in T]}
    try:
        from src.models.experiments import embed
        E = embed([txt(i) for i in D + T])
        mlr = LogisticRegression(class_weight="balanced", max_iter=3000, C=1).fit(E[:len(D)], yD)
        disc["MiniLM embeddings + LR"] = [bool(v) for v in mlr.predict(E[len(D):])]
    except Exception as e:  # transformers missing
        print("MiniLM skipped:", e)
    for name in ("distilbert", "setfit"):
        p = RESULTS / f"holdout_{name}.json"
        if p.exists():
            P = json.loads(p.read_text())["predictions"]
            disc[{"distilbert": "DistilBERT fine-tuned", "setfit": "SetFit (MiniLM)"}[name]] = [P[i] for i in T]
    out = {"labels": "AI labels (Claude), team spot-checked", "dev_n": len(D), "test_n": len(T),
           "test_counts": {"cause_stated": sum(yT), "locus": dict(Counter(test[i]["locus"] for i in T)), "specificity": dict(Counter(str(test[i]["specificity"]) for i in T)),
                           "claims_known": sum(test[i]["claims_known_unstated"] for i in T)}}
    out["disclosure"] = {n: {**score(yT, p), "kappa_ci95": boot_ci(cohen_kappa, yT, p)} for n, p in disc.items()}
    best = max((n for n in disc if n != "majority (no cause)"), key=lambda n: out["disclosure"][n]["kappa"])
    out["best_disclosure_system"] = best
    out["mcnemar_vs_best"] = {n: mcnemar(yT, disc[best], p) for n, p in disc.items() if n != best}

    # who and how specific: end to end on all 120 (no cause = "none"/0)
    gl, gs = [test[i]["locus"] for i in T], [int(test[i]["specificity"]) for i in T]
    C = [i for i in D if dev[i]["cause_stated"]]
    tl = make("tfidf").fit([txt(i) for i in C], [dev[i]["locus"] for i in C])
    ts = make("tfidf").fit([txt(i) for i in C], [int(dev[i]["specificity"]) for i in C])
    tfl = [tl.predict([txt(i)])[0] if c else "none" for i, c in zip(T, pT >= .5)]
    tfs = [int(ts.predict([txt(i)])[0]) if c else 0 for i, c in zip(T, pT >= .5)]
    out["locus"] = {**{n: score(gl, [R[n][i]["locus"] for i in T]) for n in R}, "TF-IDF (two-stage)": score(gl, tfl), "sentence pipeline": score(gl, [sent[i]["locus"] for i in T])}
    out["specificity"] = {**{n: score(gs, [int(R[n][i]["specificity"]) for i in T], True) for n in R}, "TF-IDF (two-stage)": score(gs, tfs, True),
                          "sentence pipeline (ordinal)": score(gs, [sent[i]["specificity"] for i in T], True)}
    both = [k for k, i in enumerate(T) if test[i]["cause_stated"] and sent[i]["cause_stated"]]
    out["locus_when_cause_found"] = {"sentence pipeline": score([gl[k] for k in both], [sent[T[k]]["locus"] for k in both])}
    out["claims_known"] = {n: score([bool(test[i]["claims_known_unstated"]) for i in T], [bool(R[n][i]["claims_known_unstated"]) for i in T]) for n in ("rules v3", "rules v4")}
    out["specificity_collapsed_vague_vs_specific"] = {n: score([0 if s <= 1 else 1 for s in gs], [0 if s <= 1 else 1 for s in p]) for n, p in
                                                     (("rules v3", [int(R["rules v3"][i]["specificity"]) for i in T]), ("sentence pipeline", [sent[i]["specificity"] for i in T]))}

    # calibration, abstention
    out["calibration_tfidf_test"] = {"ece": ece(yT, pT), "reliability": reliability(yT, pT)}
    keep = [k for k, p in enumerate(pT) if not .35 < p < .65]
    out["abstain_between_0.35_0.65"] = {"share_abstained": round(1 - len(keep) / len(T), 3), **score([yT[k] for k in keep], [bool(pT[k] >= .5) for k in keep])}

    # generalisation on dev
    X, g, comp = np.array([txt(i) for i in D], dtype=object), [inc[i]["cluster"] for i in D], [inc[i]["company_id"] for i in D]
    def cv(split, groups):
        p = np.zeros(len(D), bool)
        for a, b in split.split(X, yD, groups):
            p[b] = make("tfidf").fit(X[a], np.array(yD)[a]).predict(X[b])
        return score(yD, list(p))
    order = sorted(range(len(D)), key=lambda k: inc[D[k]]["created_at"])
    cut = int(.7 * len(order))
    tm = make("tfidf").fit(X[order[:cut]], np.array(yD)[order[:cut]])
    out["generalisation_tfidf_dev"] = {"grouped_5fold": cv(StratifiedGroupKFold(5, shuffle=True, random_state=0), g), "leave_one_company_out": cv(GroupKFold(len(set(comp))), comp),
                                       "time_split": {"cutoff": inc[D[order[cut]]]["created_at"][:10], **score([yD[k] for k in order[cut:]], list(tm.predict(X[order[cut:]])))}}

    # error sheet
    with open(RESULTS / "error_sheet_final.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["system", "incident_id", "company", "gold_cause_stated", "pred", "machine_tag", "excerpt", "human_reason"])
        tags = {}
        for n in ("rules v3", best, "sentence pipeline (±1 context)"):
            for k in [k for k in range(len(T)) if disc[n][k] != yT[k]][:30]:
                t = tag(inc[T[k]]["text"], yT[k], disc[n][k])
                tags.setdefault(n, Counter())[t] += 1
                w.writerow([n, T[k], inc[T[k]]["company_id"], yT[k], disc[n][k], t, inc[T[k]]["text"][:300], ""])
    out["error_tags"] = {n: dict(v) for n, v in tags.items()}

    # population estimates using every AI label
    allab = {**dev, **test}
    reps = [i for i, x in inc.items() if x["is_representative"]]
    full = make("tfidf").fit([txt(i) for i in allab], [bool(allab[i]["cause_stated"]) for i in allab])
    pop_tf = dict(zip(reps, full.predict([txt(i) for i in reps])))
    pop_v3 = {i: v3.classify_incident(inc[i])["cause_stated"] for i in reps}
    out["prevalence"] = {"rules v3, all 910 labels": prevalence(inc, allab, pop_v3, pop_v3),
                         "TF-IDF trained on dev, corrected on locked test only": prevalence(inc, test, dict(zip(reps, tf.predict([txt(i) for i in reps]))), {i: bool(p) for i, p in zip(T, pT >= .5)})}
    st = {s["incident_id"]: s["stratum"] for v in samples().values() for s in v}
    N = Counter(inc[i]["stratum"] for i in reps)
    L = [i for i in allab if not allab[i].get("not_an_incident")]
    n = Counter(st[i] for i in L)
    W = {i: N[st[i]] / n[st[i]] for i in L}
    share = lambda cond, base: round(sum(W[i] for i in L if cond(allab[i])) / sum(W[i] for i in L if base(allab[i])), 4)
    cs = lambda y: y["cause_stated"]
    out["weighted_shares"] = {"cause_stated": share(cs, lambda y: True), "claims_known_unstated": share(lambda y: y["claims_known_unstated"], lambda y: True),
                              "claims_known_among_no_cause": share(lambda y: y["claims_known_unstated"], lambda y: not y["cause_stated"]),
                              "locus_given_cause": {l: share(lambda y: cs(y) and y["locus"] == l, cs) for l in LOCI},
                              "specificity_given_cause": {str(s): share(lambda y: cs(y) and y["specificity"] == s, cs) for s in (1, 2, 3)},
                              "hedged_given_cause": share(lambda y: cs(y) and y["epistemic"] == "hedged", cs),
                              "external_subtypes": dict(Counter(allab[i]["external_subtype"] for i in L if allab[i]["locus"] in ("external", "mixed")))}
    # population with the best system: sentence pipeline trained on all 910 labels
    pop = sentence_fit_predict(inc, allab, {i: {"cause_stated": False, "locus": "none", "specificity": 0} for i in reps})
    sent_dev_pop = sentence_fit_predict(inc, dev, {i: {"cause_stated": False, "locus": "none", "specificity": 0} for i in reps})
    out["prevalence"]["sentence pipeline trained on dev, corrected on locked test only"] = prevalence(
        inc, test, {i: sent_dev_pop[i]["cause_stated"] for i in reps}, {i: sent[i]["cause_stated"] for i in T})
    out["population_pipeline"] = population(inc, reps, pop)
    # every analysable incident is AI-labelled: describe the population from the labels themselves
    from src.evaluation.labels import ai_rest
    rest = ai_rest()
    full_lab = {**rest, **allab}
    poplab = {i: {"cause_stated": bool(full_lab[i]["cause_stated"]), "locus": full_lab[i]["locus"], "specificity": int(full_lab[i]["specificity"]),
                  "claims_known_unstated": bool(full_lab[i].get("claims_known_unstated")), "source": "ai_label", "top_key": pop[i].get("top_key")} if i in full_lab else {**pop[i], "source": "pipeline"} for i in reps}
    out["population"] = population(inc, reps, poplab, "AI labels (Claude) for every analysable incident")
    out["population"]["label_coverage"] = round(sum(i in full_lab for i in reps) / len(reps), 4)
    # out-of-sample check: the pipeline trained on the 910 sampled labels, scored against the 4,060 labels it never saw
    R_ = [i for i in reps if i in rest]
    yR = [bool(rest[i]["cause_stated"]) for i in R_]
    out["pipeline_vs_rest_labels"] = {"n": len(R_),
        "disclosure": {**score(yR, [pop[i]["cause_stated"] for i in R_]), "kappa_ci95": boot_ci(cohen_kappa, yR, [pop[i]["cause_stated"] for i in R_])},
        "locus": score([rest[i]["locus"] for i in R_], [pop[i]["locus"] for i in R_]),
        "specificity": score([int(rest[i]["specificity"]) for i in R_], [pop[i]["specificity"] for i in R_], True),
        "label_rate": round(float(np.mean(yR)), 4), "pipeline_rate": round(float(np.mean([pop[i]["cause_stated"] for i in R_])), 4)}
    with open(RESULTS / "population_predictions.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        for i in reps:
            fh.write(json.dumps({"incident_id": i, **poplab[i]}) + "\n")
    # cross-validation over all 910 labels: every labelled incident is tested exactly once
    ids = list(allab)
    gr = [inc[i]["cluster"] for i in ids]
    yy = [bool(allab[i]["cause_stated"]) for i in ids]
    cvp = {}
    for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(ids, yy, gr):
        tr_, te_ = {ids[k]: allab[ids[k]] for k in a}, {ids[k]: allab[ids[k]] for k in b}
        cvp.update(sentence_fit_predict(inc, tr_, te_))
    out["cv_all_910_sentence_pipeline"] = {
        "disclosure": {**score(yy, [cvp[i]["cause_stated"] for i in ids]), "kappa_ci95": boot_ci(cohen_kappa, yy, [cvp[i]["cause_stated"] for i in ids])},
        "locus": score([allab[i]["locus"] for i in ids], [cvp[i]["locus"] for i in ids]),
        "specificity": score([int(allab[i]["specificity"]) for i in ids], [cvp[i]["specificity"] for i in ids], True)}
    by = defaultdict(list)
    for i in L:
        by[inc[i]["company_id"]].append(i)
    comp_out = {}
    for c, ids in sorted(by.items()):
        k = sum(allab[i]["cause_stated"] for i in ids)
        lo, hi = wilson(k, len(ids))
        ext = [i for i in ids if allab[i]["cause_stated"] and allab[i]["locus"] in ("external", "mixed")]
        allc = [i for i in reps if inc[i]["company_id"] == c]
        comp_out[c] = {"labelled_n": len(ids), "labelled_cause_rate": round(k / len(ids), 4), "ci95": [round(lo, 4), round(hi, 4)], "external_of_stated": [len(ext), k],
                       "tfidf_population_rate": round(float(np.mean([pop_tf[i] for i in allc])), 4), "population_n": len(allc)}
    out["companies_labelled"] = comp_out
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "final_eval.json").write_text(json.dumps(out, indent=1, default=float))
    for sec in ("disclosure", "locus", "specificity"):
        print("##", sec)
        for k, v in out[sec].items():
            print(f"   {k:38s} acc {v['accuracy']:.2f}  F1 {v['macro_f1']:.2f}  κ {v['kappa']:.2f}" + (f"  QWK {v['qwk']:.2f}" if "qwk" in v else ""))
    print("best", best, json.dumps({k: out[k] for k in ("prevalence", "weighted_shares", "generalisation_tfidf_dev", "calibration_tfidf_test", "abstain_between_0.35_0.65", "claims_known", "specificity_collapsed_vague_vs_specific")}, default=float)[:3500])


if __name__ == "__main__":
    main()
