"""Regenerate the numbers block of PROJECT_CONTEXT.md from results/ and data/processed/.

    python -m src.evaluation.build_context
"""

import json
import re
from datetime import date

from src.annotation.app import SETS, read_labels
from src.evaluation.labels import samples
from src.paths import DATA_DIR, REPO_ROOT

R = REPO_ROOT / "results"
pc = lambda x: f"{100 * x:.1f}%"
ci = lambda c: f"{100 * c[0]:.1f}–{100 * c[1]:.1f}%"


def load(name):
    p = R / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def main():
    a, e, f = load("analysis.json"), load("experiments_silver.json"), json.loads((DATA_DIR / "processed/funnel.json").read_text())
    fn, o = f["funnel"], []
    o += ["### Dataset (real, public status pages)", "", "| Filter step | Incidents |", "| --- | --- |", f"| Collected with full update logs | {fn['raw']:,} |",
          f"| − planned work that reached this step | {fn['drop_planned']} |", f"| − non-English | {fn['drop_non_english']} |", f"| − no user impact described | {fn['drop_no_user_impact']} |",
          f"| Unplanned, user-impacting | {fn['unplanned_user_impacting']:,} |", f"| − near-duplicate templates | {fn['drop_templated_near_duplicates']} |", f"| **Analysable** | **{fn['analysable']:,}** |", "",
          f"{f['companies']} companies. By year: " + ", ".join(f"{k}: {v:,}" for k, v in f["years"].items()) + " (2023 is December only).",
          "Common-cause days detected automatically: " + "; ".join(f["common_cause_days"]) + ".", ""]
    pt, pa, w = a["disclosure_prevalence_test_half"], a["disclosure_prevalence_all_silver"], a["silver_weighted_shares"]
    o += ["### RQ1: how often is a cause stated? (PRELIMINARY: LLM labels)", "", "| Estimate | Cause stated | 95% CI |", "| --- | --- | --- |",
          f"| Labels only, weighted, n = {pa['n_labelled']} (**use this one**) | **{pc(pa['labels_only_weighted']['est'])}** | {ci(pa['labels_only_weighted']['ci95'])} |",
          f"| Prediction-powered, held-out half, n = {pt['n_labelled']} | {pc(pt['prediction_powered']['est'])} | {ci(pt['prediction_powered']['ci95'])} |",
          f"| Adjusted classify-and-count, held-out half | {pc(pt['adjusted_classify_and_count']['est'])} | {ci(pt['adjusted_classify_and_count']['ci95'])} |",
          f"| Raw classifier (biased low, do not quote alone) | {pc(pt['classifier_raw'])} | – |", "",
          f"Claims the cause is known without stating it: {pc(w['claims_known_unstated'])} of incidents (LLM labels, weighted).",
          f"Sensitivity (raw classifier): including templates {pc(a['disclosure_raw_including_templates'])}; excluding single-update incidents {pc(a['disclosure_excluding_single_update'])}; excluding GitHub {pc(a['disclosure_excluding_github']['rate'])}.", ""]
    lg, sg = w["locus_given_cause"], w["specificity_given_cause"]
    o += ["### RQ2–3: who is responsible, and how specific? (PRELIMINARY: 89 cause-bearing LLM labels, weighted)", "",
          "Locus when a cause is stated: " + ", ".join(f"{k} {pc(v)}" for k, v in lg.items()) + ".",
          "Specificity when a cause is stated: " + ", ".join(f"level {k} {pc(v)}" for k, v in sg.items()) + f". Hedged: {pc(w['hedged_given_cause'])}.",
          f"External sub-types (count): {w['external_subtypes_count']}.", ""]
    o += ["### Systems on the held-out silver half (n = 100). Agreement with LLM labels, NOT accuracy", "", "| System (disclosure) | Agreement | Macro-F1 | κ |", "| --- | --- | --- | --- |"]
    for k, v in e["disclosure_test_half"].items():
        o.append(f"| {k} | {pc(v['accuracy'])} | {v['macro_f1']:.2f} | {v['kappa']:.2f} |")
    for p in sorted(R.glob("finetune_*_silver.json")):
        d = json.loads(p.read_text())
        t = d["runs"][0]["test_half"]
        o.append(f"| {d['model']} fine-tuned ({len(d['runs'])} seed) | {pc(t['accuracy'])} | {t['macro_f1']:.2f} | {t['kappa']:.2f} |")
    for p in sorted(R.glob("llm_*_silver.json")):
        d = json.loads(p.read_text())
        t = d["disclosure_test_half"]
        o.append(f"| {d['model']} zero-shot (local LLM) | {pc(t['accuracy'])} | {t['macro_f1']:.2f} | {t['kappa']:.2f} |")
    mc, r3 = e["mcnemar_rules_v3_vs"], e["rules_v3_test_half_end_to_end"]
    o += ["", f"McNemar, rules v3 vs: inherited v2 p = {mc['rules v2 (inherited)']['p_exact']:.2f}; TF-IDF p = {mc['TF-IDF + LR']['p_exact']:.2f}. Neither difference is significant at n = 100.",
          f"Rules v3 end to end: locus κ = {r3['locus_all_incidents']['kappa']:.2f}, specificity QWK = {r3['specificity_all_incidents']['qwk']:.2f}, claims-known κ = {r3['claims_known_unstated']['kappa']:.2f}.",
          f"Generalisation, TF-IDF macro-F1: grouped CV {e['disclosure_cv_all']['TF-IDF + LR']['macro_f1']['mean']:.2f} → leave-one-company-out {e['disclosure_leave_one_company_out']['TF-IDF + LR']['macro_f1']:.2f}. Performance drops on unseen companies.", ""]
    o += ["### Companies (rules-v3 output, uncorrected: undercounts, compare ranks and gaps only)", "", "| Company | Cause stated | Wilson 95% CI | External or mixed, of stated |", "| --- | --- | --- | --- |"]
    for c, v in sorted(a["companies"].items(), key=lambda z: -z[1]["disclosure"]["rate"]):
        if v["ranked"]:
            d, x = v["disclosure"], v["external_or_mixed_given_cause"]
            o.append(f"| {c} | {d['k']}/{d['n']} = {pc(d['rate'])} | {ci(d['ci95'])} | {x['k']}/{x['n']} |")
    gh = a["companies"]["github"]
    o += ["", "Not ranked (short history or n < 30): " + ", ".join(c for c, v in a["companies"].items() if not v["ranked"]) + ".",
          f"Median company {pc(a['company_spread']['median_rate'])}. {a['pairwise_fisher_holm']['significant_at_05']} of {a['pairwise_fisher_holm']['pairs']} pairwise differences survive Holm correction.",
          f"GitHub external share excluding affiliates (Microsoft/Azure): {gh['external_excl_affiliates']['k']}/{gh['external_excl_affiliates']['n']} vs {gh['external_or_mixed_given_cause']['k']}/{gh['external_or_mixed_given_cause']['n']} with. Unnamed providers cannot be resolved.", ""]
    le, ck, pm = a["late_edits"], a["claims_cause_known"], a["postmortem_crosscheck"]
    o += ["### Timing, edits and postmortems", "",
          f"- **Update record modified ≥ 1 h after posting: {pc(le['share']['rate'])}** of incidents. Cause stated in {pc(le['disclosure_if_late_edited']['rate'])} of edited vs {pc(le['disclosure_if_not']['rate'])} of unedited (rules v3). GitHub edits {pc(gh['late_edit_share'])} of its incidents. This is association: adding company effects makes it non-significant.",
          f"- {ck['incidents_claiming_cause_known']} incidents say at some point that the cause is known; only {pc(ck['cause_stated_somewhere']['rate'])} of those ever state it on the page (rules v3).",
          f"- Of {pm['status_page_silent']:,} incidents silent on cause, {pc(pm['silent_with_attached_postmortem']['rate'])} have a postmortem attached to the status page (median {pm['median_days_to_postmortem']} days). Highly concentrated: Linode alone is {pm['by_company_silent_explained']['linode']['k']} of {pm['silent_with_attached_postmortem']['k']}. External blogs were NOT searched.",
          "- Disclosure by number of updates (rules v3): " + ", ".join(f"{k}: {pc(v['rate'])}" for k, v in a["disclosure_by_n_updates"].items()) + ".",
          "- By year excluding GitHub (rules v3): " + ", ".join(f"{k}: {pc(v['rate'])}" for k, v in a["disclosure_by_year_excluding_github"].items()) + ".", "",
          "### Human annotation progress", "", "| Set | Needed | A | B | Adjudicated |", "| --- | --- | --- | --- | --- |"]
    sm = samples()
    for s in SETS:
        o.append(f"| {s} | {len(sm[s])} | {len(read_labels(s, 'A'))} | {len(read_labels(s, 'B'))} | {len(read_labels(s, 'adjudicated'))} |")
    p = REPO_ROOT / "PROJECT_CONTEXT.md"
    t = p.read_text(encoding="utf-8")
    t = re.sub(r"(<!-- numbers:start -->).*?(<!-- numbers:end -->)", lambda m: m[1] + "\n" + "\n".join(o) + "\n" + m[2], t, flags=re.S)
    t = re.sub(r"\*\*Numbers regenerated: [^*]*\*\*", f"**Numbers regenerated: {date.today()}**", t)
    p.write_text(t, encoding="utf-8", newline="\n")
    print("updated", p)


if __name__ == "__main__":
    main()
