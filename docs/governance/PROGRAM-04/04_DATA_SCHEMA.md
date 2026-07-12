# DATA SCHEMA

## 1. Core Entities

### Drug

Fields:

- drug_id
- canonical_name
- synonyms
- approval_status
- marketed_indications
- mechanism_summary
- targets
- formulations
- routes
- known_safety_profile
- source_references

### Disease

- disease_id
- canonical_name
- synonyms
- ontology_ids
- phenotype_summary
- pathways
- populations
- severity
- unmet_need

### Candidate

- candidate_id
- drug_id
- disease_id
- hypothesis_type
- proposed_mechanism
- population
- dose_hypothesis
- route_hypothesis
- formulation_hypothesis
- combination_hypothesis
- lifecycle_state
- owner
- created_at
- version

### Evidence

- evidence_id
- evidence_type
- source_type
- source_uri
- citation
- publication_date
- population
- intervention
- comparator
- outcome
- support_direction
- evidence_strength
- quality_score
- bias_flags
- provenance
- extracted_by
- verified_by

### Mechanism

- mechanism_id
- targets
- pathways
- biological_processes
- disease_link
- drug_link
- confidence
- supporting_evidence
- contradicting_evidence
- biomarkers

### SafetyFinding

- finding_id
- drug_id
- population
- organ_system
- severity
- reversibility
- exposure_relation
- source
- confidence
- regulatory_status

### Decision

- decision_id
- candidate_id
- decision_type
- authority
- reason
- evidence_ids
- policy_ids
- previous_state
- new_state
- timestamp

## 2. Persistent Workflow State

```json
{
  "scientific_state": {},
  "control_state": {},
  "audit_state": {},
  "portfolio_state": {},
  "registry_state": {}
}
```

## 3. Scientific State Minimum Fields

- input_context
- normalized_entities
- literature_evidence
- traditional_evidence
- natural_product_evidence
- rwe_evidence
- serendipity_signals
- candidate_pool
- graph_predictions
- mechanism_dossiers
- molecular_safety_profiles
- translational_assessments
- negative_evidence
- contradictions
- rankings
- reports

## 4. Control State Minimum Fields

- workflow_id
- stage
- strategy
- retry_count
- loop_count
- execution_budget
- cost_used
- gate_results
- stop_conditions
- hold_reasons
- escalation_status
- route_history

## 5. Audit State Minimum Fields

- events
- model_versions
- engine_versions
- dataset_versions
- input_hashes
- artifact_hashes
- human_actions
- checkpoint_ids
- policy_versions

## 6. Portfolio State Minimum Fields

- priority
- scientific_value
- feasibility
- safety_risk
- commercial_relevance
- resource_estimate
- strategic_fit
- dependencies
- portfolio_decision

## 7. Registry State Minimum Fields

- discovery_entries
- repurposing_entries
- mechanism_entries
- negative_evidence_entries
- failure_entries
- contradiction_entries
- reproducibility_entries
- population_signal_entries

## 8. Schema Rules

- Every entity has a stable identifier.
- Every artifact has a version.
- Every evidence item has provenance.
- Every score includes method and uncertainty.
- Every candidate includes negative and contradictory evidence sections.
- Every state update is append-audited.
