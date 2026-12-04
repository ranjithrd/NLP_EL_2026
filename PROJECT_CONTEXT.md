# Project context: "We've Identified the Issue"

> Living handoff for anyone (or any agent) working on this project, including the presentation.
> **Numbers regenerated: 2026-12-04** by `python -m src.evaluation.build_context`. Do not hand-edit the numbers block.
> Full write-up: [docs/report_draft.md](docs/report_draft.md). Charts: `results/figures/`.

## Read this first

- **Labels are AI-generated** (Claude, applying the annotation guide) **and spot-checked by the team.** Say so on every results slide. Do not call them human annotation.
- **Do not use anything in `archive/synthetic_v1/`** (invented data from an earlier version): κ = 1.0, 749 incidents, 74% (PPI), "65% of silence later explained", and "20/20 adversarial tests" are all banned.
- We measure **wording, not honesty**. Never call a company dishonest or evasive; not stating a cause early is often correct incident practice.

## The project in one paragraph

Cloud providers post live updates during outages. From the text alone we measure whether a cause is stated (disclosure), who it is attributed to (internal, external, mixed, unclear), and how specific it is (0 none, 1 category, 2 named component or party, 3 mechanism plus trigger). Data: 4,970 real incidents from 35 public status pages, Dec 2023 – Nov 2026. Title: **"We've Identified the Issue": Measuring Cause Disclosure and Responsibility Attribution in Cloud Status-Page Incidents.**

## Headline messages for slides

1. **About two in three incidents never say why** (cause stated in ~32%, 95% CI ~30–35%).
2. **When a cause is given, it is external about half the time** (vendors, cloud hosts, carriers), and usually names a component rather than a mechanism (level 3 in only about a quarter).
3. **Companies differ enormously**: Snowflake and GitHub state a cause almost always; Twilio, Anthropic, OpenAI and Reddit almost never. The median company states one in five.
4. **"We've identified the root cause" is often all you get**: about one incident in nine claims the cause is known and never says what it is.
5. **Disclosure often arrives late**: incidents whose updates were edited an hour or more after posting state a cause far more often (≈78% vs 23%), mostly retrospective summaries.
6. **Status-page silence is rarely explained elsewhere**: of sampled silent incidents, almost none had a later blog postmortem (Cloudflare 0/27, Stripe 0/21).
7. **Method**: a sentence-level pipeline (find the cause sentence, then classify it) beats rules, TF-IDF, MiniLM, SetFit and fine-tuned DistilBERT on all three questions. Quote the cross-validated figures over all 910 labels: κ 0.77 (disclosure), 0.71 (who), weighted κ 0.74 (specificity). Performance drops on companies the model has not seen.
8. **Web app** (`webapp/`, run `python3 -m http.server 8000 --directory webapp`): `index.html` lets you pick your stack and see what each status page usually tells you. Every figure there comes from the sentence pipeline run over all 4,970 incidents (cause stated 31.6%). Note that the pipeline rates specificity higher than the labels (mechanism and trigger 38.8% against 16.2%) and gives external 40.5% against 45.1%, so quote label figures in the report. `pipeline.html` runs the trained pipeline live in the browser and traces each step on example or typed incidents; its JavaScript matches scikit-learn on 800 of 800 real incidents.

## Numbers

<!-- numbers:start -->
### Dataset

5,990 incidents collected → 5,951 unplanned and user-impacting → **4,970 analysable** after removing 981 near-duplicate templates. 35 companies, Dec 2023 – Nov 2026. Common-cause days found automatically: 2025-06-12 gcp (4 companies); 2025-10-20 aws (8 companies).

Labels: **all 4,970 analysable incidents are AI-labelled** (Claude). 910 of them form the model-building sample (dev 790 = silver 200 + pilot 30 + agreement 160 + main 400; held-out test 120); the other 4,060 were labelled afterwards and are used for population figures and an out-of-sample check.
Team spot checks: 13 incidents, 100.0% fully agreed with the AI label.

### RQ1: how often is a cause stated?

| Estimate | Cause stated | 95% CI |
| --- | --- | --- |
| Weighted sample of 899 labels | 32.3% | 29.8–34.9% |
| **All 4,970 incidents, AI labels (headline)** | **31.8%** | 30.5–33.1% |
| Best model on all incidents (sentence pipeline) | 31.6% | 30.3–32.9% |
| Prediction-powered, corrected on held-out 120 | 33.7% | 28.3–39.8% |

About **two in three incidents never say why**. Excluding GitHub: 23.1%. Claims the cause is known but never states it: 11.1% of all incidents (16.4% of the silent ones).

### RQ2–3: who is responsible, and how specific? (all AI labels)

When a cause is stated: internal 48.9%, external 45.1%, mixed 0.3%, unclear 5.7%. Specificity: level 1 34.4%, level 2 49.5%, level 3 16.2%.
Weighted 910-label sample, for comparison:
When a cause is stated: internal 45.1%, external 50.5%, mixed 0.4%, unclear 4.0%. Specificity: level 1 27.9%, level 2 47.3%, level 3 24.8%. Hedged: 9.9%.
External causes by type (counts): {'infrastructure': 43, 'vendor': 136, 'environment': 4, 'customer': 3, 'dependency': 10, 'affiliate': 3, 'attack': 1}. Mixed and unclear are too rare to model.

### Systems on the held-out 120 (agreement with AI labels)

| System | Cause stated κ [95% CI] | Who κ | How specific QWK |
| --- | --- | --- | --- |
| sentence pipeline (±1 context) | 0.85 [0.75–0.93] | 0.75 | 0.82 |
| sentence pipeline (no context) | 0.82 [0.71–0.91] | – | – |
| DistilBERT fine-tuned | 0.72 [0.60–0.83] | – | – |
| TF-IDF + LR (company masked) | 0.69 [0.56–0.81] | 0.63 | 0.70 |
| rules v4 | 0.69 [0.55–0.81] | 0.66 | 0.69 |
| TF-IDF + LR (company visible) | 0.68 [0.54–0.79] | – | – |
| SetFit (MiniLM) | 0.66 [0.52–0.78] | – | – |
| rules v3 | 0.66 [0.52–0.78] | 0.63 | 0.62 |
| rules v2 (inherited) | 0.64 [0.50–0.77] | 0.42 | 0.42 |
| MiniLM embeddings + LR | 0.54 [0.39–0.70] | – | – |
| any causal word (no frame) | 0.50 [0.35–0.64] | – | – |
| TF-IDF + LR (title only) | 0.44 [0.27–0.58] | – | – |
| majority (no cause) | 0.00 [0.00–0.00] | – | – |

**Cross-validated over all 910 labels (preferred figures):** sentence pipeline κ 0.77 [0.72–0.81] cause stated, κ 0.71 who, weighted κ 0.74 specificity.

**Out-of-sample check on the 4,060 later-labelled incidents** (pipeline trained only on the 910): κ 0.76 [0.73–0.78] cause stated, κ 0.69 who, weighted κ 0.72 specificity; cause rate 28.7% by labels vs 28.4% by the pipeline.

Best: **sentence pipeline (±1 context)**; it beats rules v3 (McNemar p = 0.035); vs DistilBERT p = 0.10, TF-IDF p = 0.06.
Generalisation (TF-IDF on dev): grouped CV κ 0.71, unseen company κ 0.55, later time period κ 0.70. Calibration ECE 0.072.

### Companies (AI labels on every incident; ranked = ≥30 incidents and three-year history)

| Company | Cause stated | 95% CI | External share of stated | Mean specificity |
| --- | --- | --- | --- | --- |
| github | 569/601 = 94.7% | 92.6–96.2% | 19.3% | 2.19 |
| snowflake | 145/159 = 91.2% | 85.8–94.7% | 22.8% | 1.74 |
| stripe | 98/178 = 55.1% | 47.7–62.2% | 99.0% | 1.55 |
| mongodb | 69/206 = 33.5% | 27.4–40.2% | 72.5% | 1.74 |
| circleci | 71/230 = 30.9% | 25.2–37.1% | 57.8% | 1.52 |
| elastic | 57/216 = 26.4% | 21.0–32.6% | 66.7% | 1.81 |
| render | 54/208 = 26.0% | 20.5–32.3% | 66.7% | 1.44 |
| mailgun | 12/51 = 23.5% | 14.0–36.8% | 58.3% | 1.83 |
| linode | 58/267 = 21.7% | 17.2–27.1% | 51.7% | 1.5 |
| figma | 10/47 = 21.3% | 12.0–34.9% | 80.0% | 1.6 |
| segment | 25/118 = 21.2% | 14.8–29.4% | 76.0% | 1.8 |
| coinbase | 35/170 = 20.6% | 15.2–27.3% | 97.1% | 1.51 |
| discord | 30/147 = 20.4% | 14.7–27.6% | 43.3% | 1.5 |
| digitalocean | 62/332 = 18.7% | 14.8–23.2% | 51.6% | 1.55 |
| netlify | 38/210 = 18.1% | 13.5–23.9% | 63.2% | 1.45 |
| bitbucket | 14/81 = 17.3% | 10.6–27.0% | 28.6% | 1.57 |
| jira | 41/242 = 16.9% | 12.7–22.2% | 34.2% | 1.76 |
| vercel | 49/331 = 14.8% | 11.4–19.0% | 69.4% | 1.65 |
| newrelic | 9/77 = 11.7% | 6.3–20.8% | 88.9% | 1.22 |
| zoom | 27/244 = 11.1% | 7.7–15.6% | 96.3% | 1.22 |
| trello | 4/47 = 8.5% | 3.4–19.9% | 50.0% | 1.75 |
| dropbox | 4/50 = 8.0% | 3.1–18.8% | 75.0% | 2.0 |
| twilio | 9/186 = 4.8% | 2.6–8.9% | 66.7% | 1.67 |
| reddit | 2/49 = 4.1% | 1.1–13.7% | 50.0% | 2.0 |
| anthropic | 6/188 = 3.2% | 1.5–6.8% | 16.7% | 1.5 |

Median company 20.4% (range 3.2%–94.7%). 108 of 300 company pairs differ after Holm correction.

### Drivers and timing

- Updates: 1: 28.5%, 2-3: 25.2%, 4-6: 33.7%, 7+: 54.5%. Impact: none: 25.7%, minor: 33.2%, major: 31.7%, critical: 42.7%.
- Year, excluding GitHub: 2024: 19.6%, 2025: 24.2%, 2026: 25.6%.
- Updates edited ≥1 h after posting: cause stated in 78.2% vs 23.2%. With company fixed effects the odds ratio is 1.559 [0.788–3.084], p = 0.2021. Longer incidents also state causes more (OR 1.117 per log-minute).
- Blog postmortems for silent incidents: Cloudflare 0/27, Stripe 0/21, GitHub 1/4. Silence on the status page is rarely explained elsewhere.

<!-- numbers:end -->

## Method facts worth stating

- **Sources:** Statuspage `history.json` + per-incident logs for 26 companies; short public feeds for 9 (Cloudflare latest 50, OpenAI/Supabase/Fly.io/HashiCorp ~3 months, Docker/Plaid latest 25, Slack, Google Cloud). Collected 24 Nov 2026; hashes in `data/raw/manifest*.json`. Twilio 5%, Anthropic 35%, Coinbase 51%, Zoom 59% of eligible incidents sampled by random incident code. Datadog refused automated access.
- **Cleaning:** planned work removed, templates collapsed, postmortem text kept separate from live updates.
- **Samples:** stratified by cause-like wording, disjoint, hash-frozen; sampling weights applied to every population share.
- **Labels:** 910 incidents labelled by Claude with the guide (`docs/annotation_guide_v2.md`, real examples from unsampled incidents). Cause-sentence spans are automatic for 710 of them. Held-out test: 120 incidents never used for tuning.
- **Systems:** rules v2 (inherited), v3, v4; TF-IDF + LR; MiniLM + LR; SetFit; DistilBERT; sentence pipeline (TF-IDF with ±1-sentence context → cause sentence → locus and ordinal specificity → incident).
- **Checks:** McNemar, bootstrap κ intervals, leave-one-company-out, time split, calibration, ablations (title only, company masked, no causal frame, no context), error sheet.

## Limitations to show next to the numbers

- Labels come from one AI annotator; the same model wrote the rules. No human inter-annotator agreement exists. The only human validation is a small spot check (13 incidents, all agreed), too small to bound the error rate tightly.
- Automatic cause spans partly mirror the rules, which may flatter the sentence pipeline.
- All population figures now come from AI labels on every incident, not from the model. The sentence pipeline over-calls "mixed" (≈10% vs 0.3% in labels), so its who-is-responsible shares are not used.
- Every label is AI-generated (Claude); the team spot-checked 13 and agreed with all. Treat agreement figures as agreement with the AI annotator.
- Short histories for nine companies (shown, not ranked). Statuspage-heavy sample. English only. Edited updates show only their final wording.
- Wording is not truth.

## Status

| Work | State |
| --- | --- |
| Data, cleaning, frozen samples | Done |
| Labels (910, AI) | Done |
| Team spot checks of AI labels | Done: 13 random incidents reviewed by A, 13/13 agreed; the team accepted the AI labels. B optional |
| Models and evaluation (all three questions) | Done |
| Population, company, timing, postmortem analyses | Done |
| Charts | Done (`results/figures/`) |
| Report draft | Done (`docs/report_draft.md`); needs your names, course details and a final read |
| Results explorer web app | Done (`webapp/index.html` + `webapp/pipeline.html`; rebuild with `python -m src.evaluation.population_methods`, `python -m src.webapp.export_model`, then `python -m src.webapp.build`) |
| Labelling the remaining 4,060 incidents | Done: all 4,970 AI-labelled; out-of-sample check κ 0.76 |
| Data licence and right-of-reply decisions | To decide (`docs/datasheet.md`) |

## Where things are

`data/raw/` snapshots (not on GitHub) · `data/processed/` dataset (incident text not on GitHub) · `data/labels/` labels · `results/` every number · `results/figures/` charts · `src/` code · `docs/` guide, related work, datasheet, report.

## Maintaining this file

After changing data, labels or models: rerun `python -m src.evaluation.final_eval`, `python -m src.evaluation.charts`, `python -m src.evaluation.build_context`, then update the hand-written sections.
