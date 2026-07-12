# FAILURE AND REVISION POLICY

## Failure Classes and Default Actions

| Failure | Default Action |
|---|---|
| DATA_INSUFFICIENT | HOLD or Broaden Search |
| DATA_QUALITY_FAILURE | REVISE |
| SCHEMA_INVALID | REJECT artifact and retry |
| PROVENANCE_MISSING | REVISE |
| MODEL_LOW_CONFIDENCE | Confidence Refinement or Human Review |
| BIOLOGICAL_PLAUSIBILITY_FAILURE | Mechanism Reframing or KILL |
| SAFETY_REJECTION | KILL unless approved mitigation exists |
| CROSS_ENGINE_CONFLICT | Conflict Review |
| CONTRADICTORY_EVIDENCE | Evidence Diversification |
| REPRODUCIBILITY_FAILURE | REVISE or KILL |
| EXECUTION_TIMEOUT | bounded retry |
| COST_LIMIT_EXCEEDED | HOLD or terminate |
| POLICY_ABORT | terminate |
| HUMAN_REVIEW_REQUIRED | escalate |

## Revision Record

Each revision must record:

- failed assumption.
- evidence gap.
- new strategy.
- changed parameters.
- expected information gain.
- maximum attempts.
- return stage.
- success criterion.

## Anti-Loop Rules

- No identical strategy may run twice without new evidence.
- No candidate may exceed the configured loop limit.
- No loop may continue solely because of prior investment.
- A revision must produce measurable information gain.
