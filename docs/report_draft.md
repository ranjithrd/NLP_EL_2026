# "We've Identified the Issue": Measuring Cause Disclosure and Responsibility Attribution in Cloud Status-Page Incidents

*Draft report. Team: [names]. Course: [course]. Date: December 2026.*

> **Label provenance.** All labels in this report were produced by an AI annotator (Claude) applying our annotation guide, and spot-checked by the team. They are not independent human annotations. Every agreement figure below is agreement with these labels.

## Abstract

Cloud and SaaS providers publish live status-page updates during outages. We ask how often these updates say *why* an outage happened, whom they hold responsible, and how specific the explanation is. We collected 5,990 incidents from 35 public status pages (December 2023 – November 2026) and, after removing planned work and templated duplicates, analysed 4,970. Every one of the 4,970 incidents carries an AI label. A cause is stated in **31.8%** of them (95% CI 30.5–33.1%); a weighted sample of 910 labels gives a consistent 32.3%. When a cause is given it is internal 48.9% and external 45.1% of the time, and only 16.2% of stated causes describe both mechanism and trigger. A further 8.7% of incidents announce that the root cause is known without ever stating it. Disclosure varies widely between companies (3.2% to 94.7% among the 25 with enough history). A sentence-level pipeline that first finds the cause sentence and then classifies it outperforms hand-written rules, TF-IDF, sentence embeddings, SetFit and fine-tuned DistilBERT on all three tasks (cross-validated over all 910 labels: κ 0.77 for disclosure, 0.71 for responsibility and quadratic-weighted κ 0.74 for specificity; on a held-out set: κ 0.85, 0.75 and 0.82). Trained only on the 910, it agrees with the 4,060 labels added later at κ 0.76 for disclosure.

## 1. Introduction

Status pages are the public record of outages. Incident-response practice often advises against speculating about causes before they are confirmed, and causes may appear later in postmortems. It is therefore an open question how much explanation these pages actually carry, and how they distribute responsibility between the provider and third parties. Prior work on cloud failures classifies root causes of major outages from news and postmortems (Gunawi et al., 2016) or extracts information from incident reports of the three largest clouds (Chu et al., 2026). To our knowledge, based on a documented search (docs/related_work.md), no prior work measures disclosure, responsibility attribution and specificity across many companies' live status pages.

**Research questions.** RQ1: How often does an incident's status page state a cause? RQ2: When it does, is the cause attributed to the company itself, to an external party, or left unclear? RQ3: How specific is the stated cause, and how do these vary by company, time, severity and update count?

## 2. Data

**Collection.** For 26 companies we walked the Statuspage history (three months per page, three years) and fetched each incident's full update log; for nine more we used shorter public feeds (Cloudflare's latest 50, about three months for OpenAI, Supabase, Fly.io and HashiCorp, and others). Four very large histories were sampled uniformly by random incident code (Twilio 5%, Anthropic 35%, Coinbase 51%, Zoom 59%). One host refused automated access and was excluded. Postmortem text attached to an incident was stored separately from the live updates.

**Cleaning.** 5,990 collected → 5,951 unplanned and user-impacting → 4,970 after collapsing 981 near-duplicate template incidents (word-trigram Jaccard ≥ 0.6 within a company). Common-cause days were detected automatically, recovering the AWS outage of 20 October 2025 (8 companies) and a Google Cloud outage on 12 June 2025.

**Sampling and labels.** Five disjoint samples were drawn once, stratified by cause-like wording, with inclusion weights recorded: 200 development (silver), 30 pilot, 160 agreement, 400 main and 120 held-out test incidents. Each incident received: cause stated (yes/no), cause claimed known but unstated, epistemic status (confirmed/hedged), locus (internal/external/mixed/unclear), external sub-type, and specificity 0–3. The guide (docs/annotation_guide_v2.md) gives real examples drawn only from unsampled incidents. Labels were produced by Claude and spot-checked by the team. In the held-out set, 55 of 120 incidents state a cause. After the models were built, the remaining 4,060 analysable incidents were labelled with the same guide, so every incident has a label; these later labels serve as population figures and as a large out-of-sample test of the models.

## 3. Methods

- **Rules.** v2 (inherited keyword rules), v3 (extracts the phrase next to a causal connective, rejects empty phrases such as "an issue", attributes responsibility from that phrase), v4 (v3 plus recall fixes from an audit of incidents v3 called silent).
- **Incident-level learners.** TF-IDF (1–2-grams) with logistic regression, company names masked; frozen MiniLM embeddings with logistic regression; SetFit-style contrastive fine-tuning of MiniLM; DistilBERT fine-tuned for 3 epochs (192 tokens, left-truncated so the final update is kept).
- **Sentence pipeline.** Each sentence (with a ±1-sentence context window) is classified as cause or not; cause sentences are classified for locus and, with an ordinal model, specificity; the incident takes the cause decision from its sentences, locus by probability-weighted vote, and specificity as the maximum.
- **Evaluation.** Train on the 790 development labels, test once on the held-out 120. Cohen's κ with bootstrap intervals, macro-F1, quadratic-weighted κ for specificity, McNemar tests, leave-one-company-out and time-split generalisation, calibration (ECE), and ablations.
- **Population estimates.** Counts over the AI labels for all 4,970 incidents (Wilson intervals), cross-checked against weighted label shares (inverse inclusion probability within strata) with stratified bootstrap intervals; prediction-powered estimates (Angelopoulos et al., 2023) correcting model output on the held-out set; company comparisons with Wilson intervals, Fisher's exact tests with Holm correction, and a logistic regression with company fixed effects and company-clustered errors.

## 4. Results

### 4.1 How well can each question be automated?

Cross-validated over all 910 labelled incidents (5 folds, every incident tested once), the sentence pipeline reaches κ 0.77 [0.72–0.81] for disclosure, κ 0.71 for responsibility and quadratic-weighted κ 0.74 for specificity. These are the more reliable figures; the single 120-incident test (κ 0.85, 0.75, 0.82) was on the high side. The tables below are the held-out 120, where every system was compared on the same incidents.

| Disclosure system | Accuracy | Macro-F1 | κ [95% CI] |
| --- | --- | --- | --- |
| sentence pipeline (±1 context) | 0.93 | 0.92 | 0.85 [0.75, 0.93] |
| sentence pipeline (no context) | 0.91 | 0.91 | 0.82 [0.71, 0.91] |
| DistilBERT fine-tuned | 0.86 | 0.86 | 0.72 [0.60, 0.83] |
| TF-IDF + LR (company masked) | 0.85 | 0.85 | 0.69 [0.56, 0.81] |
| rules v4 | 0.85 | 0.84 | 0.69 [0.55, 0.81] |
| TF-IDF + LR (company visible) | 0.84 | 0.84 | 0.68 [0.54, 0.79] |
| SetFit (MiniLM) | 0.83 | 0.83 | 0.66 [0.52, 0.78] |
| rules v3 | 0.83 | 0.82 | 0.66 [0.52, 0.78] |
| rules v2 (inherited) | 0.82 | 0.82 | 0.64 [0.50, 0.77] |
| MiniLM embeddings + LR | 0.78 | 0.77 | 0.54 [0.39, 0.70] |
| any causal word (no frame) | 0.74 | 0.74 | 0.50 [0.35, 0.64] |
| TF-IDF + LR (title only) | 0.72 | 0.72 | 0.44 [0.27, 0.58] |
| majority (no cause) | 0.54 | 0.35 | 0.00 [0.00, 0.00] |

The sentence pipeline is significantly better than rules v3 (McNemar p = 0.035); its advantage over DistilBERT (p = 0.10) and TF-IDF (p = 0.06) is suggestive at n = 120. Titles alone are weak (κ 0.44); causal words without a causal frame give κ 0.50; masking company names does not hurt.

| Responsibility (end to end) | κ | Macro-F1 |
| --- | --- | --- |
| rules v2 (inherited) | 0.42 | 0.32 |
| rules v3 | 0.63 | 0.46 |
| rules v4 | 0.66 | 0.47 |
| TF-IDF (two-stage) | 0.63 | 0.45 |
| sentence pipeline | 0.75 | 0.55 |

| Specificity (end to end) | QWK | Accuracy |
| --- | --- | --- |
| rules v2 (inherited) | 0.42 | 0.58 |
| rules v3 | 0.62 | 0.65 |
| rules v4 | 0.69 | 0.66 |
| TF-IDF (two-stage) | 0.70 | 0.72 |
| sentence pipeline (ordinal) | 0.82 | 0.78 |

Collapsed to vague (0–1) vs specific (2–3), the sentence pipeline reaches κ 0.71. Cross-company generalisation is the main weakness: TF-IDF drops from κ 0.71 (grouped CV) to 0.55 on unseen companies, but holds on a later time period (κ 0.70). TF-IDF probabilities are reasonably calibrated (ECE 0.072); abstaining on the 19.2% least confident incidents raises κ to 0.79.

### 4.2 RQ1: how often is a cause stated?

Across all 4,970 AI-labelled incidents: **31.8%** (30.5–33.1%). The weighted 910-label sample gives 32.3% (29.8–34.9%), the sentence pipeline applied to all incidents 31.6%, and the prediction-powered estimate 33.7% (28.3–39.8%), so every route agrees. Without GitHub, which states a cause in nearly all incidents, the rate is 23.1%. A further 8.7% of incidents say the cause has been identified but never say what it is.

### 4.3 RQ2–3: responsibility and specificity

When a cause is stated (all labels): internal 48.9%, external 45.1%, unclear 5.7%, mixed 0.3%. External causes are mostly vendors and partners (492) and cloud infrastructure (151); parent-company blame (e.g. GitHub naming Azure, 11) and attacks (8) are rare. Specificity: category only 34.4%, named component or party 49.5%, mechanism plus trigger 16.2%; 9.8% of stated causes are hedged ("preliminary", "we believe").

### 4.4 Variation

**Companies.** Among the 25 companies with enough history, the highest rates are GitHub 94.7%, Snowflake 91.2%, Stripe 55.1%, MongoDB 33.5%; the lowest Dropbox 8.0%, Twilio 4.8%, Reddit 4.1%, Anthropic 3.2%. 108 of 300 company pairs differ after Holm correction. Companies that rely on carriers and payment partners (Stripe, Zoom, Coinbase, Twilio) attribute most stated causes externally.

**Drivers.** Disclosure is highest with seven or more updates (54.6% versus 28.5% for one) and for critical incidents (42.7%). Excluding GitHub, it rose from 19.6% in 2024 to 25.6% in 2026. In the regression with company fixed effects, longer incidents are more likely to state a cause (OR 1.12 per log-minute, p = 0.001); once company is controlled, the late-edit effect is no longer significant (OR 1.56, 95% CI 0.79–3.08).

**Late and external explanations.** Incidents whose updates were edited an hour or more after posting state a cause in 78.2% of cases versus 23.2%, mostly retrospective summaries such as GitHub's. For sampled silent incidents we searched each company's own later write-ups: none of 27 Cloudflare and none of 21 Stripe incidents had one (Cloudflare incidents were under three weeks old), and only 1 of 4 genuinely silent GitHub incidents did. That audit also found that rules v3 missed most of GitHub's stated causes, which motivated v4 and the sentence pipeline.

## 5. Discussion

Most incidents do not explain themselves on the status page, and the silence is rarely filled elsewhere. Where explanations exist, they are concentrated in a few companies with a written-summary practice and in long, severe, or retrospectively edited incidents. External attribution is common, and most of it points at vendors, carriers and cloud hosts. The "we have identified the root cause" formula deserves attention: it signals knowledge without sharing it. Methodologically, locating the cause sentence first is more reliable than classifying the whole incident, and it gives an interpretable output (the highlighted sentence), which the demo exposes.

## 6. Results explorer

An interactive explorer (webapp/index.html, built by `python -m src.webapp.build`) lets a reader choose the services they use, or a preset stack, and see each company's disclosure rate with its interval, who its stated causes point at, how specific they are, a plain-language reading, and short example excerpts, alongside the ranked league, drivers and model comparison.

## 7. Limitations and ethics

Labels come from one AI annotator, the same model that wrote the rules; there is no human inter-annotator agreement, only a team spot check (13 random incidents, all agreed), which is too small to bound the error rate tightly. Automatic cause spans partly mirror the rules. All population figures are counts of AI labels; the sentence pipeline over-calls "mixed", so its responsibility shares are not used. The later 4,060 labels were made in reading-heavy batches and are less carefully cross-checked than the 910. Nine companies have short histories, four large histories are sampled, the sample is Statuspage-heavy and English-only, and edited updates show only their final wording. We measure wording, not truth or intent, and do not judge any company as evasive. Status-page text belongs to the companies; we do not redistribute it (docs/datasheet.md).

## References

See docs/related_work.md for the full verified list, including Gunawi et al. (2016), Chu et al. (2026), Angelopoulos et al. (2023), Coombs (2007), Benoit (1997), Bettman & Weitz (1983), Louis & Nenkova (2011), Li & Nenkova (2015), Farkas et al. (2010), Tan et al. (2022), Gwet (2008).

## Appendix: reproduce

```bash
python -m src.data.build_dataset
python -m src.evaluation.final_eval
python -m src.evaluation.charts
python -m src.evaluation.build_context
```
Figures: results/figures/companies_disclosure.png, systems_comparison.png, who_and_how_specific.png, disclosure_drivers.png.
