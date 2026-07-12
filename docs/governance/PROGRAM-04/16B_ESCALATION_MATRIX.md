# 16B — ESCALATION MATRIX

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 16B_ESCALATION_MATRIX  
**Version:** 1.0  
**Companion to:** 16_GATE_STAGE_MAPPING.md  

---

## Escalation Targets

### Human Scientific Authority

| Trigger | Stage(s) | SLA | Auto/Manual |
|---------|----------|-----|-------------|
| RL-04 threshold (≥3 contradictions) | EVIDENCE_REVIEW | 72h (HL-01) | Auto |
| RL-03 HOLD timeout (30 days) | HOLD | 72h (HL-01) | Auto |
| Safety concern | EXPERIMENTAL_READINESS | 72h (HL-01) | Auto |
| Novel mechanism + weak evidence | MECHANISM_VALIDATION | 72h (HL-01) | Auto |
| Population vulnerability | Any | 72h (HL-01) | Auto |
| High-value unresolved conflict | EVIDENCE_REVIEW, RANKING | 72h (HL-01) | Auto |
| Publication (QG-11, QG-12) | SCIENTIFIC_REVIEW, GO | 72h (HL-01) | Manual trigger |

### Planning Manager

| Trigger | Stage(s) | SLA | Auto/Manual |
|---------|----------|-----|-------------|
| WL-02 retries exhausted per node | Any | 24h (HL-02) | Auto |
| RL-01 strategy revisions exhausted | REVISE | 24h (HL-02) | Auto |
| Data insufficiency pattern | DISCOVERY, TRANSLATIONAL_REVIEW | 24h (HL-02) | Auto |
| Cross-engine conflicts | EVIDENCE_REVIEW | 24h (HL-02) | Auto |

### Program Director

| Trigger | Stage(s) | SLA | Auto/Manual |
|---------|----------|-----|-------------|
| Repeated revision (RL-02) | REVISE | 24h (HL-02) | Auto |
| Cost escalation (WL-05/RS-04) | Any | 24h (HL-02) | Auto |
| Policy exception | Any | 24h (HL-02) | Auto |
| WL-01 loop limit exhausted | REVISE | 24h (HL-02) | Auto |

## Escalation Flow

```
Stage Executing
    │
    ├── Failure detected
    │       │
    │       ├── Retryable? (WL-02 limit)
    │       │       └── YES → retry (bounded, silent)
    │       │
    │       ├── Revisable? (RL-01 limit)
    │       │       └── YES → REVISE with strategy change
    │       │
    │       ├── Escalation trigger?
    │       │       ├── RL-04 / safety / novel mechanism → Human Scientific Authority (72h)
    │       │       ├── WL-02 exhausted / RL-01 exhausted → Planning Manager (24h)
    │       │       └── WL-01 / RL-02 / cost / policy → Program Director (24h)
    │       │
    │       └── Kill condition?
    │               └── YES → KILL (archive all evidence)
    │
    └── All gates pass → promote to next stage
```

## Escalation Record

Every escalation SHALL record in audit state:

| Field | Value |
|-------|-------|
| escalation_id | UUID |
| workflow_id | reference |
| candidate_id | reference |
| source_stage | lifecycle state |
| trigger | escalation trigger name |
| target_authority | Human Scientific Authority / Planning Manager / Program Director |
| context | gate results, failure class, evidence summary |
| escalated_at | timestamp |
| sla_deadline | timestamp + HL-01 or HL-02 |
| response | (populated on resolution) |
| resolved_at | timestamp |
