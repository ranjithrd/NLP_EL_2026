"""Regenerate the numbers block of PROJECT_CONTEXT.md from results/.

    python -m src.evaluation.build_context
"""

import json
import re
from datetime import date

from src.paths import DATA_DIR, REPO_ROOT

R = REPO_ROOT / "results"
pc = lambda x: f"{100 * x:.1f}%"
ci = lambda c: f"{100 * c[0]:.1f}–{100 * c[1]:.1f}%"
J = lambda n: json.loads((R / n).read_text()) if (R / n).exists() else None


def main():
    f, fn, au, bp, sc = J("final_eval.json"), json.loads((DATA_DIR / "processed/funnel.json").read_text()), J("silent_audit.json"), J("blog_postmortems.json"), J("spotcheck.json")
    F, P, W = fn["funnel"], f["population"], f["weighted_shares"]
    o = ["### Dataset", "", f"{F['raw']:,} incidents collected → {F['unplanned_user_impacting']:,} unplanned and user-impacting → **{F['analysable']:,} analysable** after removing {F['drop_templated_near_duplicates']} near-duplicate templates. "
         f"{fn['companies']} companies, Dec 2023 – Nov 2026. Common-cause days found automatically: " + "; ".join(fn["common_cause_days"]) + ".", "",
         f"Labels: **all {F['analysable']:,} analysable incidents are AI-labelled** (Claude). 910 of them form the model-building sample (dev {f['dev_n']} = silver 200 + pilot 30 + agreement 160 + main 400; held-out test {f['test_n']}); the other {f['pipeline_vs_rest_labels']['n']:,} were labelled afterwards and are used for population figures and an out-of-sample check.",
         (f"Team spot checks: {sc['n']} incidents, {pc(sc['fully_agreed'])} fully agreed with the AI label." if sc else "Team spot checks: **not done yet** (run `python -m src.annotation.app --annotator A --spotcheck 30`)."), ""]
    pv = f["prevalence"]
    o += ["### RQ1: how often is a cause stated?", "", "| Estimate | Cause stated | 95% CI |", "| --- | --- | --- |",
          f"| Weighted sample of {pv['rules v3, all 910 labels']['n_labelled']} labels | {pc(pv['rules v3, all 910 labels']['labels_only']['est'])} | {ci(pv['rules v3, all 910 labels']['labels_only']['ci95'])} |",
          f"| **All {P['overall']['n']:,} incidents, AI labels (headline)** | **{pc(P['overall']['rate'])}** | {ci(P['overall']['ci95'])} |",
          f"| Best model on all incidents (sentence pipeline) | {pc(f['population_pipeline']['overall']['rate'])} | {ci(f['population_pipeline']['overall']['ci95'])} |",
          f"| Prediction-powered, corrected on held-out 120 | {pc(pv['sentence pipeline trained on dev, corrected on locked test only']['prediction_powered']['est'])} | {ci(pv['sentence pipeline trained on dev, corrected on locked test only']['prediction_powered']['ci95'])} |", "",
          f"About **two in three incidents never say why**. Excluding GitHub: {pc(P['excluding_github']['rate'])}. Claims the cause is known but never states it: {pc(W['claims_known_unstated'])} of all incidents ({pc(W['claims_known_among_no_cause'])} of the silent ones).", "",
          "### RQ2–3: who is responsible, and how specific? (all AI labels)", "",
          "When a cause is stated: " + ", ".join(f"{k} {pc(v)}" for k, v in P["locus_given_cause"].items()) + ". Specificity: " + ", ".join(f"level {k} {pc(v)}" for k, v in P["specificity_given_cause"].items()) + ".",
          "Weighted 910-label sample, for comparison:",
          "When a cause is stated: " + ", ".join(f"{k} {pc(v)}" for k, v in W["locus_given_cause"].items()) + ". Specificity: " + ", ".join(f"level {k} {pc(v)}" for k, v in W["specificity_given_cause"].items()) + f". Hedged: {pc(W['hedged_given_cause'])}.",
          f"External causes by type (counts): {W['external_subtypes']}. Mixed and unclear are too rare to model.", "",
          "### Systems on the held-out 120 (agreement with AI labels)", "", "| System | Cause stated κ [95% CI] | Who κ | How specific QWK |", "| --- | --- | --- | --- |"]
    loc, spe = f["locus"], f["specificity"]
    alias = {"sentence pipeline (±1 context)": ("sentence pipeline", "sentence pipeline (ordinal)"), "TF-IDF + LR (company masked)": ("TF-IDF (two-stage)", "TF-IDF (two-stage)"),
             "rules v4": ("rules v4", "rules v4"), "rules v3": ("rules v3", "rules v3"), "rules v2 (inherited)": ("rules v2 (inherited)", "rules v2 (inherited)")}
    for n, v in sorted(f["disclosure"].items(), key=lambda z: -z[1]["kappa"]):
        a = alias.get(n)
        o.append(f"| {n} | {v['kappa']:.2f} [{v['kappa_ci95'][0]:.2f}–{v['kappa_ci95'][1]:.2f}] | {loc[a[0]]['kappa']:.2f} | {spe[a[1]]['qwk']:.2f} |" if a else f"| {n} | {v['kappa']:.2f} [{v['kappa_ci95'][0]:.2f}–{v['kappa_ci95'][1]:.2f}] | – | – |")
    g = f["generalisation_tfidf_dev"]
    cvv = f.get("cv_all_910_sentence_pipeline")
    if cvv:
        o += ["", f"**Cross-validated over all 910 labels (preferred figures):** sentence pipeline κ {cvv['disclosure']['kappa']:.2f} [{cvv['disclosure']['kappa_ci95'][0]:.2f}–{cvv['disclosure']['kappa_ci95'][1]:.2f}] cause stated, κ {cvv['locus']['kappa']:.2f} who, weighted κ {cvv['specificity']['qwk']:.2f} specificity."]
    pr = f["pipeline_vs_rest_labels"]
    o += ["", f"**Out-of-sample check on the {pr['n']:,} later-labelled incidents** (pipeline trained only on the 910): κ {pr['disclosure']['kappa']:.2f} [{pr['disclosure']['kappa_ci95'][0]:.2f}–{pr['disclosure']['kappa_ci95'][1]:.2f}] cause stated, κ {pr['locus']['kappa']:.2f} who, weighted κ {pr['specificity']['qwk']:.2f} specificity; cause rate {pc(pr['label_rate'])} by labels vs {pc(pr['pipeline_rate'])} by the pipeline."]
    o += ["", f"Best: **{f['best_disclosure_system']}**; it beats rules v3 (McNemar p = {f['mcnemar_vs_best']['rules v3']['p_exact']:.3f}); vs DistilBERT p = {f['mcnemar_vs_best']['DistilBERT fine-tuned']['p_exact']:.2f}, TF-IDF p = {f['mcnemar_vs_best']['TF-IDF + LR (company masked)']['p_exact']:.2f}.",
          f"Generalisation (TF-IDF on dev): grouped CV κ {g['grouped_5fold']['kappa']:.2f}, unseen company κ {g['leave_one_company_out']['kappa']:.2f}, later time period κ {g['time_split']['kappa']:.2f}. Calibration ECE {f['calibration_tfidf_test']['ece']:.3f}.", "",
          "### Companies (AI labels on every incident; ranked = ≥30 incidents and three-year history)", "", "| Company | Cause stated | 95% CI | External share of stated | Mean specificity |", "| --- | --- | --- | --- | --- |"]
    for c, v in sorted(P["companies"].items(), key=lambda z: -z[1]["rate"]):
        if v["ranked"]:
            o.append(f"| {c} | {v['k']}/{v['n']} = {pc(v['rate'])} | {ci(v['ci95'])} | {pc(v['external_share_of_stated']) if v['external_share_of_stated'] is not None else '–'} | {v['mean_specificity_of_stated']} |")
    o += ["", f"Median company {pc(P['company_spread']['median'])} (range {pc(P['company_spread']['min'])}–{pc(P['company_spread']['max'])}). {P['pairwise_fisher_holm']['significant_at_05']} of {P['pairwise_fisher_holm']['pairs']} company pairs differ after Holm correction.", "",
          "### Drivers and timing", "",
          "- Updates: " + ", ".join(f"{k}: {pc(v['rate'])}" for k, v in P["by_updates"].items()) + ". Impact: " + ", ".join(f"{k}: {pc(v['rate'])}" for k, v in P["by_impact"].items()) + ".",
          "- Year, excluding GitHub: " + ", ".join(f"{k}: {pc(v['rate'])}" for k, v in P["by_year_excluding_github"].items()) + ".",
          f"- Updates edited ≥1 h after posting: cause stated in {pc(P['late_edit']['edited']['rate'])} vs {pc(P['late_edit']['not_edited']['rate'])}. With company fixed effects the odds ratio is {P['regression']['odds_ratios']['late_edit'][0]} [{P['regression']['odds_ratios']['late_edit'][1]}–{P['regression']['odds_ratios']['late_edit'][2]}], p = {P['regression']['odds_ratios']['late_edit'][3]}. Longer incidents also state causes more (OR {P['regression']['odds_ratios']['log_dur'][0]} per log-minute).",
          (f"- Blog postmortems for silent incidents: Cloudflare {bp['by_company']['cloudflare']['explained_externally']}/{bp['by_company']['cloudflare']['n']}, Stripe {bp['by_company']['stripe']['explained_externally']}/{bp['by_company']['stripe']['n']}, GitHub {bp['by_company']['github']['explained_externally']}/{bp['by_company']['github']['n']}. Silence on the status page is rarely explained elsewhere." if bp else ""), ""]
    p = REPO_ROOT / "PROJECT_CONTEXT.md"
    t = p.read_text(encoding="utf-8")
    t = re.sub(r"(<!-- numbers:start -->).*?(<!-- numbers:end -->)", lambda m: m[1] + "\n" + "\n".join(o) + "\n" + m[2], t, flags=re.S)
    t = re.sub(r"\*\*Numbers regenerated: [^*]*\*\*", f"**Numbers regenerated: {date.today()}**", t)
    p.write_text(t, encoding="utf-8", newline="\n")
    print("updated", p)


if __name__ == "__main__":
    main()
