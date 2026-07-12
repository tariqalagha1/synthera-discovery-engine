# 16 — GATE-STAGE MAPPING

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 16_GATE_STAGE_MAPPING  
**Version:** 1.0  
**Status:** CERTIFICATION ARTIFACT  
**Purpose:** Resolve GAP-02 — Deterministic quality gate to lifecycle stage mapping  
**Depends on:** 05_WORKFLOW_STATE_MACHINE, 06_QUALITY_GATES, 09_GOVERNANCE_RULES, 10_FAILURE_AND_REVISION_POLICY, 15_GOVERNANCE_LIMITS  
**Referenced by:** Control plane — Stage Router, Quality Gate Evaluator, Human Review Router

---

## 1. Deterministic Routing Principle

Every lifecycle transition SHALL be determinable from exactly four inputs:

```
transition = f(current_state, gate_results, policy_rules, failure_class)
```

No subjective interpretation by execution agents is permitted. The Stage Router evaluates these four inputs and produces exactly one routing decision. If the decision set contains more than one valid option, the router selects the highest-precedence action per the routing precedence rules in §9.

---

## 2. Stage Definitions

### 2.1 INTAKE

| Field | Value |
|-------|-------|
| **Stage owner** | Control Plane — Intake Policy Node |
| **Entry gates** | None (initial state) |
| **Exit gates** | QG-01 Intake Completeness |
| **Allowed transitions** | NORMALIZATION |
| **Mandatory artifacts** | `intake_hypothesis.json` (Owner: Intake Control Node) |
| **Failure classes** | DATA_INSUFFICIENT |
| **Escalation owner** | Planning Manager |
| **Human review required** | No |

**Exit logic:**

```
IF QG-01 = PASS → NORMALIZATION
IF QG-01 = FAIL → DATA_INSUFFICIENT → HOLD (await complete intake)
```

### 2.2 NORMALIZATION

| Field | Value |
|-------|-------|
| **Stage owner** | TDC Data Team (Discovery Division) |
| **Entry gates** | QG-01 (carried forward) |
| **Exit gates** | QG-02 Normalization |
| **Allowed transitions** | DISCOVERY |
| **Mandatory artifacts** | `normalized_context.json`, `candidate_pool.json` |
| **Failure classes** | SCHEMA_INVALID, DATA_QUALITY_FAILURE |
| **Escalation owner** | Division Director — Discovery |
| **Human review required** | No |

**Exit logic:**

```
IF QG-02 = PASS                            → DISCOVERY
IF QG-02 = FAIL (SCHEMA_INVALID)           → REVISE (retry normalization, max 3 retries per WL-02)
IF QG-02 = FAIL (DATA_QUALITY_FAILURE)     → REVISE (Evidence Diversification strategy)
```

### 2.3 DISCOVERY

| Field | Value |
|-------|-------|
| **Stage owner** | Discovery Division + Intelligence Division (parallel subgraphs) |
| **Entry gates** | QG-02 |
| **Exit gates** | QG-03 Provenance, QG-04 Evidence Diversity, QG-05 Negative Evidence |
| **Allowed transitions** | EVIDENCE_REVIEW |
| **Mandatory artifacts** | `evidence_map.json`, `traditional_evidence.json`, `rwe_signals.json`, `serendipity_signals.json`, `graph_predictions.json` |
| **Failure classes** | DATA_INSUFFICIENT, DATA_QUALITY_FAILURE, PROVENANCE_MISSING, EXECUTION_TIMEOUT, COST_LIMIT_EXCEEDED |
| **Escalation owner** | Division Directors — Discovery + Intelligence → Planning Manager |
| **Human review required** | No |

**Exit logic:**

```
IF QG-03 = PASS AND QG-04 = PASS AND QG-05 = PASS  → EVIDENCE_REVIEW
IF QG-03 = FAIL (PROVENANCE_MISSING)                → REVISE (retry evidence extraction)
IF QG-04 = FAIL (single source/class)               → REVISE (Broaden Search or Evidence Diversification)
IF QG-05 = FAIL (negative evidence not searched)    → REVISE (negative evidence search)
IF EXECUTION_TIMEOUT on any subgraph                → retry (bounded, WL-02) then REVISE if exhausted
IF COST_LIMIT_EXCEEDED                               → HOLD (budget review) or KILL per 15 WL-05
```

### 2.4 EVIDENCE_REVIEW

| Field | Value |
|-------|-------|
| **Stage owner** | Planning Manager (cross-team review) |
| **Entry gates** | QG-03, QG-04, QG-05 |
| **Exit gates** | QG-07 Cross-Engine Consistency (QG-03, QG-04, QG-05 re-evaluated continuously) |
| **Allowed transitions** | MECHANISM_VALIDATION, REVISE, HOLD |
| **Mandatory artifacts** | `quality_gate_report.json` (partial — evidence section) |
| **Failure classes** | CONTRADICTORY_EVIDENCE, CROSS_ENGINE_CONFLICT, DATA_INSUFFICIENT |
| **Escalation owner** | Planning Manager |
| **Human review required** | No (unless RL-04 contradiction threshold reached → escalation) |

**Exit logic:**

```
IF QG-03 = PASS AND QG-04 = PASS AND QG-05 = PASS AND QG-07 = PASS   → MECHANISM_VALIDATION
IF QG-07 = FAIL (CROSS_ENGINE_CONFLICT)                               → Conflict review:
    IF resolvable algorithmically                                      → REVISE (Evidence Diversification)
    IF < 3 unresolved contradictions                                   → Document + proceed with flag
    IF ≥ 3 unresolved contradictions (RL-04)                           → ESCALATE to Human Review
IF CONTRADICTORY_EVIDENCE                                              → REVISE (Evidence Diversification)
IF DATA_INSUFFICIENT (missing evidence class)                          → HOLD (await evidence) or REVISE (Broaden Search)
```

### 2.5 MECHANISM_VALIDATION

| Field | Value |
|-------|-------|
| **Stage owner** | Mechanism Discovery Team (Validation Division) |
| **Entry gates** | QG-03, QG-04, QG-05, QG-07 |
| **Exit gates** | QG-06 Biological Plausibility |
| **Allowed transitions** | EXPERIMENTAL_READINESS, REVISE, HOLD, KILL |
| **Mandatory artifacts** | `mechanism_dossier.json` |
| **Failure classes** | BIOLOGICAL_PLAUSIBILITY_FAILURE, MODEL_LOW_CONFIDENCE |
| **Escalation owner** | Division Director — Validation → Human Scientific Authority |
| **Human review required** | Yes — if BIOLOGICAL_PLAUSIBILITY_FAILURE or novel mechanism with weak evidence (09 §3 trigger: "Novel mechanism with weak evidence") |

**Exit logic:**

```
IF QG-06 = PASS                                                                 → EXPERIMENTAL_READINESS
IF QG-06 = FAIL (BIOLOGICAL_PLAUSIBILITY_FAILURE)                                →
    IF confidence < EL-05 threshold (0.60)                                        → Human Review (MODEL_LOW_CONFIDENCE)
    IF mechanism reframing possible                                               → REVISE (Mechanism Reframing)
    IF no plausible mechanism exists after strategy exhaustion (RL-01)            → KILL
IF MODEL_LOW_CONFIDENCE                                                           → Human Review
```

### 2.6 EXPERIMENTAL_READINESS

| Field | Value |
|-------|-------|
| **Stage owner** | DeepChem Molecular Safety Team (Validation Division) |
| **Entry gates** | QG-06 |
| **Exit gates** | QG-08 Safety, QG-09 Reproducibility |
| **Allowed transitions** | TRANSLATIONAL_REVIEW, REVISE, KILL |
| **Mandatory artifacts** | `molecular_safety_profile.json` |
| **Failure classes** | SAFETY_REJECTION, REPRODUCIBILITY_FAILURE |
| **Escalation owner** | Division Director — Validation → Human Scientific Authority |
| **Human review required** | Yes — if SAFETY_REJECTION with potential mitigation exists |

**Exit logic:**

```
IF QG-08 = PASS AND QG-09 = PASS                          → TRANSLATIONAL_REVIEW
IF QG-08 = FAIL (SAFETY_REJECTION)                        →
    IF non-mitigable (06 §"Gate Failure Actions")          → KILL
    IF potential mitigation exists                         → Human Review → REVISE (Safety Refinement) or KILL
IF QG-09 = FAIL (REPRODUCIBILITY_FAILURE)                  →
    IF reproducibility score < EL-04 threshold (0.70)      → REVISE (re-run with captured inputs)
    IF irreproducible after retry                          → KILL per 05 §"Kill Conditions"
```

### 2.7 TRANSLATIONAL_REVIEW

| Field | Value |
|-------|-------|
| **Stage owner** | Translational Evidence Team (Validation Division) |
| **Entry gates** | QG-08, QG-09 |
| **Exit gates** | QG-10 Translational Feasibility |
| **Allowed transitions** | RANKING, REVISE, HOLD, KILL |
| **Mandatory artifacts** | `translational_readiness.json` |
| **Failure classes** | DATA_INSUFFICIENT, MODEL_LOW_CONFIDENCE |
| **Escalation owner** | Division Director — Validation |
| **Human review required** | No (unless DATA_INSUFFICIENT with high-value candidate) |

**Exit logic:**

```
IF QG-10 = PASS                                              → RANKING
IF QG-10 = FAIL (DATA_INSUFFICIENT)                          →
    IF high-value candidate (09 §3 trigger)                   → Human Review → HOLD or REVISE
    ELSE                                                       → HOLD (await translational data)
IF MODEL_LOW_CONFIDENCE (confidence < EL-05)                  → Human Review → REVISE or HOLD
IF no plausible exposure pathway (05 §"Kill Conditions")       → KILL
```

### 2.8 RANKING

| Field | Value |
|-------|-------|
| **Stage owner** | Aggregation Team (Governance Division) |
| **Entry gates** | QG-10 |
| **Exit gates** | QG-07 (re-evaluated), QG-09 (re-evaluated) |
| **Allowed transitions** | SCIENTIFIC_REVIEW |
| **Mandatory artifacts** | `ranked_candidates.json` |
| **Failure classes** | CROSS_ENGINE_CONFLICT, REPRODUCIBILITY_FAILURE, CONTRADICTORY_EVIDENCE |
| **Escalation owner** | Planning Manager |
| **Human review required** | No |

**Exit logic:**

```
IF QG-07 = PASS AND QG-09 = PASS     → SCIENTIFIC_REVIEW
IF QG-07 = FAIL                       → Document conflict + proceed (resolved at SCIENTIFIC_REVIEW)
IF QG-09 = FAIL                       → REVISE (re-run aggregation with validated inputs)
IF CONTRADICTORY_EVIDENCE              → Document in contradiction section → proceed
```

**Note:** RANKING is a composition stage. Cross-engine conflicts and contradictions are documented in `ranked_candidates.json` and escalated at SCIENTIFIC_REVIEW, not blocked at RANKING. The Aggregation Team does not resolve conflicts — it surfaces them.

### 2.9 SCIENTIFIC_REVIEW

| Field | Value |
|-------|-------|
| **Stage owner** | Human Scientific Authority + Quality and Contract Team |
| **Entry gates** | QG-07, QG-09 |
| **Exit gates** | QG-11 Human Scientific Approval, QG-12 Publication Readiness (conditional on GO) |
| **Allowed transitions** | GO, REVISE, HOLD, KILL |
| **Mandatory artifacts** | `quality_gate_report.json` (complete), `scientific_review.json` |
| **Failure classes** | ALL — any unresolved failure class from prior stages |
| **Escalation owner** | Program Director |
| **Human review required** | **Yes — mandatory.** Per 09 §1: "Human review is mandatory for GO, publication, and high-impact conclusions." |

**Exit logic:**

```
IF QG-11 = PASS AND all gates resolved      → GO
IF QG-11 = PASS AND QG-12 = PASS            → COMPLETE (publication authorized)
IF QG-11 = FAIL (human reviewer requests)    →
    IF revision requested with strategy       → REVISE (strategy specified by reviewer)
    IF evidence gap identified                → HOLD
    IF candidate unsalvageable                → KILL
IF unresolved contradictions remain           → ESCALATE to Program Director
```

**SCI-REVIEW routing is exclusively human-driven.** The control plane presents the complete evidence package, gate results, and ranked candidate. The Stage Router then executes the human decision — it does not override it.

### 2.10 GO

| Field | Value |
|-------|-------|
| **Stage owner** | Control Plane — Publication Authority Node |
| **Entry gates** | QG-11 |
| **Exit gates** | QG-12 Publication Readiness |
| **Allowed transitions** | COMPLETE |
| **Mandatory artifacts** | `final_evidence_package.json` |
| **Failure classes** | POLICY_ABORT |
| **Escalation owner** | Program Director |
| **Human review required** | Yes (QG-12 requires human approval of publication package) |

**Exit logic:**

```
IF QG-12 = PASS → COMPLETE
IF QG-12 = FAIL → REVISE (publication package refinement)
```

### 2.11 REVISE

| Field | Value |
|-------|-------|
| **Stage owner** | Control Plane — Revision Strategy Planner |
| **Entry gates** | None (transitional state) |
| **Exit gates** | Strategy change validated |
| **Allowed transitions** | Any authorized prior stage (per 05) |
| **Mandatory artifacts** | Revision record (per 10 §"Revision Record") |
| **Failure classes** | POLICY_ABORT (loop limit WL-01 exceeded) |
| **Escalation owner** | Planning Manager |
| **Human review required** | No (unless RL-02 candidate revision limit reached) |

**Exit logic:**

```
IF revision record valid (strategy changed, assumption identified, new objective set) →
    route to target stage specified in revision record
IF revision record invalid (same strategy, no assumption change) → REJECT (anti-loop, 10)
IF WL-01 exceeded (loop limit) → POLICY_ABORT → KILL
IF RL-02 exceeded (candidate revision limit) → Human Review → KILL or final HOLD
```

### 2.12 HOLD

| Field | Value |
|-------|-------|
| **Stage owner** | Control Plane — Stage Router (with timer) |
| **Entry gates** | None (transitional state) |
| **Exit gates** | RL-03 timer check |
| **Allowed transitions** | Prior stage or SCIENTIFIC_REVIEW (per 05) |
| **Mandatory artifacts** | Hold rationale recorded in control state |
| **Failure classes** | HUMAN_REVIEW_REQUIRED (on RL-03 timeout) |
| **Escalation owner** | Planning Manager → Human Scientific Authority |
| **Human review required** | Yes — on RL-03 timeout (30 days) |

**Exit logic:**

```
IF external evidence resolves                        → resume at specified prior stage
IF RL-03 timer expires (30 days, 15 §RL-03)          → ESCALATE (HUMAN_REVIEW_REQUIRED)
IF human authority resolves                           → GO (resume) or KILL
```

### 2.13 KILL

| Field | Value |
|-------|-------|
| **Stage owner** | Control Plane — Termination Node |
| **Entry gates** | Kill conditions validated (05 §"Kill Conditions") |
| **Exit gates** | Registry update complete |
| **Allowed transitions** | Terminal (workflow ends) |
| **Mandatory artifacts** | `registry_update.json` (Failure Registry, Negative Evidence Registry as applicable) |
| **Failure classes** | None (terminal — failure to archive is logged, not blocking) |
| **Escalation owner** | Program Director (notification only) |
| **Human review required** | No (kill may be automated or human-initiated) |

**Exit logic:**

```
→ Archive all evidence, state, and rationale to registries (11)
→ Workflow terminated
```

### 2.14 COMPLETE

| Field | Value |
|-------|-------|
| **Stage owner** | Control Plane — Publication Authority Node |
| **Entry gates** | QG-12 |
| **Exit gates** | Registry update complete |
| **Allowed transitions** | POST_MARKET_MONITORING (when applicable) or terminal |
| **Mandatory artifacts** | `final_evidence_package.json`, all registry updates |
| **Failure classes** | None |
| **Escalation owner** | Human Scientific Authority (ceremonial) |
| **Human review required** | Yes (final approval) |

### 2.15 POST_MARKET_MONITORING

| Field | Value |
|-------|-------|
| **Stage owner** | RWE Team + Serendipity Team (continuous monitoring) |
| **Entry gates** | COMPLETE |
| **Exit gates** | New signal detection |
| **Allowed transitions** | INTAKE (for a new hypothesis per 05) |
| **Mandatory artifacts** | Monitoring report |
| **Failure classes** | None (monitoring is continuous) |
| **Escalation owner** | Planning Manager |
| **Human review required** | No (automated signal detection; human review on new signal) |

---

## 3. Gate-to-Stage Binding Table

| Gate | Evaluated At (Entry to) | Re-evaluated At | Gate Class | Failure Action |
|------|------------------------|-----------------|------------|----------------|
| QG-01 Intake Completeness | NORMALIZATION | — | Entry | HOLD (DATA_INSUFFICIENT) |
| QG-02 Normalization | DISCOVERY | — | Entry | REVISE |
| QG-03 Provenance | EVIDENCE_REVIEW | MECHANISM_VALIDATION, SCIENTIFIC_REVIEW | Continuous | REVISE (PROVENANCE_MISSING) |
| QG-04 Evidence Diversity | EVIDENCE_REVIEW | MECHANISM_VALIDATION, SCIENTIFIC_REVIEW | Continuous | REVISE (Broaden Search) |
| QG-05 Negative Evidence | EVIDENCE_REVIEW | MECHANISM_VALIDATION, SCIENTIFIC_REVIEW | Continuous | REVISE (negative evidence search) |
| QG-06 Biological Plausibility | EXPERIMENTAL_READINESS | SCIENTIFIC_REVIEW | Exit | REVISE (Mechanism Reframing) or KILL |
| QG-07 Cross-Engine Consistency | MECHANISM_VALIDATION | RANKING, SCIENTIFIC_REVIEW | Continuous | ESCALATE (RL-04 threshold) |
| QG-08 Safety | TRANSLATIONAL_REVIEW | SCIENTIFIC_REVIEW | Exit | KILL (non-mitigable) or REVISE (Safety Refinement) |
| QG-09 Reproducibility | TRANSLATIONAL_REVIEW | RANKING, SCIENTIFIC_REVIEW | Continuous | REVISE or KILL |
| QG-10 Translational Feasibility | RANKING | SCIENTIFIC_REVIEW | Exit | HOLD or KILL |
| QG-11 Human Scientific Approval | GO | — | Exit | ESCALATE (human decision) |
| QG-12 Publication Readiness | COMPLETE | — | Exit | REVISE |

---

## 4. Transition Matrix

Complete state machine with gate bindings:

```
FROM                → TO                      GATE(S)               FAILURE CLASS(ES)
─────────────────────────────────────────────────────────────────────────────────────────
INTAKE              → NORMALIZATION           QG-01 PASS            DATA_INSUFFICIENT → HOLD
NORMALIZATION       → DISCOVERY               QG-02 PASS            SCHEMA_INVALID → REVISE
                                                                     DATA_QUALITY_FAILURE → REVISE
DISCOVERY           → EVIDENCE_REVIEW          QG-03, QG-04, QG-05   PROVENANCE_MISSING → REVISE
                                                ALL PASS              EXECUTION_TIMEOUT → retry/REVISE
                                                                     COST_LIMIT_EXCEEDED → HOLD/KILL
EVIDENCE_REVIEW     → MECHANISM_VALIDATION     QG-03, QG-04, QG-05,  CROSS_ENGINE_CONFLICT → REVISE/ESCALATE
                                                QG-07 ALL PASS       CONTRADICTORY_EVIDENCE → REVISE
                                                                     DATA_INSUFFICIENT → HOLD
MECHANISM_VALIDATION → EXPERIMENTAL_READINESS  QG-06 PASS            BIOLOGICAL_PLAUSIBILITY_FAILURE → REVISE/KILL
                                                                     MODEL_LOW_CONFIDENCE → Human Review
EXPERIMENTAL_READINESS → TRANSLATIONAL_REVIEW  QG-08, QG-09 PASS     SAFETY_REJECTION → KILL
                                                                     REPRODUCIBILITY_FAILURE → REVISE/KILL
TRANSLATIONAL_REVIEW → RANKING                 QG-10 PASS            DATA_INSUFFICIENT → HOLD
                                                                     MODEL_LOW_CONFIDENCE → Human Review
RANKING             → SCIENTIFIC_REVIEW        QG-07, QG-09 PASS     CROSS_ENGINE_CONFLICT → proceed+document
                                                                     REPRODUCIBILITY_FAILURE → REVISE
SCIENTIFIC_REVIEW   → GO                       QG-11 PASS            (human decision)
                    → REVISE                   QG-11 FAIL            (human-specified strategy)
                    → HOLD                     QG-11 FAIL            (human-specified hold reason)
                    → KILL                     QG-11 FAIL            (human-specified kill reason)
GO                  → COMPLETE                 QG-12 PASS            POLICY_ABORT → REVISE
REVISE              → prior stage              Strategy validated    POLICY_ABORT (WL-01 exceeded) → KILL
HOLD                → prior stage              RL-03 timer OK        HUMAN_REVIEW_REQUIRED (RL-03 expired) → ESCALATE
KILL                → (terminal)               Kill conditions met   —
COMPLETE            → POST_MARKET_MONITORING   QG-12 PASS            —
POST_MKT_MONITORING → INTAKE                   New signal detected   —
```

---

## 5. Routing Rules — Failure-to-Action

### 5.1 Failures that trigger REVISE

| Failure Class | Strategy | Max Attempts | Exhaustion Action |
|--------------|----------|-------------|-------------------|
| DATA_QUALITY_FAILURE | Evidence Diversification | RL-01 (2 per strategy) | ESCALATE |
| SCHEMA_INVALID | Retry (artifact regeneration) | WL-02 (3 per node) | ESCALATE |
| PROVENANCE_MISSING | Retry (evidence re-extraction) | WL-02 (3 per node) | HUMAN_REVIEW_REQUIRED |
| MODEL_LOW_CONFIDENCE | Confidence Refinement | RL-01 (2 per strategy) | Human Review |
| BIOLOGICAL_PLAUSIBILITY_FAILURE | Mechanism Reframing | RL-01 (2 per strategy) | ESCALATE → KILL |
| REPRODUCIBILITY_FAILURE | Retry with captured inputs | WL-02 (3 per node) | KILL |
| CONTRADICTORY_EVIDENCE | Evidence Diversification | RL-01 (2 per strategy) | Document + proceed |
| CROSS_ENGINE_CONFLICT | Evidence Diversification | RL-01 (2 per strategy) | ESCALATE (RL-04) |

### 5.2 Failures that trigger HOLD

| Failure Class | HOLD Reason | Resume Condition |
|--------------|-------------|-----------------|
| DATA_INSUFFICIENT | External data dependency | Evidence becomes available or HOLD timeout (RL-03) |
| COST_LIMIT_EXCEEDED | Budget exhausted | Budget approval or workflow termination |
| HUMAN_REVIEW_REQUIRED | Awaiting human decision | Human response received |

### 5.3 Failures that trigger KILL

| Failure Class | Condition |
|--------------|-----------|
| SAFETY_REJECTION | Non-mitigable safety risk (06 §"Gate Failure Actions") |
| BIOLOGICAL_PLAUSIBILITY_FAILURE | No plausible mechanism after strategy exhaustion |
| REPRODUCIBILITY_FAILURE | Irreproducible after bounded retries |
| POLICY_ABORT | WL-01 exceeded (max loops) or RL-02 exceeded (max revisions) |
| COST_LIMIT_EXCEEDED | Cost exceeds value (05 §"Kill Conditions") |
| Unacceptable safety | 05 §"Kill Conditions" |
| No plausible exposure | 05 §"Kill Conditions" |
| Strong contradictory evidence | 05 §"Kill Conditions" |
| No meaningful unmet need | 05 §"Kill Conditions" |
| Repeated revision without info gain | 05 §"Kill Conditions" |

### 5.4 Failures that require ESCALATE

| Condition | Escalation Target | Trigger |
|-----------|------------------|---------|
| RL-04 threshold reached (≥3 unresolved contradictions) | Human Scientific Authority | Automatic |
| RL-03 HOLD timeout (30 days) | Human Scientific Authority | Automatic |
| WL-02 retries exhausted per node | Planning Manager | Automatic |
| RL-01 strategy revisions exhausted | Planning Manager | Automatic |
| High-value unresolved conflict (06) | Human Scientific Authority | Automatic |
| Safety concern (09 §3) | Human Scientific Authority | Automatic |
| Population vulnerability (09 §3) | Human Scientific Authority | Automatic |
| Novel mechanism with weak evidence (09 §3) | Human Scientific Authority | Automatic |
| Repeated revision (09 §3) | Program Director | Automatic |
| Cost escalation (09 §3) | Program Director | Automatic |
| Policy exception (09 §3) | Program Director | Automatic |

### 5.5 Failures that may RETRY automatically

| Failure Class | Max Retries (WL-02) | Retry Condition |
|--------------|---------------------|-----------------|
| EXECUTION_TIMEOUT | 3 | Transient — network/API timeout |
| SCHEMA_INVALID | 3 | Artifact regeneration |
| PROVENANCE_MISSING | 3 | Evidence re-extraction |
| REPRODUCIBILITY_FAILURE | 3 | Re-run with captured inputs |

All other failure classes route to REVISE, HOLD, KILL, or ESCALATE — no automatic retry.

---

## 6. Gate Dependency Matrix

Shows which gates depend on which prior gates:

```
         QG-01  QG-02  QG-03  QG-04  QG-05  QG-06  QG-07  QG-08  QG-09  QG-10  QG-11  QG-12
QG-01      —      ✓      ✓      ✓      ✓      ✓      ✓      ✓      ✓      ✓      ✓      ✓
QG-02      —      —      ✓      ✓      ✓      ✓      ✓      ✓      ✓      ✓      ✓      ✓
QG-03      —      —      —      ·      ·      ✓      ✓      ✓      ✓      ✓      ✓      ✓
QG-04      —      —      ·      —      ·      ✓      ✓      ✓      ✓      ✓      ✓      ✓
QG-05      —      —      ·      ·      —      ✓      ✓      ✓      ✓      ✓      ✓      ✓
QG-06      —      —      —      —      —      —      —      ✓      ✓      ✓      ✓      ✓
QG-07      —      —      —      —      —      —      —      ·      ·      —      ✓      ✓
QG-08      —      —      —      —      —      —      —      —      ✓      ✓      ✓      ✓
QG-09      —      —      —      —      —      —      ·      —      —      ✓      ✓      ✓
QG-10      —      —      —      —      —      —      —      —      —      —      ✓      ✓
QG-11      —      —      —      —      —      —      —      —      —      —      —      ✓
QG-12      —      —      —      —      —      —      —      —      —      —      —      —
```

**Key:** ✓ = row gate requires column gate to have passed first. · = gates are independent (parallel evaluation at same stage). — = no dependency.

**Interpretation:**
- QG-01 and QG-02 are foundational — all downstream gates depend on them
- QG-03, QG-04, QG-05 are parallel-independent at EVIDENCE_REVIEW
- QG-06 depends on evidence gates (no mechanism without evidence)
- QG-07 is parallel with QG-09 at RANKING
- QG-11 is the final authority gate — all others must pass first (or be explicitly escalated)
- QG-12 depends only on QG-11 (publication only after human approval)

---

## 7. Escalation Matrix

| Escalation Target | Triggers | Response SLA (HL-01/HL-02) | Target Action |
|-------------------|----------|---------------------------|---------------|
| **Human Scientific Authority** | RL-04 threshold, RL-03 timeout, safety concern, novel mechanism, population vulnerability, high-value conflict | 72 hours (HL-01) | Approve, Revise, Hold, Kill |
| **Planning Manager** | WL-02 exhausted, RL-01 exhausted, data insufficiency pattern, cross-engine conflicts | 24 hours (HL-02) | Adjust plan, recommend strategy change |
| **Program Director** | Repeated revision, cost escalation, policy exception, WL-01/RL-02 exhausted | 24 hours (HL-02) | Authorize exception, kill program, approve budget |

---

## 8. Human Review Decision Points

Per 09 §3, human review is triggered at:

| # | Trigger | Stage(s) | Mandatory? |
|---|---------|----------|-----------|
| 1 | Low confidence | MECHANISM_VALIDATION, TRANSLATIONAL_REVIEW | Conditional (EL-05 threshold) |
| 2 | Engine disagreement | EVIDENCE_REVIEW, RANKING | Conditional (RL-04 threshold) |
| 3 | High-value candidate | TRANSLATIONAL_REVIEW, SCIENTIFIC_REVIEW | Conditional |
| 4 | Novel mechanism with weak evidence | MECHANISM_VALIDATION | Yes |
| 5 | Safety concern | EXPERIMENTAL_READINESS | Yes |
| 6 | Population vulnerability | Any stage | Yes |
| 7 | Publication | GO, COMPLETE | Yes (QG-11, QG-12) |
| 8 | Policy exception | Any stage | Yes |
| 9 | Repeated revision | REVISE (RL-02) | Yes |
| 10 | Cost escalation | Any stage (WL-05/RS-04) | Yes |

---

## 9. Routing Precedence

When multiple routing actions are valid, the Stage Router applies this precedence:

```
1. KILL           (highest — safety or fatal failure always takes precedence)
2. ESCALATE       (human-in-the-loop required)
3. HOLD           (external dependency)
4. REVISE         (recoverable with strategy change)
5. GO/PROMOTE     (lowest — only when all gates pass)
```

If both KILL and ESCALATE are valid, KILL takes precedence but the kill rationale is escalated for human confirmation per 06 QG-11.

---

## 10. Implementation Pseudo-Logic

The Stage Router SHALL implement the following deterministic function:

```python
def route(current_state: Stage, gate_results: dict[str, bool],
          failure_class: FailureClass | None, policy: PolicyConfig) -> Transition:

    # 1. Evaluate exit gates for current state
    exit_gates = GATE_BINDING[current_state]["exit_gates"]
    all_passed = all(gate_results[g] for g in exit_gates)

    # 2. If all exit gates pass → promote
    if all_passed and failure_class is None:
        return Transition(next_state=ALLOWED_TRANSITIONS[current_state][0],
                         reason="all_gates_pass")

    # 3. If failure → map to action
    if failure_class:
        action = FAILURE_ACTION_MAP[failure_class]
        return Transition(next_state=action.target_state,
                         reason=failure_class,
                         strategy=action.revision_strategy)

    # 4. If gate failure without failure class → determine from gate
    for gate in exit_gates:
        if not gate_results[gate]:
            action = GATE_FAILURE_MAP[gate]
            return Transition(next_state=action.target_state,
                             reason=f"gate_{gate}_fail",
                             strategy=action.revision_strategy)

    # 5. Fallback (should not reach)
    return Transition(next_state=Stage.HOLD, reason="unresolved")
```

The function is pure — no side effects, no external calls, no subjective branching. All decision tables are loaded from this artifact.

---

## 11. Compliance Verification

| Requirement | Status |
|------------|--------|
| Every lifecycle state has entry conditions | ✅ 15/15 |
| Every lifecycle state has exit gates | ✅ 12/15 (GO, REVISE, HOLD, KILL, COMPLETE are transitional/terminal) |
| Every lifecycle state has allowed transitions | ✅ 15/15 — identical to 05 |
| Every lifecycle state has failure responses | ✅ 15/15 |
| Every lifecycle state has escalation owner | ✅ 15/15 |
| Every lifecycle state has human review flag | ✅ 15/15 |
| Every quality gate has a stage binding | ✅ 12/12 (see §3) |
| Every failure class maps to a deterministic action | ✅ 14/14 (see §5) |
| Routing is deterministic from state + gates + policy + failure | ✅ See §10 |
| No new lifecycle states introduced | ✅ |
| No quality gate modifications | ✅ |
| No architecture redesign | ✅ |

---

## 12. Contradiction Report

**No contradictions found.** All mappings are consistent with:

- 05 §"Allowed Transitions" — all transitions preserved exactly
- 06 §"Gate Failure Actions" — all gate failure actions respected
- 09 §"Human-in-the-Loop Triggers" — all 10 triggers mapped to stages
- 10 §"Failure Classes and Default Actions" — all 14 failure classes mapped deterministically
- 15 §"Enforcement Architecture" — WL, RL, EL, HL limits integrated into routing
- 03 §"Organization" — all stage owners match approved team hierarchy

**Potential tension noted (not a contradiction):** QG-07 (Cross-Engine Consistency) is evaluated at EVIDENCE_REVIEW (entry gate to MECHANISM_VALIDATION) and re-evaluated at RANKING. At EVIDENCE_REVIEW, failure triggers REVISE or ESCALATE. At RANKING, failure is documented but does not block progression to SCIENTIFIC_REVIEW. This is intentional — the Aggregation Team surfaces conflicts for human resolution; it does not resolve them. If this dual behavior is contested, it should be resolved by the Planning Manager, not by modifying this artifact unilaterally.
