# Datasheet and ethics note

## Data
- **What:** incident updates from public status pages of 35 companies; counts and filters in `data/processed/funnel.json`.
- **Collected:** 24 Nov 2026, by `src/data/collect.py` and `collect_other.py`, one request at a time per host with a pause. Snapshot hashes in `data/raw/manifest*.json`. Hosts that refused access were left out.
- **Contains:** titles, update text, timestamps, impact, component names, attached postmortems. No customer data. Text can include public support addresses.
- **Known gaps:** short histories for nine companies; four large histories sampled; only the final wording of edited updates; English only; companies without a public feed are missing (AWS, Azure).
- **Uses:** research on wording. **Not for:** judging honesty, ranking reliability, or predicting outages.

## Rights and terms (needs a person's decision)
- The update text belongs to each company. It was read from public pages. Atlassian's Statuspage terms that we found govern the page owner and do not say whether third parties may collect public pages; terms for each other host were **not** reviewed.
- Until someone confirms the terms, treat `data/raw/` and full texts as **not for redistribution**. Safer release: code, labels, incident IDs and links, plus short quotations.
- Suggested, not adopted: MIT for code and CC BY 4.0 for our own labels and guide. **The team must choose.**

## Ethics
- Wording only. Not stating a cause is often good incident practice, and causes can appear later or elsewhere.
- Company figures carry their limitations beside them, and none is called dishonest or evasive.
- Labels so far come from an LLM; say so wherever a number appears.

## Right of reply (template)
> We are students studying how incident updates describe causes. Our draft describes wording on your public status page between December 2023 and November 2026 as follows: … The labels are [LLM-assisted / human]. We make no claim about accuracy or intent. If something is wrong or lacks context, please tell us by [date] and we will correct it or print your reply.
