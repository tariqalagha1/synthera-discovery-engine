# Workflow Optimization Plan — MISSION-0203

**Document ID:** OPT-0203-001
**Version:** 1.0
**Platform:** Synthera Discovery OS v2

---

## 1. Optimization Philosophy

Friction is not a bug. Friction is a design signal.

Every place a customer waits, re-enters data, asks a question they shouldn't need to ask, or depends on a human to bridge a gap — that's a design signal. The platform is telling us where it's incomplete.

Optimization does not mean removing governance. Optimization means making the governed path the fast path.

---

## 2. Priority Optimization Matrix

| Priority | Optimization | Stage | Time Saved | Effort | Impact |
|:--------:|-------------|-------|:----------:|:------:|:------:|
| P0 | Automated data ingestion with validation-on-upload | Onboarding | 5-15 days | MEDIUM | **CRITICAL** — removes #1 bottleneck |
| P0 | Human review queue with SLA escalation | Discovery | 3-10 days | LOW | **CRITICAL** — unblocks pipeline |
| P1 | Self-service tenant provisioning | Onboarding | 1-2 days | HIGH | HIGH — removes engineer dependency |
| P1 | Automated GO/NO-GO report generation | Decision | 3-5 days | MEDIUM | HIGH — removes analyst bottleneck |
| P1 | SSO self-service wizard | Onboarding | 1-3 days | MEDIUM | HIGH — first impression |
| P2 | Automated qualification scoring | Acquisition | 2-4 days | LOW | MEDIUM — filters bad prospects |
| P2 | Automated source health monitoring | Onboarding | 0.5-1 day | LOW | MEDIUM — prevents mid-pilot failures |
| P2 | Compound name fuzzy matching | Onboarding | 1-2 days | MEDIUM | MEDIUM — reduces analyst toil |
| P3 | Review meeting auto-agenda | Discovery | 2-5 days | LOW | LOW — coordination improvement |
| P3 | ROI benchmark pre-population | Decision | 1-2 days | LOW | LOW — reduces awkward conversations |
| P3 | Customer engagement monitoring | Decision | 1-3 days | LOW | LOW — early warning system |

---

## 3. P0 Optimizations (Implement Before First Pilot)

### P0.1 — Automated Data Ingestion with Validation-on-Upload

**Current state:** Customer emails CSV/Excel/PDF. Pilot Manager manually validates, finds gaps, emails back. 2-4 cycles. 3-10 day delay. #1 bottleneck.

**Target state:** Customer uploads data to a secure portal. Platform validates on upload: schema check, completeness %, SMILES validity, required fields present. Instant feedback: "78% complete. Missing: 3 mechanism of action fields, 2 SMILES strings. Fix and re-upload." Customer iterates without Pilot Manager involvement.

**Implementation:**
- Build data upload portal in customer workspace (web UI, no CLI for customers)
- JSON schema per data category (compounds, targets, indications, trials)
- Validation rules engine: required fields, format checks, ontology lookups (SMILES → structure validation), completeness scoring
- Instant feedback report: green (≥ 80%), yellow (60-79%), red (< 60%)
- Red uploads: platform rejects. Customer must fix. No Pilot Manager middleman.

**Before:** 3-10 days, 2-4 human cycles
**After:** 1-3 days, 0-1 human cycles
**Platform keep:** Governance remains — data provenance recorded, upload audit logged

### P0.2 — Human Review Queue with SLA Escalation

**Current state:** Dossiers sit in review queue. Customer science team reviews when available. 2-7 day wait, sometimes 14+. Platform cannot force review. #1 discovery bottleneck.

**Target state:** Dossiers enter a visible review queue. Customer sees: "3 dossiers awaiting review. Oldest: 4 days. SLA: 5 business days." Automated reminders at days 3, 5, 7. At day 7, escalation to CSO: "Your team has un-reviewed dossiers blocking pipeline decisions. Please assign a reviewer."

**Implementation:**
- Review queue dashboard in workspace: all pending reviews, age, priority, assignee
- Automated reminders: Day 3 (gentle), Day 5 (direct), Day 7 (escalation to CSO)
- "Force review" button for CSO: re-assign to different reviewer
- Batch review mode: review 5 dossiers in one session with streamlined annotation
- Review SLA: 5 business days per dossier. Tracked in audit log. Breach count visible to CSO.

**Before:** 2-14 day wait, no visibility, no escalation
**After:** ≤ 5 day SLA, automated escalation at day 7
**Governance preserved:** Human review remains mandatory. We're not removing the gate — we're making it visible and time-bound.

---

## 4. P1 Optimizations (Implement After First Pilot)

### P1.1 — Self-Service Tenant Provisioning

**Current state:** Engineer manually creates tenant after contract signature. 1-3 day delay due to scheduling.

**Target state:** Contract signature triggers automated provisioning webhook. Tenant, RBAC roles, workspaces created in < 15 minutes. Customer receives welcome email with login link.

**Implementation:**
- Webhook from contract system → provisioning service
- Templated tenant configuration: default RBAC roles, standard workspace structure, API key generation
- Welcome email automation: SSO setup link, getting started guide, Pilot Manager introduction
- Provisioning audit log: what was created, when, by whom (system)

**Before:** 1-3 days (manual)
**After:** < 1 hour (automated)

### P1.2 — Automated GO/NO-GO Report Generation

**Current state:** Analyst manually constructs executive narratives from structured evidence. 3-5 days. Quality depends on analyst.

**Target state:** Platform generates templated reports from structured evidence. Analyst reviews and adds judgment — not builds from scratch. 1 day.

**Implementation:**
- Report templates per decision type: GO/NO-GO, repurposing opportunity, regulatory pathway
- Template sections: Confidence Summary, Evidence by Domain, Contradictions Flagged, Regulatory Pathway, Competitive Landscape, Recommendation
- Auto-populated from platform state (JSON → narrative mapping)
- Analyst adds: "Analyst Commentary" section — the human judgment layer
- Export: PDF with Synthera branding, customer logo, audit hash

**Before:** 3-5 days (build from scratch)
**After:** 1 day (review + annotate auto-generated report)

### P1.3 — SSO Self-Service Wizard

**Current state:** Customer IT emails SSO config details. Synthera engineer manually configures. 2-5 day back-and-forth.

**Target state:** Customer admin logs in (or receives setup link), enters IdP metadata URL, tests connection. Self-service with validation. < 1 day.

**Implementation:**
- SSO setup page in admin panel: provider selection (Okta, Azure AD, Google Workspace, SAML generic)
- Metadata URL input → auto-parse → test connection button
- Group-to-role mapping UI: "Users in 'scientists' group → Scientist role"
- Test login flow: admin verifies before rolling out to team
- Fallback: "Get help" button if self-service fails → engineer intervenes

**Before:** 2-5 days (manual back-and-forth)
**After:** < 1 day (self-service with validation)

---

## 5. P2 Optimizations (Before Scaling Beyond 5 Customers)

### P2.1 — Automated Qualification Scoring

**Current state:** GTM person evaluates Q1-Q7 from conversation. Subjective.

**Target state:** Intake form scored automatically. Qualification score 0-100. ≥ 70: qualified. 50-69: review. < 50: reject.

**Implementation:**
- Web intake form mapping Q1-Q7 to scored fields
- Automated scoring: budget range, pipeline count, decision authority, data willingness
- Score report with per-gate breakdown
- GTM override: can qualify a 65 if context justifies it (CEO approval for overrides < 70)

### P2.2 — Automated Source Health Monitoring

**Current state:** Engineer manually checks source health during onboarding. Reactive.

**Target state:** Continuous health monitoring dashboard. Source failures alert within 15 minutes. Pre-warmed source connections per tenant.

**Implementation:**
- Health check cron per source: API reachable, rate limits not exceeded, data freshness within threshold
- Dashboard: green/yellow/red per source per tenant
- Alert on RED: engineer + Pilot Manager notified
- Pre-warming: on tenant creation, all 18 sources tested, connections pooled

### P2.3 — Compound Name Fuzzy Matching

**Current state:** Analyst manually maps customer compound names to standard ontologies.

**Target state:** Fuzzy matching algorithm with confidence scoring. Auto-map high confidence (> 90%). Flag ambiguous (< 90%) for analyst.

**Implementation:**
- Fuzzy matching against DrugBank, ChEMBL, PubChem (Levenshtein + synonym thesaurus)
- Confidence score per match
- Auto-map if > 90%
- Analyst review queue for 70-90%
- Manual entry for < 70%
- Synonym thesaurus: common pharma naming conventions (research codes, salt forms, stereoisomers)

---

## 6. P3 Optimizations (Ongoing Improvement)

### P3.1 — Review Meeting Auto-Agenda

Auto-generate meeting agenda from annotation threads: top 3 hypotheses by science team interest, 2 most controversial, 1 highest confidence outlier. Pilot Manager reviews, not builds.

### P3.2 — ROI Benchmark Pre-Population

Pre-populate ROI report with industry benchmarks: "Typical Phase II cost for [indication]: $5M-$15M. Does this align with your experience?" Customer adjusts, doesn't create from scratch.

### P3.3 — Customer Engagement Monitoring

Track: login frequency, review response time, annotation activity. Alert Pilot Manager if engagement drops below threshold for 7 days. Early warning before customer disengages.

---

## 7. Optimization Timeline

```
Month 1 (Before Pilot #1):
  ✅ P0.1 — Data ingestion portal
  ✅ P0.2 — Human review queue

Month 2:
  ✅ P1.1 — Self-service provisioning
  ✅ P1.3 — SSO wizard

Month 3:
  ✅ P1.2 — Auto report generation
  ✅ P2.1 — Qualification scoring

Month 4-6 (Post Pilot #3):
  ✅ P2.2 — Source health monitoring
  ✅ P2.3 — Fuzzy matching
  ✅ P3.1-3.3 — Ongoing improvements
```

---

## 8. Metrics: Before vs. After

| Metric | Before (Current) | After (Optimized) | Improvement |
|--------|:----------------:|:-----------------:|:-----------:|
| Onboarding duration | 14-30 days | 7-14 days | **50% reduction** |
| Data ingestion cycles | 2-4 rounds | 0-1 round | **75% reduction** |
| Time to first dossier | 11-20 days | 5-10 days | **50% reduction** |
| Human review wait | 2-14 days | ≤ 5 days | **65%+ reduction** |
| Total pilot duration (realistic) | 120 days | 85-100 days | **20-30% reduction** |
| Engineer hours per pilot | 30-50 hours | 10-15 hours | **70% reduction** |
| Analyst hours per pilot | 60-80 hours | 30-40 hours | **50% reduction** |
| Customer effort score | HIGH | MEDIUM-LOW | **Subjective improvement** |

---

## 9. What We Do Not Optimize

These are constitutional and will not be changed for speed:

- **Human review gate** — remains mandatory. We optimize visibility and SLA, not removal.
- **Governance pipeline** — all 10 gates remain. We make them fast, not optional.
- **Evidence provenance** — immutable, append-only. No shortcuts.
- **Audit trail** — complete. No batch-skipping for performance.
- **Confidence scoring** — full component traceability. No simplified "fast score."
- **Customer data privacy** — tenant isolation. No shared computation for speed.
