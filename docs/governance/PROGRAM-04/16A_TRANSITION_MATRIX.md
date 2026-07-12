# 16A — TRANSITION MATRIX

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 16A_TRANSITION_MATRIX  
**Version:** 1.0  
**Companion to:** 16_GATE_STAGE_MAPPING.md  

---

## State Transition Table

```
STATE             → TRANSITIONS              GATES CHECKED          FAILURE ROUTING
─────────────────────────────────────────────────────────────────────────────────────────
INTAKE            → NORMALIZATION            QG-01                  DATA_INSUFFICIENT → HOLD
                  → HOLD (on FAIL)           

NORMALIZATION     → DISCOVERY                QG-02                  SCHEMA_INVALID → REVISE
                  → REVISE (on FAIL)                                DATA_QUALITY_FAILURE → REVISE

DISCOVERY         → EVIDENCE_REVIEW          QG-03, QG-04, QG-05    PROVENANCE_MISSING → REVISE
                  → REVISE (on FAIL)                                EXECUTION_TIMEOUT → retry/REVISE
                  → HOLD (on COST)                                  COST_LIMIT_EXCEEDED → HOLD/KILL

EVIDENCE_REVIEW   → MECHANISM_VALIDATION     QG-03, QG-04, QG-05,   CROSS_ENGINE_CONFLICT → REVISE/ESCALATE
                  → REVISE (on FAIL)          QG-07                 CONTRADICTORY_EVIDENCE → REVISE
                  → HOLD (on DATA_INSUFF)                           DATA_INSUFFICIENT → HOLD

MECHANISM_VAL     → EXPERIMENTAL_READINESS   QG-06                  BIOL_PLAUSIBILITY_FAIL → REVISE/KILL
                  → REVISE (on FAIL)                                MODEL_LOW_CONFIDENCE → Human Review
                  → HOLD (pending human)
                  → KILL (no mechanism)

EXP_READINESS     → TRANSLATIONAL_REVIEW     QG-08, QG-09           SAFETY_REJECTION → KILL
                  → REVISE (on FAIL)                                REPRODUCIBILITY_FAIL → REVISE/KILL
                  → KILL (non-mitigable)

TRANSLATIONAL     → RANKING                  QG-10                  DATA_INSUFFICIENT → HOLD
                  → REVISE (on FAIL)                                MODEL_LOW_CONFIDENCE → Human Review
                  → HOLD (await data)
                  → KILL (no exposure)

RANKING           → SCIENTIFIC_REVIEW        QG-07, QG-09           CROSS_ENGINE_CONFLICT → proceed+document
                  → REVISE (repro FAIL)                             REPRODUCIBILITY_FAIL → REVISE

SCIENTIFIC_REVIEW → GO                       QG-11                  (human-driven)
                  → REVISE                   QG-11 FAIL
                  → HOLD                     QG-11 FAIL
                  → KILL                     QG-11 FAIL

GO                → COMPLETE                 QG-12                  POLICY_ABORT → REVISE

REVISE            → any prior stage          Strategy validated     POLICY_ABORT (WL-01) → KILL

HOLD              → prior stage              RL-03 timer            HUMAN_REVIEW_REQ (RL-03) → ESCALATE
                  → SCIENTIFIC_REVIEW       

KILL              → (terminal)               Kill conditions met    —

COMPLETE          → POST_MARKET_MONITORING   QG-12                  —

POST_MKT          → INTAKE                   New signal             —
```

## Gate Coverage Per Stage

| Stage | Gates Evaluated | Count |
|-------|----------------|-------|
| INTAKE | QG-01 | 1 |
| NORMALIZATION | QG-02 | 1 |
| DISCOVERY | QG-03, QG-04, QG-05 | 3 |
| EVIDENCE_REVIEW | QG-03, QG-04, QG-05, QG-07 | 4 |
| MECHANISM_VALIDATION | QG-06 | 1 |
| EXPERIMENTAL_READINESS | QG-08, QG-09 | 2 |
| TRANSLATIONAL_REVIEW | QG-10 | 1 |
| RANKING | QG-07, QG-09 | 2 |
| SCIENTIFIC_REVIEW | QG-11 | 1 |
| GO | QG-12 | 1 |

## Continuous Gates

These gates are evaluated at multiple stages:

| Gate | Stages |
|------|--------|
| QG-03 Provenance | DISCOVERY, EVIDENCE_REVIEW, MECHANISM_VALIDATION, SCIENTIFIC_REVIEW |
| QG-04 Evidence Diversity | DISCOVERY, EVIDENCE_REVIEW, MECHANISM_VALIDATION, SCIENTIFIC_REVIEW |
| QG-05 Negative Evidence | DISCOVERY, EVIDENCE_REVIEW, MECHANISM_VALIDATION, SCIENTIFIC_REVIEW |
| QG-07 Cross-Engine Consistency | EVIDENCE_REVIEW, RANKING, SCIENTIFIC_REVIEW |
| QG-09 Reproducibility | EXPERIMENTAL_READINESS, TRANSLATIONAL_REVIEW, RANKING, SCIENTIFIC_REVIEW |
