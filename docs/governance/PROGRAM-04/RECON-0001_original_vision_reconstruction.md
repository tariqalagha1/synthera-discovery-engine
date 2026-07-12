# Synthera Original Vision Reconstruction

**Document ID:** RECON-PROGRAM-00-001
**Generated:** 2026-07-10
**Status:** AUTHORITATIVE BASELINE — Single source of truth for what Synthera was originally intended to become

---

## 1. Source Documents

This reconstruction draws from the following certified governance artifacts (all at `docs/governance/PROGRAM-04/`):

| Artifact | Purpose |
|----------|---------|
| `00_MASTER_SYSTEM_PROMPT.md` | Operational charter, architectural constitution, agent roles |
| `01_PRD.md` | Product requirements, modules, use cases, functional requirements |
| `02_SYSTEM_ARCHITECTURE.md` | Architecture style, planes, services, subgraphs, deployment |
| `03_ORGANIZATION_AND_AGENT_ROLES.md` | Organizational model, agent hierarchy, role definitions |
| `05_WORKFLOW_STATE_MACHINE.md` | 15 lifecycle states, allowed transitions, kill/revise conditions |
| `13_IMPLEMENTATION_ROADMAP.md` | 4-phase build plan, exit conditions, build order |

---

## 2. Original Product Definition (from PRD §1)

> "Discovery Engine is an AI-assisted, multi-agent scientific decision-intelligence platform for drug repurposing, therapeutic signal discovery, ethnopharmacology analysis, mechanism discovery, and evidence-governed candidate prioritization."

**Original name:** Discovery Engine
**Current name:** Synthera (assigned during Phase 1)
**Name change:** Cosmetic only — scope and architecture unchanged

---

## 3. Original Mission (from Master System Prompt)

Build a commercial SaaS platform that discovers and prioritizes:

1. New therapeutic uses for approved or marketed drugs
2. Hidden or underexplored mechanisms of known drugs
3. Off-label and real-world therapeutic signals
4. Serendipitous effects from trials, side-effect reports, observational data
5. Therapeutic hypotheses from historical and cross-cultural medicine
6. Natural-product and ethnopharmacology opportunities
7. Biomarker-defined treatment opportunities
8. Population-specific response signals
9. Combination, formulation, dose, route, and timing opportunities

---

## 4. Original Core Scientific Domains (from Master System Prompt §Core Scientific Domains)

| # | Domain | Type |
|:-:|--------|------|
| 1 | Literature Intelligence Domain | Scientific |
| 2 | Ethnomedicine and Natural Medicine Domain | Scientific |
| 3 | Real-World Evidence Domain | Scientific |
| 4 | Serendipity Signal Domain | Scientific |
| 5 | TDC Data and Candidate Domain | Engine Adapter |
| 6 | TxGNN Graph Reasoning Domain | Engine Adapter |
| 7 | Mechanism Discovery Domain | Scientific |
| 8 | DeepChem Molecular and Safety Domain | Engine Adapter |
| 9 | Translational Evidence Domain | Scientific |
| 10 | Aggregation and Decision Intelligence Domain | Scientific |
| 11 | Portfolio Governance Domain | Governance |
| 12 | Audit and Knowledge Registry Domain | Infrastructure |

---

## 5. Original Product Modules (from PRD §8)

| # | Module | Category |
|:-:|--------|----------|
| 1 | Knowledge Intake | Control Plane |
| 2 | Literature Intelligence | Data Plane |
| 3 | Ethnomedicine and Natural Medicine | Data Plane |
| 4 | Real-World Evidence | Data Plane |
| 5 | Serendipity Signal Detection | Data Plane |
| 6 | TDC Data and Candidate Generation | Engine Adapter |
| 7 | TxGNN Graph Reasoning | Engine Adapter |
| 8 | Mechanism Discovery | Data Plane |
| 9 | DeepChem Molecular and Safety Analysis | Engine Adapter |
| 10 | Translational Evidence | Data Plane |
| 11 | Aggregation and Ranking | Control Plane |
| 12 | Portfolio Governance | Governance |
| 13 | Audit and Registries | Infrastructure |
| 14 | Human Scientific Review | Governance |
| 15 | SaaS Administration | Enterprise |

---

## 6. Original Functional Requirements (from PRD §9)

| # | Requirement |
|:-:|-------------|
| FR-01 | Knowledge Ingestion with source provenance |
| FR-02 | Disease and Drug Normalization |
| FR-03 | Hypothesis Generation with explicit evidence and uncertainty |
| FR-04 | Evidence Synthesis combining supporting, negative, contradictory, and missing evidence |
| FR-05 | Candidate Scoring using configurable multidimensional scoring |
| FR-06 | Revision Management (GO, REVISE, HOLD, KILL, COMPLETE, ESCALATE) |
| FR-07 | Human Review for high-impact/low-confidence/conflicting/publication-ready outputs |
| FR-08 | Reproducibility — preserve inputs, versions, settings, timestamps, hashes |
| FR-09 | Portfolio Management — compare value, risk, feasibility, resource demand |
| FR-10 | Knowledge Preservation — retain discoveries, failures, contradictions, mechanisms, negative evidence |

---

## 7. Original SaaS Requirements (from PRD §10)

| # | Requirement |
|:-:|-------------|
| SR-01 | Multi-tenant isolation |
| SR-02 | Role-based access control |
| SR-03 | Project-level permissions |
| SR-04 | Versioned workspaces |
| SR-05 | Usage and cost tracking |
| SR-06 | Audit logs |
| SR-07 | Exportable reports |
| SR-08 | API access |
| SR-09 | Secure secrets management |
| SR-10 | Configurable scientific policies |
| SR-11 | Tenant-specific data retention |
| SR-12 | Human approval workflow |

---

## 8. Original Implementation Phases (from 13_IMPLEMENTATION_ROADMAP.md)

| Phase | Name | Scope | Exit Condition |
|:-----:|------|-------|----------------|
| 0 | Governance Baseline | PRD, architecture, roles, schemas, state machine, gates, contracts, governance, security | Architecture certified |
| 1 | Core Runtime MVP | LangGraph state, control plane, checkpointing, workflow API, artifact store, audit, TDC/TxGNN/DeepChem adapters, aggregation, human review | One reproducible E2E workflow |
| 2 | Discovery Expansion | Literature intelligence, ethnomedicine, RWE, serendipity, mechanism dossier, registries | Multi-source evidence package |
| 3 | Enterprise SaaS | Multi-tenancy, RBAC, billing/usage, admin console, policy profiles, enterprise exports, observability, DR | Production readiness certification |
| 4 | Scientific Scale | Portfolio analytics, collaborative review, configurable scoring, advanced graph intelligence, translational workflows, federated integrations | Not explicitly defined in original roadmap |

---

## 9. Original Architectural Constitution (from Master System Prompt)

### Separation of Duties
- Execution nodes: perform only assigned scientific work, read authorized state, return typed partial state updates, never decide routing, never invoke loops, never retry, never terminate, never escalate
- Control plane: route work, open/close stages, retry failed work, change strategy, initiate revision loops, request human review, hold/kill candidates, authorize publication, promote candidates

### Reproducibility Requirements
Every material result must include: source provenance, input snapshot, engine/model version, configuration, timestamp, random seed (where applicable), transformation history, confidence/uncertainty, reproducibility status.

### Auditability Requirements
Every decision must record: decision type, authority, evidence used, policy applied, reason, previous state, new state, timestamp, human intervention where applicable.

### Evidence Discipline
Traditional use, off-label use, mechanistic plausibility, observational association, model prediction = hypothesis-generating signals, not proof of clinical efficacy. Negative, contradictory, failed evidence must be preserved.

---

## 10. Original State Machine (from 05_WORKFLOW_STATE_MACHINE.md)

15 states: INTAKE → NORMALIZATION → DISCOVERY → EVIDENCE_REVIEW → MECHANISM_VALIDATION → EXPERIMENTAL_READINESS → TRANSLATIONAL_REVIEW → RANKING → SCIENTIFIC_REVIEW → GO/REVISE/HOLD/KILL → COMPLETE → POST_MARKET_MONITORING

10 allowed transition paths with revision, hold, kill, and post-market loops.

---

## 11. Original MVP Scope (from PRD §13)

- Literature intake
- Drug and disease normalization
- TDC integration
- TxGNN integration
- DeepChem integration
- Candidate ranking
- Evidence package
- State machine
- Quality gates
- Audit log
- Human review

---

## 12. Original Success Metrics (from PRD §11)

1. Time from intake to first decision
2. Percentage of candidates killed early
3. Percentage of outputs with complete provenance
4. Cross-engine agreement rate
5. Reproducibility pass rate
6. Revision success rate
7. Validated hypothesis yield
8. Number of reusable registry entries
9. Cost per evaluated candidate
10. Human review turnaround time

---

## 13. What "Synthera" Was Supposed to Be

A governed, multi-agent, enterprise SaaS platform that:
- Ingests scientific evidence from 10+ source types across 7+ domains
- Normalizes all identifiers to standard ontologies
- Generates structured, scored, provenance-tracked therapeutic hypotheses
- Surfaces contradictions and negative evidence alongside supporting evidence
- Routes all outputs through mandatory human review before publication
- Preserves every decision in an immutable audit trail
- Operates as a commercial SaaS platform with tenant isolation, RBAC, and billing
- Supports portfolio-level decision-making with evidence-based candidate ranking
- Discovers opportunities humans miss: serendipity signals, ethnomedicine leads, cross-domain patterns
- Never provides medical advice, diagnosis, or prescribing recommendations
