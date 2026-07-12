# 15A — GOVERNANCE LIMIT DEPENDENCY MAP

**Program:** Discovery Engine (PROGRAM-04)  
**Document ID:** 15A_LIMIT_DEPENDENCY_MAP  
**Version:** 1.0  
**Companion to:** 15_GOVERNANCE_LIMITS.md  
**Purpose:** Map every governance limit to its architectural source and downstream enforcement target

---

## Source Artifact → Limit Mapping

Shows how each named governance requirement in 00 §"Governance Limits" is implemented by a quantified limit in 15.

| 00 Requirement | 15 Limit ID | Name | Value |
|---------------|-------------|------|-------|
| Maximum loop count | WL-01 | Maximum workflow loops | 5 loops |
| Maximum retries per node | WL-02 | Maximum retries per node | 3 retries |
| Maximum runtime | WL-04 | Maximum workflow runtime | 24 hours |
| Maximum cost | WL-05 / RS-04 | Maximum workflow execution cost | $500 |
| Checkpoint frequency | AL-03 | Maximum checkpoint count | 5 checkpoints |
| Evidence completeness threshold | EL-03 | Minimum provenance coverage | 100% |
| Evidence diversity threshold | EL-02 | Minimum evidence diversity | 2 classes / 3 sources |
| Minimum provenance coverage | EL-03 | Minimum provenance coverage | 100% |
| Maximum acceptable evidence age by domain | EL-01 | Maximum evidence age by class | Per-class (0–10 years) |
| Minimum reproducibility score | EL-04 | Minimum reproducibility score | 0.70 |
| Mandatory contradiction review | RL-04 | Maximum unresolved contradictions | 3 |
| Mandatory negative evidence review | (QG-05) | Negative evidence gate | Binary PASS/FAIL |

## Limit → Failure Class Mapping

Maps each limit violation to the deterministic failure action defined in 10.

| 15 Limit ID | Violation Maps To | 10 Failure Class | Default Action |
|-------------|-------------------|------------------|----------------|
| WL-01 | Loop limit exceeded | POLICY_ABORT | Terminate |
| WL-02 | Per-node retries exhausted | EXECUTION_TIMEOUT | Bounded retry (exhausted → escalate) |
| WL-03 | Workflow retries exhausted | EXECUTION_TIMEOUT | Escalate |
| WL-04 | Runtime exceeded | EXECUTION_TIMEOUT | Bounded retry |
| WL-05 / RS-04 | Cost exceeded | COST_LIMIT_EXCEEDED | HOLD or terminate |
| RL-01 | Strategy exhausted | POLICY_ABORT | Terminate |
| RL-02 | Candidate revision limit | POLICY_ABORT | KILL |
| RL-03 | HOLD timeout | HUMAN_REVIEW_REQUIRED | Escalate |
| RL-04 | Contradiction threshold | CROSS_ENGINE_CONFLICT | Conflict review → escalate |
| EL-01 | Evidence aged out | DATA_QUALITY_FAILURE | Flag (soft) |
| EL-02 | Diversity insufficient | DATA_INSUFFICIENT | REVISE (Broaden Search) |
| EL-03 | Provenance missing | PROVENANCE_MISSING | REVISE |
| EL-04 | Not reproducible | REPRODUCIBILITY_FAILURE | REVISE or KILL |
| EL-05 | Confidence too low | MODEL_LOW_CONFIDENCE | Human review |

## Limit → Quality Gate Mapping

| 15 Limit ID | Binds to Gate | Gate Name |
|-------------|--------------|-----------|
| EL-01 | QG-04 | Evidence Diversity |
| EL-02 | QG-04 | Evidence Diversity |
| EL-03 | QG-03 | Provenance |
| EL-04 | QG-09 | Reproducibility |
| EL-05 | QG-06 | Biological Plausibility |
| RL-04 | QG-07 | Cross-Engine Consistency |

## Limit → Lifecycle Stage Mapping

| 15 Limit ID | Evaluated At Stage |
|-------------|-------------------|
| WL-01—WL-06, RS-01—RS-05 | Every stage (continuous enforcement) |
| RL-01, RL-02 | SCIENTIFIC_REVIEW → REVISE transitions |
| RL-03 | HOLD state (continuous timer) |
| RL-04 | EVIDENCE_REVIEW, RANKING |
| EL-01, EL-02, EL-03 | EVIDENCE_REVIEW |
| EL-04 | Any artifact-producing stage |
| EL-05 | SCIENTIFIC_REVIEW |
| AL-01—AL-04 | Every artifact write |
| HL-01—HL-03 | SCIENTIFIC_REVIEW, COMPLETE |

## Cross-Reference Matrix

```
                    00  05  06  09  10  13
WL-01 Max loops     ✓   —   —   —   ✓   ✓
WL-02 Retries/node  —   —   —   ✓   ✓   ✓
WL-03 Retries/wf    —   —   —   ✓   ✓   ✓
WL-04 Max runtime   —   —   —   —   ✓   ✓
WL-05 Max cost      —   ✓   —   —   ✓   ✓
WL-06 Concurrent    —   —   —   —   —   —
RL-01 Rev/strategy  —   —   —   —   ✓   —
RL-02 Rev/candidate —   ✓   —   —   ✓   —
RL-03 Max HOLD      —   —   —   ✓   —   —
RL-04 Contradictions—   —   ✓   ✓   —   —
EL-01 Evidence age  ✓   —   ✓   —   —   —
EL-02 Diversity     —   —   ✓   —   —   —
EL-03 Provenance    —   —   ✓   —   —   —
EL-04 Repro score   —   —   ✓   —   —   —
EL-05 Confidence    —   —   ✓   ✓   —   —
AL-01—AL-04         —   —   —   —   —   ✓
HL-01—HL-03         —   —   ✓   ✓   —   —
RS-01—RS-06         —   —   —   —   —   ✓
```

**Key:** ✓ = limit derives from or is required by this artifact.
