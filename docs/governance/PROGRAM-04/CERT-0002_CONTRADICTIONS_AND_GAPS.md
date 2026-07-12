# CERT-0002 — CONTRADICTION & GAP REPORT

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** CERT-0002  
**Version:** 1.0  
**Status:** DRAFT  
**Produced by:** Chief Systems Architect — Architecture Certification Phase

---

## 1. Contradictions Found

### CONTRA-01: Organizational Hierarchy — Program Director Omission

| | |
|---|---|
| **Severity** | 🟡 MODERATE |
| **Documents** | 00 §"Hermes Organizational Model" vs. 03 §1 "Executive Layer" |
| **Finding** | 00 defines hierarchy as: `Worker Agent → Team Admin → Division Director → Planning Manager → Human Scientific Authority` — **5 levels, no Program Director**. 03 adds a `Program Director Agent` above the Planning Manager, accountable for "mission, scope, budget, and program authorization." |
| **Impact** | The Planning Manager in 00 reports to Human Scientific Authority. In 03, Planning Manager reports to Program Director AND Human Scientific Authority. Dual reporting creates ambiguity about escalation paths. |
| **Resolution required** | Either: (a) Add Program Director to 00's hierarchy chain, or (b) Remove Program Director from 03 and consolidate into Planning Manager. Recommendation: (a) — Program Director is a necessary governance role for portfolio alignment and execution authorization. |

### CONTRA-02: ESCALATE Decision — Not a Lifecycle State

| | |
|---|---|
| **Severity** | 🟢 LOW |
| **Documents** | 00 §"Allowed Decisions" vs. 05 "Allowed Transitions" |
| **Finding** | 00 lists 6 allowed decisions: GO, REVISE, HOLD, KILL, COMPLETE, **ESCALATE**. 05's state transition table shows SCIENTIFIC_REVIEW → GO \| REVISE \| HOLD \| KILL. ESCALATE is not shown as a state transition. 06 "Gate Failure Actions" includes "High-value unresolved conflict → ESCALATE." |
| **Impact** | ESCALATE functions as a routing action (control plane), not a lifecycle state. This is functionally correct but creates ambiguity: where does an escalated candidate reside state-wise? |
| **Resolution required** | Clarify in 05 that ESCALATE is a control-plane routing decision that places the candidate in HOLD state with an escalation flag, not a distinct lifecycle state. |

### CONTRA-03: Artifact Inventory Mismatch — Team Artifacts vs. Contract Artifacts

| | |
|---|---|
| **Severity** | 🟠 HIGH |
| **Documents** | 03 (team-level artifacts) vs. 07 (required artifacts) |
| **Finding** | 03 lists `audit_event.json` and `registry_update.json` as Audit and Registry Team artifacts. 07 lists 16 required artifacts — `audit_event.json` and `registry_update.json` are **not included**. Conversely, 07 lists `intake_hypothesis.json` and `final_evidence_package.json` which have no team owner in 03. |
| **Impact** | The Audit and Registry Team has no defined artifact contract. Their outputs cannot be contract-validated. |
| **Resolution required** | (a) Add `audit_event.json` and `registry_update.json` to 07 with full contract specifications. (b) Add `intake_hypothesis.json` owner (Intake Control Node) and `final_evidence_package.json` owner (Publishing Node) to 03. |

### CONTRA-04: Scientific Domains Count vs. Subgraph Count

| | |
|---|---|
| **Severity** | 🟢 LOW (resolved by architecture) |
| **Documents** | 00 §"Core Scientific Domains" (12 domains) vs. 02 §4 "Scientific Subgraphs" (10 subgraphs) |
| **Finding** | 00 defines 12 domains including Domain 11 "Portfolio Governance Domain" and Domain 12 "Audit and Knowledge Registry Domain." 02 defines 10 scientific subgraphs excluding governance domains. |
| **Impact** | This is architecturally correct — governance domains belong in the control plane, not the data plane. But the naming "Core Scientific Domains" in 00 is misleading for domains 11-12. |
| **Resolution required** | Rename 00 header to "Core Domains" or separate into "Scientific Domains (1-10)" and "Governance Domains (11-12)." |

---

## 2. Missing Contracts & Gaps

### GAP-01: Governance Limits — No Quantified Values ✅ RESOLVED

| | |
|---|---|
| **Severity** | ~~🔴 CRITICAL~~ → **RESOLVED by 15_GOVERNANCE_LIMITS.md (2026-07-10)** |
| **Resolution** | 28 quantified limits across 7 categories: Workflow (6), Revision (4), Evidence (5), Artifact (4), Human Governance (3), Resource (6). All limits include default value, unit, enforcement owner, enforcement layer, override policy, and justification. Violation response matrix maps every limit to deterministic control-plane action. |
| **Artifacts created** | 15_GOVERNANCE_LIMITS.md, 15A_LIMIT_DEPENDENCY_MAP.md, 15B_ENFORCEMENT_OWNERSHIP.md |

### GAP-02: Quality Gate to Lifecycle Stage Mapping ✅ RESOLVED

| | |
|---|---|
| **Severity** | ~~🟠 HIGH~~ → **RESOLVED by 16_GATE_STAGE_MAPPING.md (2026-07-10)** |
| **Resolution** | Complete deterministic mapping of all 12 quality gates to 15 lifecycle stages. Every stage defines: entry gates, exit gates, allowed transitions, mandatory artifacts, failure classes, escalation owner, and human review flag. Routing precedence rules (KILL > ESCALATE > HOLD > REVISE > GO) ensure deterministic single-path resolution. Stage Router implementation pseudo-logic included. |
| **Artifacts created** | 16_GATE_STAGE_MAPPING.md, 16A_TRANSITION_MATRIX.md, 16B_ESCALATION_MATRIX.md |

### GAP-03: API Contracts Incomplete ✅ RESOLVED

| | |
|---|---|
| **Severity** | ~~🟠 HIGH~~ → **RESOLVED by 17_API_CONTRACTS.md (2026-07-10)** |
| **Resolution** | Complete internal control plane API specification covering 10 services: Stage Router, Gate Engine, Policy Engine, Artifact Registry, Evidence Store, Review Queue, Escalation Service, Certification Engine, Audit Service, Notification Service. 30 endpoints fully defined. All request/response schemas documented with validation rules and status codes. OpenAPI 3.1 schema in 17A. 9 event types with producer/consumer contracts, delivery guarantees, ordering rules, idempotency keys, dead-letter handling, and version compatibility matrix in 17B. |
| **Artifacts created** | 17_API_CONTRACTS.md, 17A_OPENAPI_SCHEMA.md, 17B_EVENT_CONTRACTS.md |

### GAP-04: Scientific Engine Adapter Contract Missing ✅ RESOLVED

| | |
|---|---|
| **Severity** | ~~🟠 HIGH~~ → **RESOLVED by 18_ENGINE_ADAPTER_SPEC.md (2026-07-10)** |
| **Resolution** | Complete adapter architecture with: 10-state deterministic lifecycle, input/output normalization contracts, 14-category error translation to 10 failure classes, timeout enforcement per engine, cancellation/rollback protocol, 4-state health model, 10 required telemetry metrics, audit hooks on every method invocation, semver versioning, container isolation security model, capability manifest registration. 11 standard interface methods fully specified (initialize, validate, execute, pause, resume, cancel, rollback, health, metrics, shutdown). Compatibility matrix covers all 10 scientific engines with feature support, versioning, security classification, failure handling, and performance expectations. |
| **Artifacts created** | 18_ENGINE_ADAPTER_SPEC.md, 18A_ADAPTER_INTERFACE_SPEC.md, 18B_ENGINE_COMPATIBILITY_MATRIX.md |

### GAP-05: Hermes Execution Layer Not Architected 🟡

| | |
|---|---|
| **Severity** | 🟡 MODERATE |
| **Documents** | 00, 02, 14 |
| **Finding** | 00 and 14 reference Hermes Agent CLI as the organizational execution layer. 02 lists "Hermes Program Executor" as a service (§3). But there is no architectural specification for: how Hermes team agents map to LangGraph nodes, how Hermes artifacts feed into the state store, how Hermes delegation maps to subgraph execution, how Hermes supervision (Planning Manager) interfaces with the control plane. |
| **Impact** | The bridge between Hermes (organizational execution) and LangGraph (runtime orchestration) is underspecified. Implementation would require architectural decisions during coding. |
| **Resolution required** | Add a "Hermes-LangGraph Integration Layer" section to 02 or create a dedicated integration specification. |

### GAP-06: Checkpoint Manager Underspecified 🟡

| | |
|---|---|
| **Severity** | 🟡 MODERATE |
| **Documents** | 00 §"Control Plane" |
| **Finding** | 00 lists "Checkpoint Manager" as a control plane node. 02 does not list it as a service. No artifact defines checkpoint frequency, retention policy, recovery protocol, or checkpoint schema. |
| **Impact** | Checkpointing is critical for the "resumable workflows" requirement (02 §9). Without specification, recovery behavior is undefined. |
| **Resolution required** | Define checkpoint policy: frequency (per stage? per node?), retention (N checkpoints? time-based?), recovery protocol (resume from last checkpoint? replay?), schema. |

### GAP-07: Evidence Age Limits by Domain — Named but Not Defined 🟡

| | |
|---|---|
| **Severity** | 🟡 MODERATE |
| **Documents** | 00 §"Governance Limits" |
| **Finding** | 00 mandates "maximum acceptable evidence age by domain" but no domain-specific age thresholds exist. Should a literature citation from 1950 carry the same weight as one from 2024? Should traditional medicine evidence (centuries old) have age limits at all? |
| **Impact** | QG-04 (Evidence Diversity) cannot evaluate temporal relevance without domain-specific age policies. |
| **Resolution required** | Define per-domain evidence age thresholds. Traditional medicine and ethnomedicine should have different age policies than molecular data and clinical trials. |

### GAP-08: No Observability/Monitoring Specification 🟢

| | |
|---|---|
| **Severity** | 🟢 LOW |
| **Documents** | 02 §10, 14 |
| **Finding** | 02 §10 mentions "observability stack" as deployment component. 14 requires "Validate all quality gates" and "Produce a certification package." No artifact defines what to observe, alerting thresholds, or monitoring SLOs. |
| **Impact** | Production readiness (Phase 3) blocked without observability. Low priority for MVP. |
| **Resolution required** | Add observability specification in Phase 2-3 planning. Not blocking for architecture certification. |

### GAP-09: No Scoring Algorithm Specification 🟡

| | |
|---|---|
| **Severity** | 🟡 MODERATE |
| **Documents** | 00, 01 §"Candidate Scoring" |
| **Finding** | 00 and 01 reference "configurable multidimensional scoring" and "ranked candidates." 09 §4 defines 7 portfolio scoring dimensions (scientific value, evidence maturity, safety risk, feasibility, strategic fit, commercial relevance, resource estimate). But no artifact defines the aggregation algorithm, weighting scheme, normalization method, or uncertainty propagation. |
| **Impact** | The Aggregation Team (03) produces `ranked_candidates.json` but has no algorithmic specification. Different implementations could produce different rankings from identical evidence. |
| **Resolution required** | Define scoring methodology in a dedicated artifact or extend 04/07 with scoring schema. At minimum: weighting, normalization, confidence intervals, and tie-breaking rules. |

### GAP-10: Budget and Cost Guard Underspecified 🟡

| | |
|---|---|
| **Severity** | 🟡 MODERATE |
| **Documents** | 00 §"Control Plane", 02 §3, 08 |
| **Finding** | 00 lists "Budget and Cost Guard" as a control plane node. 02 §3 lists "Cost and Usage Service." 00 §"Governance Limits" names "maximum cost" and "cost used." But no artifact defines how costs are attributed (per engine call? per workflow? per tenant?), cost estimation, or budget enforcement mechanics. |
| **Impact** | COST_LIMIT_EXCEEDED failure (10) cannot be triggered without cost tracking specification. |
| **Resolution required** | Define cost model: attribution, estimation, tracking, and enforcement. Phase 1 may use simple token/API-call counting; Phase 3 requires tenant-level billing. |

---

## 3. Summary

| Category | Count | Critical | High | Moderate | Low | Resolved |
|----------|-------|----------|------|----------|-----|----------|
| Contradictions | 4 | 0 | 1 | 1 | 2 | 0 |
| Missing Gaps | 10 | 0 | 3 | 5 | 1 | 4 (GAP-01, GAP-02, GAP-03, GAP-04) |

### Certification Blockers

Remaining blocker:

1. **CONTRA-03** 🟠 — Artifact inventory mismatch

~~GAP-01~~ 🔴 → ✅ 15 | ~~GAP-02~~ 🟠 → ✅ 16 | ~~GAP-03~~ 🟠 → ✅ 17 | ~~GAP-04~~ 🟠 → ✅ 18
