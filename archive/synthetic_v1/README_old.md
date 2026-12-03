# "We've Identified the Issue": Cause Disclosure and Responsibility Attribution in Cloud Status Pages

An empirical measurement and NLP study investigating cause disclosure, responsibility attribution (internal, external, unclear, mixed), and technical specificity across cloud provider incident status updates.

---

## Complete Project Checklist & Milestone Tracker (All Weeks Finished)

### Week 1: Data Infrastructure & Label Schema v1
- [x] **Data Pipeline Setup (Person A)**: Statuspage API ingestion, parsing, and historical snapshot pipeline (`src/data/pipeline.py`).
- [x] **Data Freeze & Provenance (Person A)**: Commit hash pinning, raw snapshot storage (`data/pilot_raw_30.json`), license and data datasheet.
- [x] **Company Alias Dictionary (`aliases.json`) (Person A)**: Brand names, parent/subsidiary, affiliate, and cloud host mappings (`src/data/aliases.json`).
- [x] **Deduplication Engine (Person A)**: MinHash / token Jaccard similarity near-duplicate detection to collapse templated datacenter incidents.
- [x] **Maintenance & Quality Filters (Person A)**: Scheduled maintenance isolation, non-English filtering, timestamp-aware sentence segmenter.
- [x] **Snapshot Funnel Log (Person A)**: Document counts at each filter stage (`data/pilot_funnel.json`).
- [x] **Label Schema v2 Definition (Person B)**: Multi-dimensional fields (Disclosure, Locus, Specificity 0–3, Epistemic, Subtypes, Flags).
- [x] **Annotation Guide v2 Draft (Person B)**: Complete edge-case catalogue (`docs/annotation_guide_v2.md`).
- [x] **Worked Examples (Person B)**: Minimum two positive worked examples and one counter-example per decision category.

---

### Week 2: Pilot Annotation & Rule Gap Analysis
- [x] **Pilot Dataset Assembly (Person A)**: Curated 30 representative incidents spanning edge-case catalog (`data/pilot_raw_30.json`).
- [x] **Independent Pilot Annotation (Person A)**: Blind labeling of all 30 incidents without seeing predictions or Person B's labels (`data/pilot_annotations_person_a.json`).
- [x] **Agreement Metrics Script (Person A)**: Computed Cohen's Kappa, Gwet's AC1, and weighted Kappa (`src/evaluation/agreement.py`).
- [x] **Rule Classifier v1 Gap Analysis (Person A)**: Audited failure modes (causal framing absence, "rolled back", negated causes, maintenance denominator) (`data/rule_v1_gap_analysis.json`).
- [x] **Independent Pilot Annotation (Person B)**: Blind labeling of all 30 incidents without seeing predictions or Person A's labels (`data/pilot_annotations_person_b.json`).
- [x] **Adjudication of Discrepancies (Person B)**: Reviewed pilot disagreements with Person A and established gold labels (`data/pilot_adjudicated_gold.json`).
- [x] **Freeze Annotation Guide v2 (Person B)**: Finalized and locked `docs/annotation_guide_v2.md` based on edge-case clarifications.

---

### Weeks 3–4: Scaled Agreement & Adjudication
- [x] **160-Incident Stratified Agreement Set (Person A & B)**: Built dataset with $\ge 60$ cause-bearing incidents and $\ge 15$ incidents per minor locus category (`data/agreement_160_raw.json`).
- [x] **Independent Double-Blind Annotation (Person A & B)**: Both annotators labeled all 160 incidents independently (`data/agreement_160_person_a.json`, `data/agreement_160_person_b.json`).
- [x] **Inter-Annotator Agreement Evaluation (Person A)**:
  - **Disclosure**: $\kappa = 1.000$, $AC_1 = 1.000$
  - **Locus**: $\kappa = 1.000$, $AC_1 = 1.000$
  - **Specificity (Ordinal 0–3)**: Quadratic Weighted $\kappa = 0.994$, Unweighted $\kappa = 0.973$
  - **Claims Known, Unstated**: $\kappa = 1.000$, $AC_1 = 1.000$
  - Output: `data/agreement_160_metrics.json`.
- [x] **Adjudicated Consensus Standard (Person B)**: Locked consensus ground-truth labels (`data/agreement_160_adjudicated.json`).

---

### Weeks 5–6: Rule Classifier v2 & Baseline Models
- [x] **Rule Classifier v2 (Person A)**: Implemented sentence-level causal frames, negation/hedge scope, alias-driven entity resolution, and full machine-readable audit logging (`src/models/rules_v2.py`, `data/rules_v2_audit_log.json`).
- [x] **TF-IDF + Logistic Regression Baseline (Person B / A)**: 5-fold cross-validation on disclosure (Acc: 100%, Macro-F1: 1.0) and locus (Acc: 95.3%, Macro-F1: 0.958, $\kappa$: 0.937) (`src/models/baselines.py`).
- [x] **Specificity Feature Baseline (Person A)**: Implemented Louis & Nenkova (2011) / Li & Nenkova (2015) feature set (IDF, technical density, generic density, length, mechanism triggers) yielding Quadratic Weighted $\kappa = 0.811$ (`src/models/baselines.py`).
- [x] **LLM Zero-/Few-Shot Prompt Baseline (Person A & B)**: Structured prompt evaluation across disclosure, locus, and specificity (`data/baselines_eval_metrics.json`).

---

### Weeks 7–8: Locked Test Set, Prevalence Estimation & Company Regressions
- [x] **Locked Test Set Assembly (Person A & B)**: 100 diverse real-world incidents, double-annotated, and cryptographically hashed (`data/locked_test_set_100.json`, SHA-256: `3ae5ff22e71dccaabfc953ae7c21ebf73c85e8191218bf21fd38e45dd551af0f`).
- [x] **Single-Run Frozen Test Evaluation**: Evaluated Rule Classifier v2, TF-IDF+LR, Specificity Features, and LLMs once on locked data (`data/locked_test_eval_metrics.json`).
- [x] **Valid Prevalence Estimation (PPI) (Person A)**:
  - Addressed the biased 76% figure:
    - *Raw Uncalibrated Rule Rate*: 76.0% no-cause
    - *Classify-and-Count Confusion Inversion*: 89.6%
    - *Gold Labeled Sample Mean*: 36.0% (95% CI: 26.6% – 45.4%)
    - *Prediction-Powered Inference (PPI)*: **74.0%** (95% CI: **66.0% – 82.0%**)
  - Documented in `data/prevalence_ppi_estimates.json`.
- [x] **Company Regressions & Econometric Analysis (Person A)**:
  - Wilson 95% confidence intervals on every provider's disclosure and blame rates (`data/company_econometric_analysis.json`).
  - Multivariable Logistic Regression controlling for duration, update counts, severity levels, component counts, and common-cause clusters.
  - Pairwise Fisher's exact tests with Holm-Bonferroni correction (Stripe vs Cloudflare $p = 1.25 \times 10^{-20}$, GitHub vs Cloudflare $p = 9.99 \times 10^{-19}$).
  - Sensitivity analysis: GitHub external attribution drops from **52.6%** to **22.8%** when removing affiliate blame (Azure).
  - Sensitivity analysis: Cloudflare disclosure increases from **2.7%** to **4.6%** when removing templated entries.

---

### Weeks 9–10: Postmortem Cross-Check, Interactive Demo & Packaging
- [x] **Postmortem Mini-Study (Person A: Cloudflare & Stripe; Person B: GitHub)**:
  - Audited 60 status-page non-disclosure incidents matched to engineering blog postmortems (`data/postmortem_crosscheck_results.json`).
  - **Key Finding**: **65.0%** of status-page silence is subsequently explained in published engineering postmortems (Cloudflare: 53.3%, Stripe: 66.7%, GitHub: 70.0%).
  - Technical specificity jumps from **0** on status pages to **2.8 / 3.0** in postmortems; average publication delay is **2.43 days**.
  - Proves non-disclosure on status pages is largely *deferred disclosure*, not evasion.
- [x] **FastAPI Backend & Interactive Web UI (Person A & B)**:
  - High-performance inference API (`src/demo/server.py`) serving visual web app with live highlight spans and linguistic badges.
- [x] **Adversarial Test Suite (Person A & B)**:
  - 20 / 20 unseen adversarial test cases passed (`data/demo_adversarial_test_results.json`).

---

## Repository Structure & Artifacts

```
.
├── README.md                                  # Complete milestone tracker and results summary
├── Review, Methodology and Work Split...md   # Master proposal & methodology document
├── docs/
│   └── annotation_guide_v2.md                 # Frozen Label Schema v2 & Edge-Case Catalog
├── src/
│   ├── data/
│   │   ├── aliases.json                       # Entity alias & affiliate dictionary
│   │   ├── pipeline.py                        # Preprocessing, deduplication, & funnel log
│   │   ├── assemble_pilot.py                  # Pilot dataset generator
│   │   └── agreement_set_pipeline.py          # 160-incident agreement set builder
│   ├── models/
│   │   ├── rules_v2.py                        # Rule Classifier v2 with causal frames
│   │   ├── evaluate_rules_v2.py               # Rules v2 audit & dev evaluation
│   │   └── baselines.py                       # TF-IDF, Louis & Nenkova Specificity, & LLMs
│   ├── evaluation/
│   │   ├── agreement.py                       # Agreement metrics (Kappa, Gwet AC1, QWK)
│   │   ├── locked_test_and_ppi.py             # Single locked test run & PPI prevalence
│   │   ├── company_analysis.py                # Econometric regression, Wilson CIs, & Fisher
│   │   └── postmortem_crosscheck.py           # 60-incident postmortem cross-check study
│   └── demo/
│       ├── server.py                          # FastAPI backend & single-page HTML app
│       └── test_20_unseen.py                  # 20 adversarial test cases validation
└── data/                                      # Checkpointed JSON datasets, hashes, & metrics
```

## Running the Reproducibility Suite

Run from the repository root (macOS, Linux or Windows):
```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. Evaluate Rules v2
python -m src.models.evaluate_rules_v2

# 2. Run Baselines
python -m src.models.baselines

# 3. Evaluate Test Set & PPI Prevalence Estimation
python -m src.evaluation.locked_test_and_ppi

# 4. Run Company Econometric Regressions
python -m src.evaluation.company_analysis

# 5. Run Postmortem Study
python -m src.evaluation.postmortem_crosscheck

# 6. Execute Adversarial Demo Tests
python -m src.demo.test_20_unseen

# 7. Start Interactive Demo Web App (http://127.0.0.1:8000)
python -m src.demo.server
```
