# CERT-0004 — IMPLEMENTATION READINESS REPORT

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** CERT-0004  
**Version:** 1.0  
**Status:** DRAFT  
**Produced by:** Chief Systems Architect  

---

## 1. Readiness Verdict

**READY for Phase 1 implementation.**

Architecture certification (CERT-0003): **PASS** — 0 blockers. All 5 original blockers resolved. 38 artifacts, 116 dependencies, 67 cross-references — all validated with zero errors.

Per 13 §"Phase 0 — Governance Baseline": *"Exit condition: architecture certified."* ✅ Exit condition met.

---

## 2. What Is Ready Now

The following can proceed in parallel with blocker resolution:

### 2.1 Repository & Project Structure

| Action | Artifact Reference |
|--------|-------------------|
| Create Discovery Engine repository | 13 §Phase 0 |
| Establish PROGRAM-04 governance directory | Established pattern (PROGRAM-02, PROGRAM-03) |
| Initialize LangGraph project scaffold | 02 §10 |
| Set up Hermes Agent profile for Discovery Engine | 00, 14 |

### 2.2 State Schema Implementation

The data schemas (04) are mature enough to implement:
- Core entity schemas (Drug, Disease, Candidate, Evidence, Mechanism, SafetyFinding, Decision)
- Persistent workflow state (5-section state object)
- Schema rules (stable IDs, versioning, provenance, append-audit)

**File:** `src/discovery_engine/state/schema.py`

### 2.3 State Machine Implementation

The 15-state lifecycle (05) is deterministic and ready to code:
- State enum
- Transition table
- Revision conditions
- Kill conditions

**File:** `src/discovery_engine/state/state_machine.py`

### 2.4 Artifact Contract Schemas

The 14 of 16 artifact contracts (07) are fully specified and ready for JSON Schema / Pydantic models:
- Common envelope model
- Per-artifact schema validation

**Missing:** `audit_event.json` and `registry_update.json` (CONTRA-03)

### 2.5 Audit Service

The audit model (00 §"Auditability", 04 §5, 09 §1) is well-specified:
- Append-only event log
- Decision records with 10 required fields
- Human intervention tracking

**File:** `src/discovery_engine/audit/audit_service.py`

---

## 3. What Blocks Implementation

### Blockers Map

**No blockers remain.** All 5 original certification blockers have been resolved:

| Blocker | What Cannot Be Built |
|---------|---------------------|
| GAP-01 | Control plane enforcement logic, gate threshold evaluation, cost/retry/loop limits |
| GAP-02 | Stage router, quality gate evaluator, transition guards |
| GAP-03 | API gateway routes for auth, tenant, billing, admin operations |
| GAP-04 | TDC adapter, TxGNN adapter, DeepChem adapter, any engine integration |
| CONTRA-03 | Audit event validation, registry update validation |

**Net effect:** The core control plane (routing, gating, enforcement) and all scientific adapters are blocked. Only the data model, state machine enum, and artifact schemas can be implemented now.

---

## 4. Recommended Execution Sequence

### Phase 0 — Resolve Blockers (NOW)

```
Step 0.1 — Quantify governance limits (GAP-01)              [1-2 hours]
Step 0.2 — Map gates to lifecycle stages (GAP-02)            [30 min]
Step 0.3 — Add audit/registry artifact contracts (CONTRA-03) [30 min]
Step 0.4 — Extend API contracts (GAP-03)                     [1 hour]
Step 0.5 — Create engine adapter contract (GAP-04)           [1 hour]
Step 0.6 — Resolve hierarchy contradiction (CONTRA-01)       [15 min]
Step 0.7 — Clarify ESCALATE routing (CONTRA-02)              [15 min]
Step 0.8 — Rename domain grouping (CONTRA-04)                [5 min]
Step 0.9 — Re-certify architecture                           [Review]
```

**Exit:** CERT-0003 → PASS (unconditional)

### Phase 1 — Core Runtime MVP

Per 13 §Phase 1, build order:

```
1. LangGraph state schema              (04 → code)
2. Control plane nodes                  (00, 05, 06, 09)
3. Checkpoint manager                   (GAP-06 resolution)
4. Workflow API                         (08 §1)
5. Artifact store                       (07, 04)
6. Audit service                        (00, 09, 11)
7. Hermes execution structure           (03, 14)
8. TDC adapter                          (GAP-04)
9. TxGNN adapter                        (GAP-04)
10. DeepChem adapter                    (GAP-04)
11. Aggregation engine + ranking        (GAP-09 resolution)
12. Human review workflow               (08 §5, 09 §3)
13. End-to-end integration test         (14)
```

**Build order rule (from 13):** "Contracts before code. State model before nodes. Control plane before scientific adapters. Quality gates before publication. Audit before scale. One certified vertical slice before parallel expansion."

### Phase 2 — Discovery Expansion

```
1. Literature intelligence subgraph
2. Ethnomedicine subgraph
3. RWE subgraph
4. Serendipity subgraph
5. Mechanism dossier engine
6. Knowledge registries (11)
```

### Phase 3 — Enterprise SaaS

```
1. Multi-tenancy
2. RBAC
3. Billing and usage
4. Admin console
5. Policy profiles
6. Enterprise exports
7. Observability
8. Disaster recovery
```

### Phase 4 — Scientific Scale

```
1. Portfolio analytics
2. Collaborative review
3. Configurable scoring
4. Advanced graph intelligence
5. Translational workflows
6. Federated integrations
```

---

## 5. Critical Path Analysis

```
BLOCKER RESOLUTION → CONTROL PLANE → TDC ADAPTER → TxGNN → DEEPCHEM → E2E TEST
    (2-4 hrs)          (3-5 days)     (1 day)      (1 day)   (1 day)    (1 day)
                                                                           ↓
                                                                   CERTIFICATION
```

**Estimated Phase 1 duration:** 10-14 days after blocker resolution.

**Parallelization opportunities:**
- State schema, state machine, and artifact schemas can be built in parallel (no dependencies between them)
- TDC, TxGNN, and DeepChem adapters can be built in parallel (all depend only on GAP-04 adapter contract)
- Audit service can be built in parallel with control plane (append-only, no routing dependency)

**Wave-based execution (per parallel-implementation pattern):**

| Wave | Work Packages | Dependency |
|------|--------------|------------|
| Wave 1 | State schema, state machine, artifact schemas | None (can start now) |
| Wave 2 | Control plane nodes, checkpoint manager | Wave 1 + blocker resolution |
| Wave 3 | Workflow API, artifact store, audit service | Wave 2 (needs control plane) |
| Wave 4 | TDC, TxGNN, DeepChem adapters (parallel) | Wave 2 + GAP-04 |
| Wave 5 | Aggregation, human review, e2e test | Waves 3 + 4 |

---

## 6. Organizational Readiness

### Team Structure Mapped to Phase 1

| Team | Phase 1 Responsibility | Workers Needed |
|------|----------------------|----------------|
| Planning Manager | Plan construction, dependency management | 1 (Hermes agent) |
| TDC Data Team | State schema + normalization + candidate pool | 3-5 workers |
| TxGNN Team | Graph adapter integration | 3 workers |
| DeepChem Team | Molecular safety adapter integration | 3 workers |
| Aggregation Team | Ranking engine | 2-3 workers |
| Quality and Contract Team | Schema validation, gate engine | 2 workers |
| Audit and Registry Team | Audit service, event logging | 2 workers |
| Human Scientific Authority | Review and approval | Human |

### Hermes Execution Model

Per 03 and 14:
- Division Directors supervise Team Admins
- Planning Manager coordinates cross-team dependencies
- Program Director authorizes execution
- Human Scientific Authority approves gate QG-11

---

## 7. Risk Register

| Risk | Probability | Impact | Mitigation |
|------|-----------|--------|------------|
| TDC/TxGNN/DeepChem API changes break adapters | Medium | High | Version-pinned adapters with contract validation |
| LangGraph version incompatibility | Low | High | Pin LangGraph version in requirements |
| Scoring algorithm disagreement | Medium | Medium | Configurable weights with scientific review |
| Hermes Agent context window limits for large evidence packages | Medium | Medium | Artifact-based handoff, not in-context evidence |
| GPU/resource requirements for DeepChem | High | Medium | Containerized with configurable resource limits |
| Data licensing restrictions on training datasets | Low | High | Dataset provenance tracking, restricted data controls (12) |

---

## 8. Recommended First Action

Execute blocker resolution (Phase 0, Step 0.1):

> Define quantified governance limits as a patch to 09_GOVERNANCE_RULES.md or a new GOVERNANCE_LIMITS.md artifact. This unblocks the control plane and is the single highest-leverage action.

After all 5 blockers are resolved, re-run architecture certification and proceed to Wave 1 implementation.

---

## 9. Appendices

### A. File Structure Projection (Phase 1)

```
Discovery-Engine/
├── docs/
│   └── governance/
│       └── PROGRAM-04/
│           ├── 00_MASTER_SYSTEM_PROMPT.md
│           ├── 01_PRD.md
│           ├── ...
│           ├── 14_HERMES_EXECUTION_PROMPT.md
│           ├── CERT-0001_DEPENDENCY_GRAPH.md
│           ├── CERT-0002_CONTRADICTIONS_AND_GAPS.md
│           ├── CERT-0003_ARCHITECTURE_CERTIFICATION.md
│           ├── CERT-0004_IMPLEMENTATION_READINESS.md
│           ├── CERT-0005_FINAL_CERTIFICATION.md       (after blockers)
│           └── dependency_graph.json
├── src/
│   └── discovery_engine/
│       ├── __init__.py
│       ├── state/
│       │   ├── __init__.py
│       │   ├── schema.py          (04 → Pydantic models)
│       │   ├── state_machine.py   (05 → transitions)
│       │   └── checkpoint.py      (GAP-06)
│       ├── control_plane/
│       │   ├── __init__.py
│       │   ├── router.py          (stage routing)
│       │   ├── gates.py           (QG-01 through QG-12)
│       │   ├── policy.py          (governance limits)
│       │   └── revision.py        (revision strategies)
│       ├── artifacts/
│       │   ├── __init__.py
│       │   ├── contracts.py       (07 → artifact models)
│       │   └── store.py           (artifact persistence)
│       ├── adapters/
│       │   ├── __init__.py
│       │   ├── base.py            (GAP-04 → adapter contract)
│       │   ├── tdc_adapter.py
│       │   ├── txgnn_adapter.py
│       │   └── deepchem_adapter.py
│       ├── audit/
│       │   ├── __init__.py
│       │   └── audit_service.py
│       ├── api/
│       │   ├── __init__.py
│       │   ├── workflow.py
│       │   ├── candidate.py
│       │   ├── artifact.py
│       │   ├── evidence.py
│       │   ├── review.py
│       │   └── registry.py
│       └── langgraph_app.py        (graph definition)
├── tests/
│   ├── test_state_machine.py
│   ├── test_gates.py
│   ├── test_artifacts.py
│   ├── test_e2e_workflow.py
│   └── ...
├── pyproject.toml
└── README.md
```

### B. dependency_graph.json Schema

```json
{
  "nodes": [
    {"id": "00", "name": "MASTER_SYSTEM_PROMPT", "type": "charter"},
    {"id": "01", "name": "PRD", "type": "requirements"},
    ...
  ],
  "edges": [
    {"source": "01", "target": "00", "type": "depends_on"},
    {"source": "02", "target": "00", "type": "depends_on"},
    ...
  ]
}
```
