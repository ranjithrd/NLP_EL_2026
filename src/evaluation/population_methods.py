"""Per-incident results for every analysable incident under each measurement method, for the method picker in the web app.

    python -m src.evaluation.population_methods   # -> results/population_methods.jsonl, results/population_methods.json, results/pipeline_predictions.jsonl
Methods: the AI labels themselves, and three automatic systems trained (or written) using only the 910 sampled labels.
Because the other 4,060 incidents were labelled later, each system is also scored against those unseen labels.
Only ids and labels are written, never incident text.
"""

import json

from src.evaluation.agreement import cohen_kappa
from src.evaluation.final_eval import sentence_fit_predict
from src.evaluation.labels import ai_dev, ai_rest, ai_test, incidents
from src.evaluation.run_agreement import boot_ci
from src.models.experiments import RESULTS, make, mask_company, score
from src.models.rules_v4 import RuleClassifierV4

METHODS = {"labels": "AI labels", "sentence": "Sentence pipeline", "tfidf": "TF-IDF two-stage", "rules": "Rules v4"}


def main():
    inc, allab, rest = incidents(), {**ai_dev(), **ai_test()}, ai_rest()
    full = {**rest, **allab}
    reps = [i for i, x in inc.items() if x["is_representative"]]
    txt = lambda i: mask_company(inc[i])
    v4 = RuleClassifierV4()
    rules = {i: v4.classify_incident({**inc[i], "all_sentences": [s for u in inc[i]["updates"] for s in u["sentences"]]}) for i in reps}
    sent = sentence_fit_predict(inc, allab, {i: {"cause_stated": False, "locus": "none", "specificity": 0} for i in reps})
    L = list(allab)
    C = [i for i in L if allab[i]["cause_stated"]]
    td = make("tfidf").fit([txt(i) for i in L], [bool(allab[i]["cause_stated"]) for i in L])
    tl = make("tfidf").fit([txt(i) for i in C], [allab[i]["locus"] for i in C])
    ts = make("tfidf").fit([txt(i) for i in C], [int(allab[i]["specificity"]) for i in C])
    X = [txt(i) for i in reps]
    d, l, s = td.predict(X), tl.predict(X), ts.predict(X)
    tf = {i: {"cause_stated": bool(a), "locus": b if a else "none", "specificity": int(c) if a else 0} for i, a, b, c in zip(reps, d, l, s)}
    known = {i: bool(rules[i]["claims_known_unstated"]) for i in reps}  # only the rules detect "cause known but unstated"
    pred = {"labels": {i: {"cause_stated": bool(full[i]["cause_stated"]), "locus": full[i]["locus"], "specificity": int(full[i]["specificity"]),
                           "claims_known_unstated": bool(full[i].get("claims_known_unstated"))} for i in reps},
            "sentence": {i: {k: sent[i][k] for k in ("cause_stated", "locus", "specificity")} | {"claims_known_unstated": known[i] and not sent[i]["cause_stated"]} for i in reps},
            "tfidf": {i: tf[i] | {"claims_known_unstated": known[i] and not tf[i]["cause_stated"]} for i in reps},
            "rules": {i: {"cause_stated": bool(rules[i]["cause_stated"]), "locus": rules[i]["locus"], "specificity": int(rules[i]["specificity"]),
                          "claims_known_unstated": known[i]} for i in reps}}
    with open(RESULTS / "population_methods.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        for i in reps:
            fh.write(json.dumps({"incident_id": i, **{m: [int(p[i]["cause_stated"]), p[i]["locus"], p[i]["specificity"], int(p[i]["claims_known_unstated"])] for m, p in pred.items()}}) + "\n")
    with open(RESULTS / "pipeline_predictions.jsonl", "w", encoding="utf-8", newline="\n") as fh:  # the production pipeline, used by the web app
        for i in reps:
            fh.write(json.dumps({"incident_id": i, "cause_stated": sent[i]["cause_stated"], "locus": sent[i]["locus"], "specificity": sent[i]["specificity"],
                                 "p": round(sent[i]["p"], 4), "top_key": sent[i].get("top_key")}) + "\n")
    R = [i for i in reps if i in rest]
    y = [bool(rest[i]["cause_stated"]) for i in R]
    unseen = {}
    for m in ("sentence", "tfidf", "rules"):
        p = pred[m]
        unseen[m] = {"n": len(R), "disclosure_kappa": round(cohen_kappa(y, [p[i]["cause_stated"] for i in R]), 3),
                     "disclosure_kappa_ci95": [round(v, 3) for v in boot_ci(cohen_kappa, y, [p[i]["cause_stated"] for i in R])],
                     "locus_kappa": round(score([rest[i]["locus"] for i in R], [p[i]["locus"] for i in R])["kappa"], 3),
                     "specificity_qwk": round(score([int(rest[i]["specificity"]) for i in R], [p[i]["specificity"] for i in R], True)["qwk"], 3),
                     "rate_on_unseen": round(sum(p[i]["cause_stated"] for i in R) / len(R), 4), "label_rate_on_unseen": round(sum(y) / len(R), 4)}
    (RESULTS / "population_methods.json").write_text(json.dumps({"methods": METHODS, "trained_on": len(allab), "agreement_with_unseen_labels": unseen}, indent=1))
    for m, v in unseen.items():
        print(f"{METHODS[m]:20s} κ {v['disclosure_kappa']:.3f} {v['disclosure_kappa_ci95']}  locus κ {v['locus_kappa']:.3f}  spec QWK {v['specificity_qwk']:.3f}  rate {v['rate_on_unseen']:.3f} vs {v['label_rate_on_unseen']:.3f}")


if __name__ == "__main__":
    main()
