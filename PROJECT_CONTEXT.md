# Project context: "We've Identified the Issue"

> Living handoff for anyone (or any agent) working on this project, including the presentation.
> **Numbers regenerated: 2026-11-25** by `python -m src.evaluation.build_context`. Do not hand-edit the numbers block.

## Read this first

- **Do not use anything in `archive/synthetic_v1/`.** It is invented data from an earlier version. Banned figures include κ = 1.0, 749 incidents, 74% (PPI), 89.6%, "65% of silence later explained", "2.43 days", Stripe vs Cloudflare p = 1.25e-20, and "20/20 adversarial tests".
- The old proposal's 76% "no cause" figure and its 749-incident archive are not reproduced here. That archive is not in this repository.
- Present results as **preliminary**. Labels so far come from one LLM reading 200 incidents, not from people. There is no human agreement score yet, so do not claim one.
- We measure **wording, not honesty**. Never call a company dishonest or evasive. Not stating a cause early is often correct incident practice.

## The project in one paragraph

Cloud providers post live updates during outages. We measure, from the text alone, whether a post states a cause (disclosure), who the cause is attributed to (locus: internal, external, mixed, unclear) and how specific it is (0 none, 1 category, 2 named component or party, 3 mechanism plus trigger). RQ1: how often is a cause stated? RQ2: when stated, who is responsible? RQ3: how specific is it, and how does this vary by company, time and number of updates?

Title: **"We've Identified the Issue": Measuring Cause Disclosure and Responsibility Attribution in Cloud Status-Page Incidents.** Course NLP project by two people (A and B). Spec: the "Review, Methodology and Work Split" file in the repo root. Label rules: `docs/annotation_guide_v2.md`.

## Safe headline messages for slides

1. We built a real, reproducible dataset: thousands of incidents, 35 companies, three years, with a published filter funnel.
2. Roughly three in ten incidents state a cause (LLM labels; interval in the block below). Most do not.
3. Companies differ enormously: GitHub and Snowflake state causes in most incidents, the median company in far fewer.
4. Much disclosure happens **after** the incident. GitHub edits nearly all of its incidents later (median edit 101 hours after posting), often adding the root cause. Live silence and eventual silence are different things.
5. "We know the cause" usually is not followed by the cause on the status page.
6. A simple TF-IDF model matches the hand-built rules, and performance drops on companies the model has not seen.
7. Process lesson: the inherited results were unusable, and the first rules-v3 error check found "apologise for any inconvenience this may have caused" being counted as a cause. Spot-checking matters.

## Numbers

<!-- numbers:start -->
### Dataset (real, public status pages)

| Filter step | Incidents |
| --- | --- |
| Collected with full update logs | 5,990 |
| − planned work that reached this step | 24 |
| − non-English | 4 |
| − no user impact described | 11 |
| Unplanned, user-impacting | 5,951 |
| − near-duplicate templates | 981 |
| **Analysable** | **4,970** |

35 companies. By year: 2023: 98, 2024: 1,422, 2025: 1,596, 2026: 1,854 (2023 is December only).
Common-cause days detected automatically: 2025-06-12 gcp (4 companies); 2025-10-20 aws (8 companies).

### RQ1: how often is a cause stated? (PRELIMINARY: LLM labels)

| Estimate | Cause stated | 95% CI |
| --- | --- | --- |
| Labels only, weighted, n = 200 (**use this one**) | **29.3%** | 24.6–34.2% |
| Prediction-powered, held-out half, n = 100 | 32.6% | 26.8–39.0% |
| Adjusted classify-and-count, held-out half | 35.3% | 27.3–47.6% |
| Raw classifier (biased low, do not quote alone) | 23.6% | – |

Claims the cause is known without stating it: 8.1% of incidents (LLM labels, weighted).
Sensitivity (raw classifier): including templates 21.1%; excluding single-update incidents 23.8%; excluding GitHub 16.0%.

### RQ2–3: who is responsible, and how specific? (PRELIMINARY: 89 cause-bearing LLM labels, weighted)

Locus when a cause is stated: internal 51.8%, external 44.0%, mixed 0.0%, unclear 4.2%.
Specificity when a cause is stated: level 1 19.8%, level 2 54.8%, level 3 25.4%. Hedged: 9.4%.
External sub-types (count): {'infrastructure': 10, 'vendor': 22, 'environment': 3, 'customer': 1, 'dependency': 2}.

### Systems on the held-out silver half (n = 100). Agreement with LLM labels, NOT accuracy

| System (disclosure) | Agreement | Macro-F1 | κ |
| --- | --- | --- | --- |
| majority (no cause) | 57.0% | 0.36 | 0.00 |
| any cue word present | 67.0% | 0.66 | 0.38 |
| rules v2 (inherited) | 74.0% | 0.73 | 0.46 |
| rules v3 | 83.0% | 0.82 | 0.64 |
| TF-IDF + LR | 86.0% | 0.85 | 0.71 |
| TF-IDF + LR (company masked) | 87.0% | 0.86 | 0.73 |
| TF-IDF + LR (title only) | 68.0% | 0.68 | 0.35 |
| MiniLM + LR | 75.0% | 0.75 | 0.49 |
| llama3.2:1b zero-shot (local LLM) | 71.0% | 0.66 | 0.36 |

McNemar, rules v3 vs: inherited v2 p = 0.08; TF-IDF p = 0.69. Neither difference is significant at n = 100.
Rules v3 end to end: locus κ = 0.57, specificity QWK = 0.47, claims-known κ = 0.86.
Generalisation, TF-IDF macro-F1: grouped CV 0.77 → leave-one-company-out 0.65. Performance drops on unseen companies.

### Companies (rules-v3 output, uncorrected: undercounts, compare ranks and gaps only)

| Company | Cause stated | Wilson 95% CI | External or mixed, of stated |
| --- | --- | --- | --- |
| github | 473/601 = 78.7% | 75.2–81.8% | 127/473 |
| snowflake | 110/159 = 69.2% | 61.6–75.8% | 35/110 |
| stripe | 65/178 = 36.5% | 29.8–43.8% | 55/65 |
| circleci | 53/230 = 23.0% | 18.1–28.9% | 33/53 |
| figma | 9/47 = 19.1% | 10.4–32.5% | 7/9 |
| render | 39/208 = 18.8% | 14.0–24.6% | 25/39 |
| coinbase | 29/170 = 17.1% | 12.2–23.4% | 13/29 |
| digitalocean | 56/332 = 16.9% | 13.2–21.3% | 29/56 |
| linode | 45/267 = 16.9% | 12.8–21.8% | 23/45 |
| elastic | 35/216 = 16.2% | 11.9–21.7% | 28/35 |
| mongodb | 32/206 = 15.5% | 11.2–21.1% | 22/32 |
| netlify | 31/210 = 14.8% | 10.6–20.2% | 23/31 |
| jira | 32/242 = 13.2% | 9.5–18.1% | 9/32 |
| vercel | 37/331 = 11.2% | 8.2–15.0% | 27/37 |
| segment | 13/118 = 11.0% | 6.6–17.9% | 9/13 |
| newrelic | 7/77 = 9.1% | 4.5–17.6% | 3/7 |
| bitbucket | 6/81 = 7.4% | 3.4–15.2% | 2/6 |
| zoom | 17/244 = 7.0% | 4.4–10.9% | 15/17 |
| discord | 10/147 = 6.8% | 3.7–12.1% | 6/10 |
| trello | 3/47 = 6.4% | 2.2–17.2% | 2/3 |
| reddit | 3/49 = 6.1% | 2.1–16.5% | 2/3 |
| mailgun | 3/51 = 5.9% | 2.0–15.9% | 1/3 |
| dropbox | 2/50 = 4.0% | 1.1–13.5% | 2/2 |
| twilio | 7/186 = 3.8% | 1.8–7.6% | 2/7 |
| anthropic | 5/188 = 2.7% | 1.1–6.1% | 0/5 |

Not ranked (short history or n < 30): cloudflare, docker, flyio, googlecloud, hashicorp, npm, openai, plaid, slack, supabase.
Median company 13.2%. 86 of 300 pairwise differences survive Holm correction.
GitHub external share excluding affiliates (Microsoft/Azure): 121/473 vs 127/473 with. Unnamed providers cannot be resolved.

### Timing, edits and postmortems

- **Update record modified ≥ 1 h after posting: 15.5%** of incidents. Cause stated in 64.1% of edited vs 16.1% of unedited (rules v3). GitHub edits 92.0% of its incidents. This is association: adding company effects makes it non-significant.
- 606 incidents say at some point that the cause is known; only 16.3% of those ever state it on the page (rules v3).
- Of 3,799 incidents silent on cause, 6.5% have a postmortem attached to the status page (median 8.94 days). Highly concentrated: Linode alone is 147 of 246. External blogs were NOT searched.
- Disclosure by number of updates (rules v3): 1: 21.8%, 2-3: 17.0%, 4-6: 24.7%, 7+: 48.0%.
- By year excluding GitHub (rules v3): 2024: 13.2%, 2025: 17.1%, 2026: 17.9%.

### Human annotation progress

| Set | Needed | A | B | Adjudicated |
| --- | --- | --- | --- | --- |
| pilot | 30 | 0 | 0 | 0 |
| agreement | 160 | 0 | 0 | 0 |
| main | 400 | 0 | 0 | 0 |
| locked_test | 120 | 0 | 0 | 0 |
<!-- numbers:end -->

## Method facts worth stating

- **Sources:** Statuspage `history.json` plus per-incident logs for 26 companies (Dec 2023 to 24 Nov 2026); short public feeds for 9 more. Collected 24 Nov 2026, snapshot hashes in `data/raw/manifest*.json`.
- **Sampling of large histories:** Twilio 5%, Anthropic 35%, Coinbase 51%, Zoom 59% of eligible incidents, chosen by random incident code (code order is uncorrelated with date). All others are complete.
- **Planned work** was mostly removed using the index (for example 4,891 Twilio entries) before the funnel's first row.
- **Short histories, shown descriptively only:** Cloudflare (latest 50; its new site exposes no older pages), OpenAI, Supabase, Fly.io, HashiCorp (about three months), Docker, Plaid (latest 25), Slack, Google Cloud. Datadog refused automated access and was left out. AWS and Azure have no comparable feed.
- **Postmortem text is kept separate** from live updates, so the two are measured separately.
- **Samples** are stratified by cause-like wording, disjoint, drawn once and hash-frozen: pilot 30, agreement 160, main 400, locked test 120, silver 200.
- **Rules v3** finds the phrase next to a causal connective, rejects empty ones ("an issue"), and attributes responsibility from that phrase. It was tuned on the dev half of silver plus unlabelled spot-checks.

## Limitations to show next to the numbers

- LLM silver labels: one pass by the same model that wrote rules v3 (Claude), so rules-v3 agreement may be optimistic. 17 labels are marked low confidence.
- Rules v3 was scored on the held-out half at several iterations (agreement 87%, 88%, 83%, 83%). It was frozen at the last, not the best. Dev agreement is 96%, so it overfits dev. The human locked test set is the only clean test.
- Classifier rates undercount (recall below precision). Company rates are uncorrected.
- In a spot-check of 50 non-GitHub predicted causes, about 8 were wrong by eye, before the last rule fixes.
- The regression's common-cause odds ratio is mechanical (naming an upstream is also what makes a cause). Do not present it.
- Time-to-cause medians are near zero because many incidents are posted after the fact. Do not headline them.
- "Edited" comes from the platform's modified timestamp. Only the final wording is available, so we cannot see what was live or how much changed.
- Prevalence describes the collected, de-duplicated incidents. It is not reweighted for the four sampled companies, so Twilio counts for less than its true volume.
- Statuspage-heavy sample; wording is not truth.

## Status

| Work | State |
| --- | --- |
| Data collection, cleaning, funnel, frozen samples | Done on real data |
| Annotation tool, agreement and adjudication scripts | Done, tested |
| Human pilot, agreement, main and locked test labels | **Not started: A and B** |
| Third-person adjudication | **Not started** |
| Rules v3, TF-IDF, MiniLM | Run on silver; rerun on human labels |
| DistilBERT (`src/models/finetune.py`) | Script written but **no result**: too slow on an 8 GB Mac; run on Colab |
| Local LLM zero-shot (`src/models/llm_baseline.py`) | Run: llama3.2:1b, 200 of 200 incidents. A 1B model is a floor, not a fair test of current LLMs |
| RoBERTa, DeBERTa, SetFit, sentence-level cause extraction, learned specificity model | Not done; need human span labels |
| Prevalence correction, company stats, regression, timing, attached postmortems | Done, preliminary |
| External-blog postmortems (Cloudflare, Stripe, GitHub), gold check of "claims known" | Not done |
| Guide examples from real incidents; alias table for the new companies | Not done |
| Demo | Runs on rules v3; 18 of 20 handwritten edge cases (these are presets, not unseen) |
| Right-of-reply note, per-source terms check, data licence, literature search | Not done |
| Final report and slides | Not done |

## Where things are

`data/raw/` snapshots · `data/processed/` dataset, funnel, samples · `data/labels/` labels · `results/` every number · `src/data/` collection and cleaning · `src/annotation/app.py` labelling · `src/models/` systems · `src/evaluation/` statistics · `src/demo/` web demo · `archive/synthetic_v1/` do not use.

## Maintaining this file

After any change to data, labels or models: rerun the affected module, run `python -m src.evaluation.build_context`, then update the hand-written sections (status, limitations, headlines) to match.

| Date | Change |
| --- | --- |
| 2026-11-25 | Local LLM baseline (llama3.2:1b) added. |
| 2026-11-24 | Invented data archived; real dataset collected; silver labels, rules v3, TF-IDF and MiniLM baselines and analyses run. |
