# Project context: "We've Identified the Issue"

> Living handoff for anyone (or any agent) working on this project, including the presentation.
> **Numbers regenerated: 2026-12-03** by `python -m src.evaluation.build_context`. Do not hand-edit the numbers block.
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
8. **Explorer**: an interactive page where you pick your stack and see what each status page usually tells you (`webapp/index.html`; private link https://claude.ai/artifact/6BRPrEQtsnTBgTDChMjCQv, share it from its Share menu).

## Numbers

<!-- numbers:start -->
### Dataset

5,990 incidents collected → 5,951 unplanned and user-impacting → **4,970 analysable** after removing 981 near-duplicate templates. 35 companies, Dec 2023 – Nov 2026. Common-cause days found automatically: 2025-06-12 gcp (4 companies); 2025-10-20 aws (8 companies).

Labels: **910 AI-labelled incidents** (Claude; dev 790 = silver 200 + pilot 30 + agreement 160 + main 400; held-out test 120).
Team spot checks: 13 incidents, 100.0% fully agreed with the AI label.

### RQ1: how often is a cause stated?

| Estimate | Cause stated | 95% CI |
| --- | --- | --- |
| **Labels only, weighted, n = 899 (headline)** | **32.3%** | 29.8–34.9% |
| Best model on all 4,970 incidents (sentence pipeline) | 31.6% | 30.3–32.9% |
| Prediction-powered, corrected on held-out 120 | 33.7% | 28.3–39.8% |

About **two in three incidents never say why**. Excluding GitHub: 23.2%. Claims the cause is known but never states it: 11.1% of all incidents (16.4% of the silent ones).

### RQ2–3: who is responsible, and how specific? (weighted labels)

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

Best: **sentence pipeline (±1 context)**; it beats rules v3 (McNemar p = 0.035); vs DistilBERT p = 0.10, TF-IDF p = 0.06.
Generalisation (TF-IDF on dev): grouped CV κ 0.71, unseen company κ 0.55, later time period κ 0.70. Calibration ECE 0.072.

### Companies (sentence pipeline on all incidents; ranked = ≥30 incidents and three-year history)

| Company | Cause stated | 95% CI | External share of stated | Mean specificity |
| --- | --- | --- | --- | --- |
| snowflake | 158/159 = 99.4% | 96.5–99.9% | 23.4% | 2.19 |
| github | 555/601 = 92.3% | 89.9–94.2% | 21.1% | 2.64 |
| stripe | 95/178 = 53.4% | 46.1–60.6% | 95.8% | 1.87 |
| circleci | 67/230 = 29.1% | 23.6–35.3% | 74.6% | 1.85 |
| linode | 71/267 = 26.6% | 21.6–32.2% | 77.5% | 1.77 |
| render | 55/208 = 26.4% | 20.9–32.8% | 74.6% | 1.73 |
| elastic | 54/216 = 25.0% | 19.7–31.2% | 72.2% | 1.98 |
| coinbase | 41/170 = 24.1% | 18.3–31.1% | 97.6% | 1.68 |
| mongodb | 47/206 = 22.8% | 17.6–29.0% | 76.6% | 1.98 |
| jira | 53/242 = 21.9% | 17.2–27.5% | 30.2% | 2.38 |
| digitalocean | 67/332 = 20.2% | 16.2–24.8% | 68.7% | 1.78 |
| figma | 9/47 = 19.1% | 10.4–32.5% | 77.8% | 1.78 |
| netlify | 40/210 = 19.1% | 14.3–24.9% | 70.0% | 1.77 |
| mailgun | 9/51 = 17.6% | 9.6–30.2% | 66.7% | 1.67 |
| discord | 25/147 = 17.0% | 11.8–23.9% | 68.0% | 1.6 |
| bitbucket | 13/81 = 16.1% | 9.6–25.6% | 46.2% | 2.15 |
| segment | 18/118 = 15.2% | 9.9–22.8% | 83.3% | 1.94 |
| trello | 7/47 = 14.9% | 7.4–27.7% | 57.1% | 2.14 |
| zoom | 35/244 = 14.3% | 10.5–19.3% | 97.1% | 1.34 |
| vercel | 47/331 = 14.2% | 10.8–18.4% | 61.7% | 2.0 |
| newrelic | 8/77 = 10.4% | 5.4–19.2% | 87.5% | 1.75 |
| dropbox | 4/50 = 8.0% | 3.1–18.8% | 100.0% | 1.75 |
| twilio | 8/186 = 4.3% | 2.2–8.3% | 75.0% | 2.25 |
| anthropic | 7/188 = 3.7% | 1.8–7.5% | 57.1% | 2.29 |
| reddit | 1/49 = 2.0% | 0.4–10.7% | 100.0% | 2.0 |

Median company 19.1% (range 2.0%–99.4%). 98 of 300 company pairs differ after Holm correction.

### Drivers and timing

- Updates: 1: 28.1%, 2-3: 24.0%, 4-6: 34.1%, 7+: 57.0%. Impact: none: 25.3%, minor: 32.6%, major: 31.7%, critical: 47.7%.
- Year, excluding GitHub: 2024: 20.8%, 2025: 24.5%, 2026: 24.3%.
- Updates edited ≥1 h after posting: cause stated in 78.3% vs 23.0%. With company fixed effects the odds ratio is 2.09 [1.103–3.959], p = 0.0238. Longer incidents also state causes more (OR 1.112 per log-minute).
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
- The sentence pipeline over-calls "mixed" on the full population (≈10% vs 0.4% in labels); use the weighted label shares for who-and-how-specific claims.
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
| Results explorer web app | Done (`webapp/index.html`, rebuild with `python -m src.webapp.build`) |
| Labelling the remaining ~4,000 incidents | In progress (last step; optional) |
| Data licence and right-of-reply decisions | To decide (`docs/datasheet.md`) |

## Where things are

`data/raw/` snapshots (not on GitHub) · `data/processed/` dataset (incident text not on GitHub) · `data/labels/` labels · `results/` every number · `results/figures/` charts · `src/` code · `docs/` guide, related work, datasheet, report.

## Maintaining this file

After changing data, labels or models: rerun `python -m src.evaluation.final_eval`, `python -m src.evaluation.charts`, `python -m src.evaluation.build_context`, then update the hand-written sections.
