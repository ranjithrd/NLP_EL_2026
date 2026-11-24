# Annotation Guide v2: Cloud Outage Cause Disclosure & Attribution

## 1. Introduction and Objectives
This guide defines the annotation protocol for cloud status-page incidents. We measure three distinct dimensions of incident communication:
1. **Disclosure:** Was the cause of the incident stated to the public?
2. **Locus of Responsibility:** Who/what is held responsible (Internal, External, Mixed, or Unclear)?
3. **Technical Specificity:** How informative is the stated cause (0 to 3)?

We explicitly do **not** judge whether a company is telling the objective truth or acting in good faith; we measure the **linguistic assertions** presented on public status updates.

---

## 2. Multi-Dimensional Label Schema

Each incident (and its constituent causal sentences) is annotated with the following schema:

| Field | Type | Values | Description |
|---|---|---|---|
| `cause_stated` | boolean | `true`, `false` | An explicit assertion answering *why* the disruption occurred. |
| `claims_known_unstated`| boolean | `true`, `false` | Explicit claim that the root cause is known, with no explanation given. |
| `epistemic` | enum | `confirmed`, `hedged`, `none` | Confidence of the cause assertion (`hedged` = "we believe", "possibly"). |
| `locus` | enum | `internal`, `external`, `unclear`, `mixed`, `none` | Attribution of the primary root cause. |
| `external_subtype` | enum | `vendor`, `customer`, `attack`, `environment`, `infrastructure`, `affiliate`, `dependency`, `none` | Sub-categorization for external attribution. |
| `specificity` | integer | `0`, `1`, `2`, `3` | Informational granularity of the explanation. |
| `implied_internal` | boolean | `true`, `false` | Remediation actions only ("rolled back", "restarted") without an explicit cause. |
| `deferred_to_postmortem`| boolean | `true`, `false` | Status update explicitly states details will appear in a later postmortem. |
| `cause_revised` | boolean | `true`, `false` | The stated cause was retracted or altered in later updates. |

---

## 3. Dimension Definitions and Decision Rules

### 3.1 Disclosure (`cause_stated`)
- **Definition:** A sentence asserting the mechanical, physical, or human reason *why* an incident occurred.
- **Rule:** Impact descriptions ("Users cannot log in") and progress updates ("We are investigating") are NOT causes. Remediation statements ("We deployed a fix") imply a cause but do not count as an explicit cause (`cause_stated = false`, `implied_internal = true`).

### 3.2 Claims Known, Unstated (`claims_known_unstated`)
- **Definition:** The update explicitly states that the engineering team has identified the cause/root cause, but provides no explanation of what that cause was.
- **Distinction:** Statuspage's boilerplate state "Identified" or phrases like "We have identified the issue" do **NOT** count unless the word *cause* or *root cause* is explicitly invoked (e.g., "The root cause has been identified and a fix is underway").

### 3.3 Specificity Scale (0 to 3)
- **Level 0 (None):** No cause stated (`cause_stated = false`).
- **Level 1 (Category Only):** Broad classification without mechanism or component (e.g., "a network issue", "a database glitch", "an upstream provider problem").
- **Level 2 (Named Component or Entity):** Identifies the specific subsystem, service, or vendor (e.g., "our primary Redis cluster", "a fiber cut in Northern Virginia", "Cloudflare DNS").
- **Level 3 (Mechanism + Trigger):** Discloses both the faulty mechanism and the initiating trigger (e.g., "an unhandled null pointer exception triggered by a schema migration", "an expired SSL certificate on the auth gateway").

### 3.4 Locus of Responsibility
- **Internal:** Caused by the organization's own code, configuration, hardware, or human error.
- **External:** Caused by third parties, customers, malicious actors, or natural phenomena.
  - `affiliate`: Parent or sister corporate entities (e.g., GitHub blaming Azure; Slack blaming Salesforce).
  - `infrastructure`: Cloud hosting providers (e.g., CircleCI blaming AWS EC2).
  - `vendor`: SaaS or external APIs (e.g., auth providers, payment processors).
  - `customer`: Customer misconfigurations, script loops, or API abuse.
  - `attack`: DDoS attacks, credential stuffing, or security exploits.
  - `environment`: Power loss, fiber cuts, weather, or physical facility issues.
- **Mixed:** Both internal and external factors are explicitly named (e.g., "An upstream provider latency spike triggered an unhandled deadlock in our local connection pool").
- **Unclear:** A cause is stated, but the responsible agent is ambiguous (e.g., "Elevated latency was caused by high traffic demand").

---

## 4. Edge-Case Decision Catalog

1. **Remediation as Cause:** Text stating "The issue was resolved after rolling back a deploy" counts as `cause_stated = false`, `implied_internal = true`. (Rollback describes remediation, not the fault).
2. **Passive Voice without Agent:** "A bad configuration change was made" $\rightarrow$ Internal if plausibly Self; Unclear if the actor could be a customer or provider.
3. **Hedged Cause:** "We suspect this is related to a memory leak" $\rightarrow$ `cause_stated = true`, `epistemic = "hedged"`.
4. **Negated Cause:** "This issue was not caused by a cyberattack or security incident" $\rightarrow$ `cause_stated = false`. Denial of external parties does not imply internal fault.
5. **Cause in Title:** If the incident title contains the cause (e.g., "Outage due to primary database failover"), it counts as stated.
6. **Parent/Subsidiary Entities:** Blaming an affiliate (e.g., GitHub citing Microsoft Azure) must be tagged `external` with `external_subtype = "affiliate"`.

---

## 5. Worked Examples and Counter-Examples

### Category 1: Internal Attribution
- **Example 1A (Specificity 3):**
  > *"The elevated error rates were caused by a database lock contention triggered when an automatic index migration ran during peak load."*
  > $\rightarrow$ `cause_stated: true`, `locus: internal`, `specificity: 3`, `epistemic: confirmed`.
- **Example 1B (Specificity 2):**
  > *"Service disruption occurred due to an out-of-memory crash on our primary API caching cluster."*
  > $\rightarrow$ `cause_stated: true`, `locus: internal`, `specificity: 2`, `epistemic: confirmed`.
- **Counter-Example 1C (Remediation / Implied Only):**
  > *"We have rolled back the latest release and error rates have returned to normal."*
  > $\rightarrow$ `cause_stated: false`, `locus: none`, `specificity: 0`, `implied_internal: true`.

### Category 2: External Attribution
- **Example 2A (Affiliate / Infrastructure - Specificity 2):**
  > *"Actions job processing is degraded due to an ongoing outage in Microsoft Azure US-East region."* (Written by GitHub)
  > $\rightarrow$ `cause_stated: true`, `locus: external`, `external_subtype: affiliate`, `specificity: 2`.
- **Example 2B (Environment - Specificity 3):**
  > *"Connectivity dropped due to a physical fiber cut caused by third-party civil construction outside our Frankfurt facility."*
  > $\rightarrow$ `cause_stated: true`, `locus: external`, `external_subtype: environment`, `specificity: 3`.
- **Counter-Example 2C (Denial of External Party):**
  > *"We have confirmed this is not an upstream ISP or DNS provider outage."*
  > $\rightarrow$ `cause_stated: false`, `locus: none`, `specificity: 0` (Ruling out an external cause does not make it internal).

### Category 3: Mixed Attribution
- **Example 3A (External trigger + Internal failure - Specificity 3):**
  > *"A transient timeout from our payment partner triggered a connection pool exhaustion bug in our checkout service."*
  > $\rightarrow$ `cause_stated: true`, `locus: mixed`, `specificity: 3`.
- **Counter-Example 3B (Sequential Unrelated Events):**
  > *"Our third-party SMS vendor experienced delays. Separately, our dashboard UI had a rendering bug."*
  > $\rightarrow$ Multiple incidents/causes. Root cause primary tagged based on primary user impact.

### Category 4: Claims Known, Unstated
- **Example 4A:**
  > *"Our engineers have identified the root cause of the connection timeouts. We are currently implementing a permanent fix."*
  > $\rightarrow$ `cause_stated: false`, `claims_known_unstated: true`, `locus: none`, `specificity: 0`.
- **Counter-Example 4B (Boilerplate "Identified"):**
  > *"Identified - We have identified the issue and are monitoring recovery."*
  > $\rightarrow$ `cause_stated: false`, `claims_known_unstated: false` (Standard Statuspage boilerplate state, does not claim cause disclosure).
