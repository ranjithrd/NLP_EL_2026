# Annotation Guide v2.1: Cloud Outage Cause Disclosure & Attribution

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

Every quoted example is a real sentence from the dataset, shortened with "…" where needed, and comes from an incident **outside every labelling set** (pilot, agreement, main, locked test, silver). Two are boilerplate that other incidents repeat word for word. Label the whole incident: later updates can change the answer.

### 5.1 Disclosure
- **Stated:** "We experienced a brief disruption … due to a configuration change." (Figma) → `cause_stated: true`, internal, specificity 2 or lower as below.
- **Stated, two sentences:** "We found the issue. It was …" The pair counts as one cause span.
- **Not stated:** "The issue has been identified and a fix is being implemented." → `cause_stated: false`.
- **Not stated (effect, not cause):** "We identified an issue causing delays" names an effect of an unnamed issue → false.
- **Not stated (symptom):** "due to authentication failures" or "due to a delay in certificate issuance" restates the symptom → false, unless a reason is added.

### 5.2 Locus
- **Internal, specificity 1:** "due to a configuration change" (Figma). Category only.
- **Internal, specificity 2:** "The issue was due to a misconfigured load balancer configuration that was applied." (Anthropic). Named component, no trigger beyond it.
- **Internal, specificity 3:** "A scheduled workload drove high utilization on the primary host of a critical datastore, saturating the connection pool." (GitHub). Trigger plus mechanism.
- **External, infrastructure:** "…a brief disruption due to an underlying AWS issue." (Figma) → specificity 2.
- **External, vendor:** an unnamed "upstream provider" or "third-party provider" → specificity 1. Named party → 2.
- **External, affiliate:** GitHub or npm naming Azure or Microsoft; Slack naming Salesforce.
- **External, attack:** "Our infrastructure provider is reporting they are experiencing a DDoS attack…" (CircleCI) → subtype `attack` (the event), note the provider in the comment.
- **External, customer:** "This was caused by a single customer who had created a network of hundreds of orchestrated accounts…" (GitHub) → specificity 3.
- **External, environment:** "The datacenter … has experienced a power failure, which subsequently caused a cooling failure." (Google Cloud). A provider's own data centre is still its own power event: use `environment`.
- **Mixed:** "…an automated DNS management tool … erroneously deleting a DNS record … after its upstream data source intermittently failed…" (GitHub). Both parts are named as causes.
- **Counter-example, not mixed:** "due to increased load on a database from a non-performant query" (GitHub) → internal; the query is their own.
- **Unclear:** "due to increased usage" with nobody named.

### 5.3 Claims known, unstated
- **Yes:** "We have identified the root cause and are working on solutions for each product." (Jira), with no cause anywhere else.
- **Yes:** "…have identified the root cause of the increased errors and have mitigated the problem." (Bitbucket).
- **No:** "The issue has been identified." The word *cause* is missing.
- **No:** "We are investigating the root cause." It is not claimed as known.

### 5.4 Negation, hedging, remediation, deferral
- **Negated:** "The outage is not caused by a cyberattack…" (Dropbox) → not a cause.
- **Negated with a cause:** "…caused by an internal network issue within Airtel and was not related to DigitalOcean network." → stated, external vendor.
- **Hedged:** "…a recent configuration update that is the likely cause of the inter-zone network disruption." (Google Cloud) → stated, `hedged`.
- **"Preliminary root cause: …"** (Snowflake) → stated, `hedged`.
- **Remediation only:** "…was immediately identified by our monitoring systems and rolled back." (Jira) → false, `implied_internal`.
- **Remediation plus cause:** "This was caused by a rollout of our inference stack, which we have since rolled back." (Anthropic) → stated, internal.
- **Deferred:** "A detailed root cause analysis will be shared as soon as it is available." (GitHub) → `deferred_to_postmortem`, false unless stated elsewhere.
- **Same cause as another incident, link only** → false, with a note. The reader cannot see the cause here.

### 5.5 Closed questions from the silver pass
| Case | Rule |
| --- | --- |
| "We are working with our carrier partner" | Not a cause. Working with a party does not assert its fault |
| "Issue is external to us" | Stated, external, specificity 1 (2 if the party is named) |
| Payment method or carrier named only as the affected thing | Not a cause by itself |
| "A partner has identified the cause" | `claims_known_unstated`, unless the partner is said to be the cause |
| "Isolated to a single partition" | Location, not cause → false |
| Third-party scheduled maintenance or network upgrade | Stated, external; flag `planned or not an incident` only if there was no unplanned impact |
| Postmortem text | Not shown in the tool. Label the live page only |
