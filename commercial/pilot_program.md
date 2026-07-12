# Pilot Program Design — MISSION-0201

**Program:** PROGRAM-06 — Commercial Validation
**Document ID:** PILOT-0201-001
**Version:** 1.0
**Date:** 2026-07-10
**Platform:** Synthera Discovery OS v2

---

## 1. Pilot Philosophy

The pilot is not a demo. The pilot is Synthera doing real work for a real customer under real constraints. The customer pays $50K not to "try" the platform — they pay because they have a pipeline decision they cannot answer today and Synthera can answer in 90 days.

A successful pilot produces:
- At least 2 novel therapeutic hypotheses the customer did not already have
- At least 1 GO / NO-GO decision that saves ≥$2M in development cost
- A quantified ROI report that justifies the full subscription

If the pilot cannot produce these, the customer is wrong for Synthera — not the other way around.

---

## 2. Pilot Qualification Criteria

A qualified pilot customer must meet ALL of:

| Gate | Requirement | Rationale |
|:----:|-------------|-----------|
| Q1 | Annual R&D budget ≥ $50M | Pilot won't succeed on a shoestring data budget |
| Q2 | Active pipeline of 3+ programs | Need real candidates to evaluate, not hypotheticals |
| Q3 | At least 1 repurposing-interest drug | Synthera's strongest capability must be exercised |
| Q4 | CSO or VP R&D as executive sponsor | Pilot needs organizational authority to access data |
| Q5 | Internal champion (not consultant) | Someone who stays after the pilot ends |
| Q6 | Willing to share 2 years of internal data | Governance requires provenance — can't work blind |
| Q7 | Decision timeline ≤ 2 weeks to start | If procurement takes 3 months, they're large pharma in disguise |

**Red flags — reject the pilot if:**
- Their only interest is "seeing how AI works"
- They want to evaluate Synthera against a competitive bake-off
- They refuse to share any internal data
- Legal review estimated >30 days
- No single person authorized to say yes

---

## 3. 90-Day Pilot Workflow

### Phase 1: Onboarding (Days 1-14)

| Day | Activity | Owner | Artifact |
|:---:|----------|-------|----------|
| 1 | Kickoff meeting: scope, data inventory, success metrics alignment | Synthera + Customer CSO | `kickoff_minutes.md` |
| 2-3 | Data ingestion: internal pipeline data, compound library, past repurposing attempts | Customer Data Team | `data_inventory.json` |
| 4-5 | Workspace provisioning: tenant, RBAC roles, API keys, SSO | Synthera Engineering | `workspace_config.json` |
| 6-7 | Source integration: PubMed, ClinicalTrials.gov, DrugBank, ChEMBL | Synthera Engineering | `source_registry.json` |
| 8-10 | Internal data normalization: mapping customer schemas to Synthera evidence model | Synthera + Customer | `data_mapping.json` |
| 11-12 | Initial pipeline candidate ingestion: 3-5 existing drug programs → governed workflow | Synthera Platform | `pipeline_candidates.json` |
| 13-14 | Mid-onboarding review: data quality check, missing fields, go/no-go on Phase 2 | Joint | `onboarding_review.md` |

### Phase 2: Discovery (Days 15-60)

| Week | Activity | Owner | Artifact |
|:----:|----------|-------|----------|
| 3 | Run pipeline candidates through full governed workflow: INTAKE → EVIDENCE → DISCOVERY → MECHANISM | Synthera Platform | `candidate_dossiers.json` |
| 4 | Ethnomedicine scan: map pipeline compounds against traditional medicine databases | Synthera Platform | `ethnomedicine_scan.json` |
| 4 | Literature intelligence run: automated evidence extraction across pipeline | Synthera Platform | `literature_evidence.json` |
| 5 | Serendipity detection: mine failed trials, secondary endpoints, off-target signals | Synthera Platform | `serendipity_signals.json` |
| 5 | RWE analysis: off-label utilization, adverse event inversion, population stratification | Synthera Platform | `rwe_signals.json` |
| 6 | Multi-omics integration: genomics, proteomics, transcriptomics for stratification | Synthera Platform | `omics_stratification.json` |
| 6 | Mechanism dossier generation: cross-domain fusion for each candidate | Synthera Platform | `mechanism_dossiers.json` |
| 7 | First review: present top hypotheses with evidence packages to customer science team | Joint | `first_review_minutes.md` |
| 8 | Regulatory pathway analysis for top 3 candidates | Synthera Platform | `regulatory_pathways.json` |
| 8 | Portfolio scoring: confidence + scientific value + risk + development complexity | Synthera Platform | `portfolio_scores.json` |

### Phase 3: Decision Support (Days 61-90)

| Week | Activity | Owner | Artifact |
|:----:|----------|-------|----------|
| 9 | GO/NO-GO recommendation packages: 3-5 pipeline decisions with full evidence chain | Synthera Platform | `decision_dossiers.json` |
| 10 | Novel repurposing hypotheses: 2-3 opportunities the customer had not identified | Synthera Platform | `novel_hypotheses.json` |
| 10 | Competitive landscape scan: who else is working on these targets/indications | Synthera Platform | `competitive_scan.json` |
| 11 | Draft ROI report: quantify pipeline value created + costs avoided | Synthera | `roi_report_draft.json` |
| 11 | Customer review of recommendations + novel hypotheses | Customer Science Team | `customer_review_minutes.md` |
| 12 | Final presentation: ROI, decisions, novel opportunities, conversion proposal | Joint | `final_presentation.md` |
| 12 | Conversion decision | Customer CSO | `conversion_decision.json` |

---

## 4. Success Metrics — Per Hypothesis

| Metric | Threshold | Measurement |
|--------|:---------:|-------------|
| Evidence domains integrated | ≥ 5 domains | Count of domains contributing evidence |
| Contradictions surfaced | ≥ 0 | Mandatory — absence of contradictions is a red flag |
| Negative evidence preserved | All instances | Audit log must contain no deletions |
| Confidence score | 0.40 — 0.85 | Calibrated within validation range |
| Confidence component traceability | 100% | Every score component must have a source |
| Governance gates passed | 10/10 PASS | No warnings, no escalations |
| Human review required | YES | Every hypothesis must route through HumanReviewRouter |
| Time from ingestion to dossier | ≤ 14 days | Clock starts at INTAKE event |

---

## 5. Pilot Success / Failure Criteria

### Pilot PASS (recommended for conversion) — ALL required

- [ ] ≥ 2 novel hypotheses generated that customer did not previously possess
- [ ] ≥ 1 GO / NO-GO decision delivered with quantified cost impact ≥ $2M
- [ ] Customer science team rates ≥ 2 hypotheses as "worth investigating"
- [ ] Customer CSO confirms: "We would not have found this without Synthera"
- [ ] Data ingestion completed within 14 days (customer responsiveness validated)
- [ ] ≤ 0 governance violations across the pilot
- [ ] ROI report quantifies ≥ 5x return on pilot investment ($50K → $250K+ value)

### Pilot FAIL — conversion NOT recommended

- Customer cannot articulate what they learned that they didn't already know
- All recommendations were "interesting but not actionable"
- Customer science team dismisses hypotheses without investigation
- Data quality insufficient to produce any high-confidence signal
- Customer could not provide data within onboarding window
- Governance violations occurred (platform issue, not customer issue)

### Pilot INCONCLUSIVE — extend 30 days with modified scope

- Some signals but none crossed GO/NO-GO threshold
- Data quality issues were resolvable but timeline was too tight
- Customer engaged but scope was too broad/narrow

---

## 6. Pilot Team

| Role | Person | Responsibility |
|------|--------|----------------|
| Executive Sponsor | Customer CSO / VP R&D | Approves scope, data access, conversion decision |
| Scientific Lead | Customer Translational Medicine Head | Domain expertise, hypothesis review |
| Data Lead | Customer Data / Bioinformatics | Data extraction, normalization, mapping |
| Pilot Manager | Synthera | Project management, artifact delivery, timeline |
| Platform Engineer | Synthera | Tenant provisioning, integration, SSO |
| Scientific Analyst | Synthera | Evidence interpretation, dossier review |
| Account Executive | Synthera | Contract, pricing, conversion |

---

## 7. Data Requirements (Minimum)

| Category | Data | Format | Required? |
|----------|------|--------|:---------:|
| Pipeline compounds | Drug name, target, indication, stage | CSV / Excel | REQUIRED |
| Mechanism of action | Known targets, pathways, binding data | Any structured | STRONG PREFERENCE |
| Past repurposing attempts | What was tried, what failed, why | Free text | HIGH VALUE |
| Internal ADME/Tox data | Absorption, toxicity signals | Structured | OPTIONAL |
| Competitive intelligence | Known competitors per program | Free text | OPTIONAL |
| Failed trial data | Protocols, endpoints, results, post-hoc analyses | Any | HIGH VALUE for serendipity |
| Compound library | All shelved/available compounds with structures | SMILES / InChI | HIGH VALUE for repurposing |

**Minimum viable:** Pipeline compounds + known targets. Synthera can pull everything else from public sources.

---

## 8. Pricing & Conversion

| Stage | Price | Duration | Seats |
|-------|------:|:--------:|:-----:|
| Pilot | $50,000 | 90 days | Up to 15 |
| Professional | $250,000/year | Annual | Up to 50 |
| Enterprise | $500,000 - $1,000,000/year | Annual | Unlimited |

**Conversion triggers (any one):**
- Pilot PASS criteria met
- Customer proactively asks about continuing
- Customer references Synthera in an internal document
- Customer asks about additional seats / departments

**Conversion offer:** First-year Professional at $200K (20% pilot discount) with 30-day opt-out.

---

## 9. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|------|:----------:|:------:|------------|
| Customer data quality too low | Medium | High | Data audit during onboarding Phase 1; kill pilot if quality below threshold |
| CSO leaves mid-pilot | Low | High | Executive sponsor backup identified at kickoff |
| All hypotheses rated "not novel" | Low | High | This is a qualification failure — should have been caught at Q1-Q7 gates |
| Pilot team bandwidth insufficient | Medium | Medium | Dedicated Synthera Pilot Manager — not a side responsibility |
| Customer wants to "extend pilot" instead of converting | Medium | Medium | Firm 90-day boundary; auto-convert or auto-close |
| Competitor enters deal during pilot | Low | Low | No exclusivity; if customer finds value they stay |
| Governance violation in platform | Very Low | Critical | All 12 VS missions validated; 209 tests; architecture certified |

---

## 10. Communication Cadence

| Rhythm | Format | Audience |
|--------|--------|----------|
| Daily | Slack channel / brief updates | Pilot working team |
| Weekly | 30-minute status call | Pilot Manager + Customer Data Lead |
| Bi-weekly | Science review — hypotheses + evidence | Customer Science Team + Synthera Scientific Analyst |
| Monthly | Executive summary — progress, risks, early signals | Customer CSO + Executive Sponsor |
| Final | 90-minute presentation — full results + conversion proposal | Customer CSO + entire science leadership |
