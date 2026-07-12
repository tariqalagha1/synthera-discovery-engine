# ARTIFACT CONTRACTS

## Common Envelope

Every artifact must contain:

- artifact_id
- artifact_type
- schema_version
- workflow_id
- candidate_id
- producer_team
- producer_agent
- created_at
- input_artifact_ids
- engine_versions
- source_references
- confidence
- uncertainty
- limitations
- validation_status
- artifact_hash

## Required Artifacts

### `intake_hypothesis.json`

Owner: Intake Control Node (Control Plane)

### `normalized_context.json`

Owner: TDC Data Team

### `evidence_map.json`

Owner: Literature Intelligence Team

### `traditional_evidence.json`

Owner: Ethnomedicine Team

### `candidate_pool.json`

Owner: TDC Data Team

### `rwe_signals.json`

Owner: RWE Team

### `serendipity_signals.json`

Owner: Serendipity Team

### `graph_predictions.json`

Owner: TxGNN Team

### `mechanism_dossier.json`

Owner: Mechanism Discovery Team

### `molecular_safety_profile.json`

Owner: DeepChem Team

### `translational_readiness.json`

Owner: Translational Evidence Team

### `ranked_candidates.json`

Owner: Aggregation Team

### `quality_gate_report.json`

Owner: Quality and Contract Team

### `portfolio_decision.json`

Owner: Portfolio Governance Team

### `scientific_review.json`

Owner: Human Scientific Authority

### `final_evidence_package.json`

Owner: Publishing Node (Control Plane)

### `audit_event.json`

Owner: Audit and Registry Team

### `registry_update.json`

Owner: Audit and Registry Team

## Contract Rules

- Producers may create new versions but may not overwrite history.
- Consumers reject schema-invalid artifacts.
- No artifact may omit uncertainty.
- No final artifact may omit negative evidence.
- No artifact may claim clinical efficacy from model output alone.
