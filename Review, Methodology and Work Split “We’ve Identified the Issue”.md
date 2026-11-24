# Review, Methodology and Work Split: “We’ve Identified the Issue”

Cause disclosure and attribution in cloud outage status pages · NLP project · Review of the Nov 5, 2026 proposal

## 1. Executive summary

The project is well scoped: three clear research questions, an honest limitations section, and a correct refusal to equate outsider-blame with spin. The main risks are in **measurement validity**, not in the modelling plan. Several headline numbers are probably biased, the evaluation design needs tightening before anything is trained, and a few edge cases (templated incidents, maintenance, hedged and negated causes, ownership of parent/sibling companies) are not yet handled.

This document has four parts:

1. Review findings and label-scheme changes (sections 2–4)
2. A full methodology with an edge-case catalogue (section 5)
3. A split of work between two people, **A** and **B**, with a timeline (section 6)
4. Related work, title and document edits (sections 7–8)

## 2. Problems that affect the headline results

### 2.1 The 76% “no cause” figure is probably too high

- All 3 blind-test errors were real cause → predicted “no cause”. The rules fail in one direction, so they over-call N.
- Hand-labelled samples show N at 63% (dev, 76/120) and 57.5% (blind, 23/40). Pooled: 99/160 = 62% (95% CI roughly 54–69%), well below 76%.
- Applying blind-test N precision (0.88) to the 566 predicted-N incidents gives about 67%.
- The true figure is plausibly in the low-to-mid 60s. Report a range, or use the correction in section 5.10.

### 2.2 The denominator includes things that never needed a cause

- The error table already contains “GitHub, planned network maintenance”. Status feeds hold scheduled maintenance, minor degradations and notices.
- Cloudflare (147 incidents, 95% no cause) likely has templated, per-datacentre entries. These inflate counts and make incidents non-independent.
- Filter or flag maintenance, report disclosure for unplanned, user-impacting incidents, and document how deduplication was done (exact vs near-duplicate).

### 2.3 The blind test is weaker than it looks

- 37/40 is 92.5%. The Wilson 95% CI is about 80–97%, not “mid-80s to high 90s”.
- One person wrote the label guide, wrote the rules and labelled the data: a shared-convention risk, not just a single-annotator limitation.
- Once the “our partner” fix is applied, the blind set becomes development data. A fresh locked test set is required.
- No U (unclear-owner) cases appeared in the blind set, so that rule is untested.
- Always predicting N scores 57.5%. Report this majority baseline.

### 2.4 Inconsistent figures

- “Under 5%” for Cloudflare vs 95% no cause on the chart (exactly 5%).
- The U rule fires once in 749 incidents but appears in 2 of 120 gold labels.
- 96 E + 87 I = 183 leaves no room for the one U incident, so U is silently folded into I or E.
- The 91 “identified but not stated” figure has no validation of its own.
- The period “2019–2026” misleads: 701 of 749 incidents are from 2026.

### 2.5 “Identified” is ambiguous

Statuspage has a literal state called “Identified”, and “the issue has been identified” is boilerplate. The Cloudflare (no cause) and Anthropic (claims to know the cause) examples differ only by “issue” vs “cause”. Define the flag as an explicit claim that the **cause or root cause** is known.

### 2.6 Non-disclosure is not necessarily evasion

Incident-response practice often says not to speculate before the cause is confirmed, and postmortems come later. Turn the status-pages-only limitation into a mini-study (section 5.12).

### 2.7 Company comparisons need uncertainty and controls

Companies differ in incident mix, severity, duration and number of updates; a one-update incident has no room for a cause. Add Wilson CIs, control for covariates, and correct for multiple comparisons (section 5.11).

## 3. Label scheme changes

- **Separate the dimensions** into three fields: Disclosure (cause stated yes/no, plus “claims known, unstated”), Locus (internal / external / unclear / mixed) and Specificity (ordinal 0–3).
- **Ordinal specificity, separating who from what:** 0 = none; 1 = category only (“a network issue”, “upstream provider”); 2 = named component or entity; 3 = mechanism plus trigger (“expired SSL certificate”).
- **Add “mixed”.** “A provider failure triggered a bug in our failover” is both. The 80-character tie-break is arbitrary.
- **Subdivide external** (optional tag): vendor/partner, customer-caused, attack, environment (power, fire, fibre cut).
- **Add epistemic status:** confirmed (“caused by”) vs hedged (“we believe”, “may be related to”).
- **Settle ownership edge cases in the guide:** parent and sibling companies, the underlying cloud host, and who counts as “self”.

## 4. Cheap rule-classifier fixes (before any model)

1. Require a causal frame (“due to”, “caused by”, “because of”, “triggered by”, “root cause”, “resulting from”) before a cue counts. This fixes the DigitalOcean N→I error.
2. Work at sentence level and aggregate up.
3. Handle negation and speculation (“not related to our provider”).
4. Treat “rolled back” as remediation evidence, a weaker cue, not automatically a cause.
5. Add maintenance as an explicit class or exclusion.
6. Add missing lexicon entries (“our partner” and variants) **only on the dev set**, then measure on the fresh test set.

## 5. Detailed methodology

### 5.1 Definitions (write these first, one place only)

- **Incident:** one status-page entry with a unique ID, from first update to the update with status “resolved” (or the last update if never resolved).
- **Unplanned, user-impacting incident:** not flagged as scheduled maintenance, with at least one update describing degraded or unavailable service.
- **Cause statement:** a sentence (or two adjacent sentences) that asserts why the event happened, not what the impact was and not what is being done.
- **Cause claimed but unstated:** an explicit claim that the cause or root cause is known, with no cause statement anywhere in the incident.
- **Self:** the writing company’s own organisation, products and brands (alias list per company, section 5.2).

### 5.2 Data freeze and scope

1. **Pin the source.** Record the repository commit hash and snapshot date, store a copy of the raw JSON, and write the data licence into the README. If the archive can be rewritten, keep your own immutable copy.
2. **Decide coverage before heavy labelling.** Statuspage-based providers share an incidents API, so extending to more providers and years (step 6 of the old plan) should come first. Target at least 3 years and 20+ companies.
3. **Keep AWS and Google Cloud in** the dataset even though they are small. Report them descriptively, not in the ranked comparison, and say why (survivorship and size, not convenience).
4. **Per-company alias table.** For example: GitHub ↔ Microsoft/Azure (parent), Claude/Anthropic, OpenAI/ChatGPT/API, Atlassian ↔ Jira/Bitbucket/Statuspage/Trello, Slack ↔ Salesforce. Each row records self-names and “ambiguous owner” names.
5. **Snapshot hygiene:** log counts at each filter step (raw → deduplicated → unplanned → analysable) and publish the funnel.

### 5.3 Preprocessing and unit of analysis

- Strip HTML and markdown, normalise Unicode and whitespace, keep URLs as a `<URL>` token (a postmortem link is a signal, see 5.4), keep emoji out of the model input.
- Keep **per-update structure**: update text, status, timestamp (convert all to UTC), and position index. Do not only concatenate.
- Sentence segmentation must not split on timestamps (“14:05 UTC.”), version numbers, abbreviations or bullet lists. Use a rule-augmented segmenter and spot-check 100 incidents.
- Detect language. Keep non-English incidents out of the main analysis and report their count.
- Hash normalised text to find exact and near-duplicates (MinHash or cosine > 0.95 within the same company and time window). Keep one representative and count the rest as “templated”.

### 5.4 Edge-case catalogue and the rule for each

**A. Data edge cases**

| Case | Decision |
| --- | --- |
| Scheduled maintenance | Exclude from disclosure analysis, keep in a separate table |
| Templated per-datacentre entries (Cloudflare) | Collapse near-duplicates; report both raw and collapsed |
| Single-update incidents | Keep, but flag; analyse disclosure with and without them |
| Incident reopened or split across entries | Merge by linked ID or title and time window; log merges |
| Updates edited after publication | Use the final text, flag if timestamps indicate edits |
| Empty, truncated or non-text updates | Drop the update, keep the incident if any text remains |
| Multi-component incidents (several services) | One incident; record the component count as a covariate |
| Missing severity or timestamps | Impute “unknown”; never drop silently |
| Shared upstream event hitting many companies at once | Mark as a common-cause cluster; exclude clusters from independence-based tests or cluster the standard errors |
| Company renamed, acquired or merged | Use the owner at the incident date; keep the alias table versioned |
| Postmortem link inside an update | Set `postmortem_linked = true`; cause may be deferred |

**B. Label edge cases**

| Case | Decision |
| --- | --- |
| Cause only in the title | Counts as stated |
| Cause revised across updates | Label the **final** cause; record `cause_revised = true` and the first cause |
| Hedged cause (“we believe”, “possibly”) | Stated, epistemic = hedged; analyse separately |
| Negated cause (“not caused by a security incident”) | Not a cause statement; may become a “ruled-out” flag |
| Denial of an outside party (“not an upstream issue”) | Not external; does not make it internal either |
| Multiple causes | Primary cause = the one called “root cause” or the earliest; others tagged as contributing |
| Trigger vs contributing factor | Locus is of the root cause; mixed when the text assigns both explicitly |
| Passive voice without an agent (“a configuration change was made”) | Internal if the actor is plausibly Self; else unclear. Guide lists signs |
| Remediation-only text (“rolled back”, “restarted”) | Implied cause, not a stated one: label N, flag `implied_internal = true` |
| “Increased load”, “high demand” | Cause stated; locus unclear unless customer or Self is named; sub-tag capacity |
| Customer-caused (“a customer’s misconfiguration”) | External, sub-tag customer |
| Attack (DDoS, intrusion) | External, sub-tag attack |
| Power, fire, fibre cut, weather | External, sub-tag environment |
| Cloud host (CircleCI on AWS) | External, sub-tag infrastructure provider; never Self unless the company owns it |
| Parent or sibling (GitHub → Azure) | External, sub-tag affiliate; report with and without affiliates |
| Open-source dependency | External, sub-tag dependency |
| Bug in a vendor library | Mixed |
| Planned change gone wrong | Internal |
| “Root cause will be shared in a postmortem” | Not stated; flag `deferred_to_postmortem` |
| Self-resolved or transient (“intermittent, resolved”) | N; flag `transient` |
| Cause appears in a later update after “identified but unstated” | Stated; record time-to-cause |
| Cause spans two sentences (“We found the issue. It was an expired certificate.”) | Cause statement is the pair; coreference to the nearest preceding sentence |
| Writer’s own name in an external cue (“GitHub’s API”, written by CircleCI) | Not self; external cue stays |
| Possessive or product name of Self (“our Bitbucket integration” written by Atlassian) | Self, via the alias table |

**C. Annotation edge cases**

| Case | Decision |
| --- | --- |
| Annotator sees rule output (anchoring) | Annotators never see predictions or LLM pre-labels for gold sets |
| Company name biases the label | Annotate with the company name visible, but evaluate models with the name masked as well |
| Annotator drift or fatigue | Batches of at most 40, re-label a 10% repeat sample for intra-annotator agreement |
| Rule-writer also labels the test set | Test set is double-labelled and adjudicated, and the rule-writer does not read test errors until the freeze |
| Kappa paradox from skewed N | Report prevalence-adjusted measures (section 5.6) |
| Disagreement with no resolution | Third adjudicator; keep both original labels in the data |

**D. Modelling edge cases**

| Case | Decision |
| --- | --- |
| Incidents over 512 tokens | Sentence-level model, then aggregation |
| Templated text leaking across splits | Grouped splits by incident and by template cluster |
| Company token leaks the label (Stripe → external) | Masked-company ablation |
| Temporal leakage | Time-based split as one of the evaluations |
| Class imbalance, tiny U class | Class weights, macro-F1, merge U into a documented “unclear” with a minimum of 25 examples, or report as not modelled |
| Cross-sentence cause | Context window of ±1 sentence |
| Aggregation rule | Disclosed = any cause sentence; locus = highest-confidence cause sentence, mixed if both loci exceed a threshold; specificity = max over cause sentences and also report “first” and “final” |
| Annotator-model circularity | Keep LLM pre-labelling out of gold sets (it may be used for sampling only) |
| Calibration and abstention | Report calibration (ECE); let models return “uncertain” for human review |

**E. Statistical edge cases**

| Case | Decision |
| --- | --- |
| Boundary proportions (0/n, n/n) | Wilson or Clopper-Pearson intervals |
| Small companies | Partial pooling (mixed model) or exclusion from rankings |
| Zero cells in company-pair tests | Fisher’s exact with Holm correction |
| Confounding (severity, length, updates) | Regression with covariates, plus stratified tables |
| Simpson’s paradox across years | Report year-stratified results next to the pooled ones |
| Non-independence | Cluster-robust errors by company and by common-cause cluster |

### 5.5 Label schema v2

Each incident gets: `planned` (bool), `cause_stated` (bool), `claims_known_unstated` (bool), `epistemic` (confirmed/hedged/none), `locus` (internal/external/unclear/mixed/none), `external_subtype` (vendor/customer/attack/environment/infrastructure/affiliate/dependency), `specificity` (0–3), `cause_span` (sentence IDs), plus the flags from 5.4 (`implied_internal`, `deferred_to_postmortem`, `postmortem_linked`, `cause_revised`, `transient`).

Every label rule in the guide has two worked examples and one counter-example drawn from real incidents.

### 5.6 Annotation protocol

1. **Pilot:** 30 incidents labelled by both annotators with discussion. Revise the guide to v2.
2. **Measured agreement set:** 160 incidents, independent labelling, no discussion until done. Add a stratified top-up so there are at least 60 cause-bearing incidents and at least 15 per locus class.
3. **Metrics:** Cohen’s kappa, Gwet’s AC1 (robust to skewed prevalence), per-class agreement, Krippendorff’s alpha, and weighted kappa for ordinal specificity. Target kappa ≥ 0.7 for disclosure and locus, and report specificity honestly even if lower.
4. **Adjudication** of disagreements by a third person, with both original labels retained.
5. **Main labelling set:** about 400 further incidents. Sample with stratification: all rule hits, “identified” updates and titles with causal phrases are over-sampled, with sampling weights recorded so prevalence can be re-weighted later.
6. **Span annotation** (the cause sentences) is done in the same pass, to feed step 5 of the pipeline.
7. **Locked test set:** at least 100 incidents, at least 25–30 per minor class, double-labelled and adjudicated, stored as a hashed file and untouched until the final run.

### 5.7 Rule classifier v2

Sentence-level processing; causal-frame requirement; negation and hedge scope (a fixed window of tokens); remediation cues down-weighted; self-reference filter driven by the alias table; maintenance excluded. Tune only on the dev set. Log every rule that fires, so errors are auditable. Evaluate on the fresh locked set once.

### 5.8 Models and baselines

**Pipeline:** sentence → is it a cause sentence? → locus on cause sentences → specificity on cause sentences → aggregate to incident.

| Baseline | Purpose |
| --- | --- |
| Majority class, “any cue present” | Floor |
| Rules v1 and v2 | Handwritten baseline |
| TF-IDF + logistic regression | Learned shallow baseline |
| Frozen sentence embeddings + LR, SetFit | Few-shot learned baseline |
| DistilBERT, RoBERTa, DeBERTa-v3-base (fine-tuned) | Main models, Colab-feasible |
| Zero-/few-shot LLM prompt | The baseline reviewers will ask for. Human labels remain gold |
| Feature baseline for specificity (mean IDF, entity count, generic-noun list, length) | Interpretable comparison, in the spirit of Louis & Nenkova (2011) and Li & Nenkova (2015) |

Specificity is trained with an ordinal loss (or classification plus ordinal metrics). Use class weights. Fix seeds and report at least 5 seeds.

### 5.9 Evaluation design

- **Splits:** repeated grouped cross-validation on the dev data (group = incident and template cluster), leave-one-company-out, and a time-based split. Final numbers come from the locked test set only.
- **Metrics:** per-class precision, recall and F1, macro-F1, confusion matrices, calibration, and mean ± sd over seeds.
- **Significance:** McNemar’s test or a paired bootstrap on the same test items.
- **Ablations:** company name masked; title-only vs full text; with and without the causal-frame filter; sentence-level vs incident-level input.
- **Error analysis:** a taxonomy of the remaining errors, with 30 hand-inspected examples per model.

### 5.10 Valid prevalence estimates

Final claims are proportions (disclosure rate, share of external blame), not accuracy. A classifier with one-directional error gives biased proportions. Use (a) **adjusted classify-and-count** with the confusion matrix from the locked set, and (b) **prediction-powered inference** (Angelopoulos et al. 2023) combining the gold sample with model output for valid CIs. Report raw, corrected and gold-only estimates side by side. Re-weight the stratified labelled set to the full population using the recorded sampling weights.

### 5.11 Company comparison

- Wilson CIs on every bar; hide or flag companies with fewer than 30 incidents.
- Logistic regression (or a mixed model with company random effects) for disclosure, with severity, duration, number of updates, component count, year and the common-cause flag.
- Pairwise Fisher’s exact tests with Holm correction, and effect sizes (odds ratios with CIs).
- Separate results with and without affiliate-blame, and with and without templated entries.
- Do not call any company “dishonest”. Describe wording only.

### 5.12 Postmortem cross-check

Sample about 30 incidents each from GitHub, Cloudflare and Stripe where the status page gives no cause. Find the later postmortem (blog or linked page), record whether the cause appears and how long it took. Output: the share of status-page silence that is later explained, which tells readers how far non-disclosure means non-explanation. Annotate postmortem causes with the same schema so specificity can be compared.

### 5.13 Time-to-cause and “identified but unstated”

For each incident with a cause, compute minutes and number of updates until the cause first appears, and the status at that point. For the 91 “claims known” incidents, check whether a cause ever follows, and gold-check at least 40 of them for the flag itself.

### 5.14 Demo

A small web app: paste an update, see the locus, specificity and highlighted cause sentence, plus flags (“identified, cause not stated”, “vague”). Test on 20 unseen updates written by team members, including adversarial cases from the edge-case catalogue (negation, hedging, passive voice, mixed cause).

### 5.15 Threats to validity and ethics

- **Construct:** we measure wording, not truth. **Internal:** single-team labels, shared conventions. **External:** only public status pages; Statuspage-heavy sample; period skewed to 2026.
- Publishing named-company scores: use neutral language, include the limitations next to every chart, offer a right-of-reply note, and check each source’s terms of use.
- Release: code, labels and the label guide with a commit hash, a data licence and a short datasheet describing collection, filtering and known gaps.

## 6. Split of work: A and B

**Principles.** (1) Both annotate the agreement set independently, which is the only way to get kappa. (2) Whoever builds a system does not tune on the locked test set. (3) Each person owns specific files and writes the corresponding report sections. (4) Weekly 30-minute sync with a written checklist.

### 6.1 Ownership

| Area | A | B |
| --- | --- | --- |
| Data and infrastructure | Data pull, freeze, dedupe, maintenance filter, alias table, funnel log, repo and README | Review of data-quality checks, spot-checks of 100 incidents |
| Label guide | Co-author | **Lead**: label schema v2, decision rules, examples |
| Annotation | Labels all 30 pilot and 160 agreement incidents, then about 200 of the 400 | Labels all 30 pilot and 160 agreement incidents, then about 200 of the 400 |
| Rule classifier | **Lead**: rules v2, audit log, error analysis | Reviews rules for leaks, tries to break them with adversarial cases |
| Learned models | Embeddings + LR, SetFit, feature baseline for specificity | **Lead**: TF-IDF + LR, DistilBERT/RoBERTa/DeBERTa, cause-sentence extraction, specificity model |
| LLM baseline | Prompt design and run | Evaluation of the LLM output against gold |
| Evaluation | Split design, statistical tests, prevalence correction, calibration | Metrics code, ablations, error taxonomy |
| Company analysis | **Lead**: regression, Wilson CIs, Fisher, common-cause clusters | Charts, time-to-cause, year-stratified analysis |
| Postmortem study | Cloudflare and Stripe (15 each) | GitHub (30) and annotation of the postmortem causes |
| Demo | Backend (inference API) | Frontend and adversarial test inputs |
| Write-up | Sections: data, rules, statistics, limitations | Sections: label scheme, annotation, models, demo |
| Third person (adjudicator) | Suggested: supervisor or a classmate for adjudication of disagreements and the locked test set |  |

### 6.2 Timeline (10 weeks; compress or stretch as needed)

| Week | A | B | Checkpoint |
| --- | --- | --- | --- |
| 1 | Data freeze, alias table, dedupe, maintenance filter | Draft label schema v2 and guide | Funnel table; guide v1 |
| 2 | Pilot labelling (30); review rule gaps | Pilot labelling (30); revise guide to v2 | Guide v2 frozen |
| 3 | Label 160 independently | Label 160 independently | Both finished before any discussion |
| 4 | Compute agreement; adjudicate with third person | Same | Kappa, AC1, alpha table |
| 5 | Rules v2 on dev set; start 200 labels | Start 200 labels; TF-IDF baseline | Dev scores logged |
| 6 | Embedding/SetFit baselines; LLM baseline | Fine-tune BERT-family cause-sentence and locus models | Baseline table |
| 7 | Lock test set (hashed), run all systems once | Specificity model and ablations | **Test run** (single time) |
| 8 | Prevalence correction, company regression | Time-to-cause, postmortem annotation | Corrected figures |
| 9 | Postmortem study, statistics write-up | Demo, adversarial testing, charts | Demo works on 20 unseen updates |
| 10 | Final write-up and reproducibility check | Final write-up and README | Submission |

### 6.3 Risks and mitigations

- **Annotation slips:** cut the extra 400 to 250 and keep the 160 agreement set intact. Sentence labels still multiply training data.
- **Low specificity agreement:** collapse the 0–3 scale to specific/vague for models, and report the ordinal kappa as a finding.
- **Too few cause-bearing incidents per class:** extend the data (step 6 of the old plan) before labelling more.
- **Colab limits:** DistilBERT first, with gradient accumulation, and checkpoint each epoch.
- **A or B unavailable:** the owner table lists a reviewer for every area, so nothing depends on one person.

### 6.4 Definition of done

Guide v2 published; kappa ≥ 0.7 on disclosure and locus; locked test set evaluated once; corrected prevalence with CIs; company comparison with covariates; postmortem mini-study; working demo; repo with commit hash and licence; report submitted.

## 7. Related work and title

- Soften “nobody has automatically measured” to “to our knowledge”, backed by a documented literature search.
- The “2016 question, automated” claim overreaches: Gunawi et al. classified root-cause types of major outages from news and postmortems, and 597 major outages vs 749 mostly small incidents is not a like-for-like comparison. Present it as related work.
- Add theory (verify citations): Weiner’s attribution theory, Coombs’s Situational Crisis Communication Theory, Benoit’s image repair theory, Bettman & Weitz (1983) and Staw et al. (1983) on self-serving attribution, the SRE blameless-postmortem literature, hedge detection (CoNLL-2010), sentence specificity (Louis & Nenkova; Li & Nenkova), and causality extraction (Causal News Corpus, FinCausal).
- **Title:** avoid “Not Our Fault” and “BlameShift”, which contradict the claim that outsider-blame is not automatically spin. Recommended: **“We’ve Identified the Issue”: Measuring Cause Disclosure and Responsibility Attribution in Cloud Status-Page Incidents**.

## 8. Small document edits

- Replace “93%” with 92.5% (37/40) and its confidence interval.
- Fix “under 5%” for Cloudflare and the U-class accounting.
- Replace “sent earlier in the chat” with a repository link, commit hash and data licence.
- Add the ethics note on publicly scoring named companies.
- Define “incident” and “cause” once, in one place (section 5.1).
- Replace “2019–2026” with the actual coverage statement (for example, “2019–2026, 94% from 2026”).
