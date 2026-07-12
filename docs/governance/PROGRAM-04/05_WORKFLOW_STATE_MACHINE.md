# WORKFLOW STATE MACHINE

## States

### INTAKE

Create hypothesis record and validate minimum input.

### NORMALIZATION

Normalize disease, drug, target, population, and ontology identifiers.

### DISCOVERY

Run literature, ethnomedicine, TDC, RWE, and serendipity discovery paths.

### EVIDENCE_REVIEW

Assess evidence quality, diversity, age, provenance, and contradictions.

### MECHANISM_VALIDATION

Evaluate target, pathway, biomarker, and biological plausibility.

### EXPERIMENTAL_READINESS

Assess molecular properties, ADMET, toxicity, dose, exposure, and testability.

### TRANSLATIONAL_REVIEW

Assess human relevance, population selection, biomarkers, and development feasibility.

### RANKING

Aggregate evidence and rank candidates.

### SCIENTIFIC_REVIEW

Apply quality gates and human scientific review.

### GO

Approved for the next governed development stage.

### REVISE

Return to a prior state with a changed strategy.

### HOLD

Pause pending evidence, resources, or policy resolution.

### KILL

Terminate the candidate while preserving all evidence and rationale.

### COMPLETE

Close the program outcome and publish approved artifacts.

### POST_MARKET_MONITORING

Monitor approved or marketed drugs for new signals.

## Allowed Transitions

- INTAKE → NORMALIZATION
- NORMALIZATION → DISCOVERY
- DISCOVERY → EVIDENCE_REVIEW
- EVIDENCE_REVIEW → MECHANISM_VALIDATION
- MECHANISM_VALIDATION → EXPERIMENTAL_READINESS
- EXPERIMENTAL_READINESS → TRANSLATIONAL_REVIEW
- TRANSLATIONAL_REVIEW → RANKING
- RANKING → SCIENTIFIC_REVIEW
- SCIENTIFIC_REVIEW → GO | REVISE | HOLD | KILL
- GO → COMPLETE or downstream development program
- REVISE → any authorized prior stage
- HOLD → prior stage or SCIENTIFIC_REVIEW
- KILL → registry update
- COMPLETE → POST_MARKET_MONITORING when applicable
- POST_MARKET_MONITORING → INTAKE for a new hypothesis

## Revision Conditions

Revision must:

- Change strategy.
- Identify failed assumption.
- Set a new bounded objective.
- define a maximum loop count.
- preserve prior results.
- specify expected evidence gain.

## Kill Conditions

- Unacceptable safety.
- No plausible exposure.
- Irreproducible signal.
- Strong contradictory evidence.
- No meaningful unmet need.
- Policy violation.
- Cost exceeds value.
- Repeated revision without information gain.
