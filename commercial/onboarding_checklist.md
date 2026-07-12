# 30-Day Customer Onboarding Checklist

**Document ID:** ONBOARD-0201-001
**Version:** 1.0
**Platform:** Synthera Discovery OS v2
**Target:** Mid-Size Biotech, 50-500 employees
**Goal:** Customer is operational on Synthera within 30 days of contract signature

---

## Pre-Kickoff (Before Day 1)

These must be completed BEFORE the kickoff meeting. If not done, delay kickoff.

- [ ] **Contract signed** — Pilot agreement, $50K invoiced, NDA executed
- [ ] **Executive sponsor confirmed** — CSO or VP R&D, with written commitment to pilot participation
- [ ] **Internal champion identified** — Named individual with ≥50% time allocation to pilot
- [ ] **Data access approved** — IT / legal has approved data sharing scope per pilot agreement
- [ ] **SSO configuration collected** — Identity provider type (Okta, Azure AD, Google Workspace), metadata URL
- [ ] **Kickoff scheduled** — 2-hour session with executive sponsor, champion, data lead, science lead

---

## Week 1: Provisioning & Data (Days 1-5)

### Day 1 — Kickoff

- [ ] Kickoff meeting completed (2 hours)
  - [ ] Scope alignment: pipeline programs, repurposing candidates, success criteria
  - [ ] Data inventory walkthrough: what exists, what's missing, format, completeness
  - [ ] Roles assigned: who does what during pilot
  - [ ] Communication plan: Slack channel, weekly call time, escalation path
  - [ ] Kickoff minutes distributed within 24 hours

### Day 2-3 — Platform Provisioning

- [ ] Tenant created in Synthera platform
  - [ ] Tenant ID: `cust-XXXXXX`
  - [ ] Tenant name: Customer legal entity name
  - [ ] Data residency region configured
- [ ] RBAC roles provisioned
  - [ ] Admin: 1-2 seats (IT lead + Champion)
  - [ ] Scientist: 5-10 seats (Science team)
  - [ ] Viewer: 3-5 seats (Exec sponsor + observers)
- [ ] SSO integration tested
  - [ ] Test user login from customer domain
  - [ ] Role-to-group mapping verified
  - [ ] Logout / session expiry verified
- [ ] API keys issued (if programmatic access requested)
  - [ ] Scoped to pilot tenant only
  - [ ] Rate limits documented
- [ ] Workspace created for each pipeline program
  - [ ] Named per customer convention
  - [ ] Evidence domains enabled (all 7)
  - [ ] Audit logging confirmed per workspace

### Day 4-5 — Source Integration

- [ ] External sources connected
  - [ ] PubMed / Europe PMC — literature search
  - [ ] ClinicalTrials.gov — trial registry
  - [ ] DrugBank — drug-target data
  - [ ] ChEMBL — bioactivity data
  - [ ] OpenTargets — target-disease associations
  - [ ] FDA FAERS — adverse event data
- [ ] Source health check
  - [ ] Test query per source
  - [ ] Rate limit verification
  - [ ] Freshness timestamp recorded
- [ ] Customer-proprietary source integration (if applicable)
  - [ ] Internal compound database mapped
  - [ ] Internal assay data schema normalized
  - [ ] Proprietary ontology aligned to Synthera evidence model

---

## Week 2: Data Ingestion & Normalization (Days 6-10)

### Day 6-7 — Pipeline Data Intake

- [ ] Customer pipeline compounds ingested
  - [ ] Drug name, SMILES / InChI, current indication, development stage
  - [ ] Known targets, mechanisms, pathways
  - [ ] Prior repurposing attempts (successful and failed)
  - [ ] Internal ADME / toxicity flags
- [ ] Data quality audit
  - [ ] Completeness: % of required fields populated
  - [ ] Consistency: SMILES valid, names canonicalized
  - [ ] Coverage: all pipeline programs represented
  - [ ] Audit report generated → `data_quality_audit.json`
  - [ ] **GATE: If completeness < 60%, escalate to executive sponsor — do not proceed without resolution**

### Day 8-9 — Schema Normalization

- [ ] Customer compound identifiers mapped to standard ontologies
  - [ ] DrugBank ID, ChEMBL ID, PubChem CID resolved
  - [ ] INN / USAN names canonicalized
  - [ ] Unmapped compounds flagged for manual resolution
- [ ] Target identifiers normalized
  - [ ] Gene symbols → HGNC approved
  - [ ] Protein identifiers → UniProt
  - [ ] Pathway identifiers → Reactome / KEGG
- [ ] Indication mapping
  - [ ] Customer indication terms → MeSH / MONDO / ICD-11
  - [ ] Ambiguous mappings flagged
- [ ] Normalization report → `normalization_report.json`

### Day 10 — Mid-Onboarding Gate Review

- [ ] Review meeting (1 hour)
  - [ ] Data quality audit results presented
  - [ ] Missing data gaps catalogued — assign owners and dates
  - [ ] Normalization report reviewed
  - [ ] **GATE: GO / NO-GO on Phase 2**
    - GO: Data quality ≥ 60%, normalization ≥ 80%, customer responsive
    - NO-GO: Critical data missing, customer unresponsive, legal blocker surfaced
    - CONDITIONAL GO: Specified remediation items, 5-day clock

---

## Week 3-4: First Candidates & Workflow Proof (Days 11-20)

### Day 11-14 — First Pipeline Candidates

- [ ] 3-5 pipeline candidates submitted to governed workflow
  - [ ] INTAKE → NORMALIZATION stage
  - [ ] EVIDENCE stage: literature extraction per candidate
  - [ ] DISCOVERY stage: mechanism, serendipity, ethnomedicine, RWE
  - [ ] MECHANISM stage: cross-domain fusion
  - [ ] RANKING stage: portfolio scoring
  - [ ] HUMAN REVIEW gating at each publish boundary
- [ ] First dossiers delivered to customer science team
  - [ ] Confidence scores with component traceability
  - [ ] Contradictions surfaced
  - [ ] Negative evidence preserved and displayed

### Day 15-18 — Customer Science Team Review

- [ ] Science team reviews first dossiers (self-paced)
- [ ] Annotation / discussion threads created for each candidate
- [ ] Initial hypothesis value survey sent (per M003)
- [ ] Feedback collected on:
  - [ ] Evidence quality — anything missing?
  - [ ] Confidence calibration — does the score match intuition?
  - [ ] UX / workflow — friction points?
  - [ ] Missing data — anything they expected but didn't see?

### Day 19-20 — Feedback Incorporation

- [ ] Platform adjustments based on science team feedback
- [ ] Additional data ingested if gaps identified
- [ ] Re-run candidates with updated data
- [ ] **GATE: Customer confirms platform is producing useful output → proceed to Phase 3 (Discovery)**
- [ ] Remaining pipeline candidates queued for Phase 3 processing

---

## Week 5+: Transition to Full Pilot

At Day 21, the customer is considered ONBOARDED. The Pilot Manager transitions from provisioning mode to discovery mode (per pilot workflow Phase 2, Days 15-60).

### Post-Onboarding Health Check (Day 30)

- [ ] 30-day health check meeting
  - [ ] All pipeline candidates running through workflow
  - [ ] Customer engagement ≥ 3x/week (M010)
  - [ ] Response time ≤ 2 days (M009)
  - [ ] Zero governance violations (M004)
  - [ ] Customer NPS-style question: "How likely are you to recommend continuing with Synthera after the pilot?"
  - [ ] Escalations: file if NPS < 7 or engagement < 1x/week

---

## Onboarding Failure Protocol

If onboarding cannot be completed within 30 days:

1. **Pilot Manager files Onboarding Exception Report** within 24 hours of failure identification
2. **Root cause classified:**
   - Customer data quality — customer must remediate; clock pauses
   - Customer responsiveness — executive sponsor notified; 5-day final deadline
   - Platform issue — Synthera engineering escalates; P1 if blocking
   - Legal / compliance blocker — executive-to-executive call required
3. **Options presented to executive sponsor:**
   - Extend onboarding by 14 days with specific remediation
   - Reduce pilot scope (fewer programs, fewer domains)
   - Cancel pilot with partial refund (50% if no data ingested, 0% if data ingested)
   - Convert to paid consulting engagement (time and materials)

---

## Onboarding Completion Certificate

When all gates are met, the Pilot Manager issues an Onboarding Completion Certificate:

```
SYNTHERA ONBOARDING CERTIFICATE
Customer:     [Legal Entity Name]
Tenant ID:    [cust-XXXXXX]
Start Date:   [YYYY-MM-DD]
Complete Date: [YYYY-MM-DD]
Duration:     [N] days (target ≤ 14, max 30)

GATE RESULTS:
  Q1-Q7 Qualification:     PASS
  Data Quality ≥ 60%:      PASS ([XX]%)
  Normalization ≥ 80%:     PASS ([XX]%)
  First Dossiers Delivered: PASS
  Science Team Confirmation: PASS

PILOT PHASE 2 PROCEED: YES

Signed: _____________________  Date: _________
        Pilot Manager, Synthera

Signed: _____________________  Date: _________
        Executive Sponsor, [Customer]
```
