# QUALITY GATES

All gates are binary.

## QG-01 Intake Completeness

Pass when the hypothesis includes drug or intervention, disease, rationale, source, and owner.

## QG-02 Normalization

Pass when all principal entities have canonical identifiers and unresolved mappings are documented.

## QG-03 Provenance

Pass when every material claim links to a source and extraction history.

## QG-04 Evidence Diversity

Pass when evidence is not dependent on one source, one model, or one evidence class unless explicitly approved.

## QG-05 Negative Evidence

Pass when negative, null, failed, and contradictory evidence has been actively searched and included.

## QG-06 Biological Plausibility

Pass when the proposed mechanism has a traceable target-pathway-disease rationale.

## QG-07 Cross-Engine Consistency

Pass when material disagreement is either resolved or explicitly escalated.

## QG-08 Safety

Pass when known and predicted risks are characterized and no non-mitigable rejection condition exists.

## QG-09 Reproducibility

Pass when the result can be recreated from stored inputs, versions, settings, and seeds where applicable.

## QG-10 Translational Feasibility

Pass when human exposure, population, biomarker, formulation, and study feasibility are addressed.

## QG-11 Human Scientific Approval

Pass when the authorized reviewer approves the candidate and rationale.

## QG-12 Publication Readiness

Pass when evidence, uncertainty, audit, conflicts, and limitations are complete.

## Gate Failure Actions

- Correctable contract failure → REVISE.
- Missing external evidence → HOLD.
- Irreproducible scientific result → REVISE or KILL.
- Non-mitigable safety risk → KILL.
- High-value unresolved conflict → ESCALATE.
