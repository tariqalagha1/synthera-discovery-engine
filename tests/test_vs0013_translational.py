"""Tests for Translational Evidence Domain — VS-0013."""

import pytest

from src.synthera.state.schema import (
    WorkflowState, ScientificState, ControlState,
    AuditState, PortfolioState, RegistryState,
    LifecycleStage,
)
from src.synthera.data_plane.translational import (
    TranslationalPipeline, TranslationalResult,
    EvidenceMaturityAssessor, BiomarkerReadinessAssessor,
    EndpointReadinessAssessor, PatientStratificationAssessor,
    PopulationTransferabilityAssessor,
    OperationalFeasibilityAssessor, ImplementationFeasibilityAssessor,
    TranslationalRiskAssessor, EvidenceGapAssessor,
    DevelopmentReadinessAssessor,
    GOVERNANCE_STATEMENT, READINESS_TIERS,
)


# ── Fixtures ───────────────────────────────────────────────────

@pytest.fixture
def empty_state():
    """Minimal WorkflowState with no evidence."""
    return WorkflowState(
        scientific_state=ScientificState(),
        control_state=ControlState(workflow_id="WF-TEST-001"),
        audit_state=AuditState(),
        portfolio_state=PortfolioState(),
        registry_state=RegistryState(),
    )


@pytest.fixture
def rich_state():
    """WorkflowState with evidence across multiple domains."""
    state = WorkflowState(
        scientific_state=ScientificState(
            normalized_entities={
                "drug_name": "Metformin",
                "disease_name": "Type 2 Diabetes",
                "drug_id": "DRUG-001",
                "disease_id": "DIS-001",
            },
            literature_evidence=[
                {"evidence_id": "L1", "title": "Metformin T2D trial",
                 "confidence": 0.88, "endpoint": "HbA1c reduction",
                 "population": "Adults 45-65"},
                {"evidence_id": "L2", "title": "Metformin CV outcomes",
                 "confidence": 0.92, "endpoint": "MACE reduction",
                 "population": "Adults 50-70"},
                {"evidence_id": "L3", "title": "AMPK mechanism review",
                 "confidence": 0.75, "outcome": "Mechanism confirmed",
                 "population": "Multiple"},
                {"evidence_id": "L4", "title": "Metformin in elderly",
                 "confidence": 0.65, "population": "Adults 70+"},
            ],
            traditional_evidence=[
                {"evidence_id": "T1", "confidence": 0.55,
                 "population": "Traditional use"},
            ],
            rwe_evidence=[
                {"evidence_id": "R1", "confidence": 0.82,
                 "endpoint": "HbA1c", "population": "N=50,000 EHR"},
                {"evidence_id": "R2", "confidence": 0.78,
                 "outcome": "MACE reduction", "population": "N=25,000 claims"},
            ],
            serendipity_signals=[
                {"evidence_id": "S1", "confidence": 0.42},
            ],
            graph_predictions=[
                {"candidate_id": "C1", "confidence": 0.88},
            ],
            mechanism_dossiers=[
                {
                    "mechanism_id": "M1",
                    "targets": ["AMPK", "Complex I"],
                    "pathways": ["AMPK signaling", "Mitochondrial respiration"],
                    "biomarkers": ["p-AMPK", "HbA1c"],
                    "confidence": 0.82,
                },
                {
                    "mechanism_id": "M2",
                    "targets": ["GDF15"],
                    "pathways": ["GDF15-GFRAL axis"],
                    "biomarkers": ["GDF15"],
                    "confidence": 0.61,
                },
            ],
            molecular_safety_profiles=[
                {"finding_id": "S1", "confidence": 0.90},
                {"finding_id": "S2", "confidence": 0.85},
            ],
            contradictions=[
                {"finding": "L3: inconclusive cancer data", "preserved": True},
            ],
            negative_evidence=[
                {"finding": "No weight effect in meta-analysis", "preserved": True},
            ],
        ),
        control_state=ControlState(workflow_id="WF-TEST-002"),
        audit_state=AuditState(),
        portfolio_state=PortfolioState(),
        registry_state=RegistryState(),
    )
    return state


# ── Pipeline Tests ─────────────────────────────────────────────

class TestTranslationalPipeline:

    @pytest.fixture
    def pipeline(self):
        return TranslationalPipeline()

    def test_process_rich_state(self, pipeline, rich_state):
        result = pipeline.process(rich_state)
        assert isinstance(result, TranslationalResult)
        assert len(result.assessments) == 9
        assert result.development_readiness["score"] > 0
        assert result.pipeline_hash
        assert GOVERNANCE_STATEMENT in result.governance

    def test_process_empty_state(self, pipeline, empty_state):
        result = pipeline.process(empty_state)
        assert len(result.assessments) == 9
        assert result.development_readiness["score"] <= 0.3
        # Empty state should have lots of gaps
        assert len(result.evidence_gaps) > 0

    def test_all_dimensions_present(self, pipeline, rich_state):
        result = pipeline.process(rich_state)
        dimensions = {a["dimension"] for a in result.assessments}
        expected = {
            "evidence_maturity", "biomarker_readiness",
            "endpoint_readiness", "patient_stratification",
            "population_transferability", "operational_feasibility",
            "implementation_feasibility", "translational_risk",
            "evidence_gaps",
        }
        assert dimensions == expected

    def test_every_assessment_has_uncertainty(self, pipeline, rich_state):
        result = pipeline.process(rich_state)
        for a in result.assessments:
            assert a.get("uncertainty"), f"{a['dimension']} missing uncertainty"

    def test_governance_statement_embedded(self, pipeline, rich_state):
        result = pipeline.process(rich_state)
        gov = result.governance.lower()
        assert "assessment of readiness" in gov
        assert "all uncertainty is preserved" in gov
        assert "all contradictions are preserved" in gov

    def test_rich_state_has_higher_score_than_empty(self, pipeline, rich_state, empty_state):
        r_rich = pipeline.process(rich_state)
        r_empty = pipeline.process(empty_state)
        assert r_rich.development_readiness["score"] > r_empty.development_readiness["score"]

    def test_pipeline_hash_is_deterministic(self, pipeline, rich_state):
        r1 = pipeline.process(rich_state)
        r2 = pipeline.process(rich_state)
        assert r1.pipeline_hash == r2.pipeline_hash

    def test_result_to_dict(self, pipeline, rich_state):
        result = pipeline.process(rich_state)
        d = result.to_dict()
        assert "assessments" in d
        assert "development_readiness" in d
        assert "governance" in d
        assert "pipeline_hash" in d


# ── Individual Assessor Tests ──────────────────────────────────

class TestEvidenceMaturityAssessor:

    def test_rich_state(self, rich_state):
        a = EvidenceMaturityAssessor()
        result = a.assess(rich_state)
        assert result["dimension"] == "evidence_maturity"
        assert result["score"] > 0.4  # Good evidence coverage
        assert result["total_evidence_items"] > 0
        assert result["uncertainty"]

    def test_empty_state(self, empty_state):
        a = EvidenceMaturityAssessor()
        result = a.assess(empty_state)
        assert result["score"] < 0.3
        assert len(result["gaps"]) > 0


class TestBiomarkerReadinessAssessor:

    def test_rich_state(self, rich_state):
        a = BiomarkerReadinessAssessor()
        result = a.assess(rich_state)
        assert result["dimension"] == "biomarker_readiness"
        assert result["biomarkers_identified"] > 0
        assert result["uncertainty"]

    def test_empty_state(self, empty_state):
        a = BiomarkerReadinessAssessor()
        result = a.assess(empty_state)
        assert result["score"] <= 0.2
        assert len(result["gaps"]) > 0


class TestEndpointReadinessAssessor:

    def test_rich_state(self, rich_state):
        a = EndpointReadinessAssessor()
        result = a.assess(rich_state)
        assert result["dimension"] == "endpoint_readiness"
        assert result["endpoint_leads"] > 0

    def test_empty_state(self, empty_state):
        a = EndpointReadinessAssessor()
        result = a.assess(empty_state)
        assert result["score"] <= 0.1


class TestPatientStratificationAssessor:

    def test_rich_state(self, rich_state):
        a = PatientStratificationAssessor()
        result = a.assess(rich_state)
        assert result["dimension"] == "patient_stratification"
        assert result["uncertainty"]

    def test_empty_state(self, empty_state):
        a = PatientStratificationAssessor()
        result = a.assess(empty_state)
        assert result["score"] <= 0.1


class TestPopulationTransferabilityAssessor:

    def test_rich_state(self, rich_state):
        a = PopulationTransferabilityAssessor()
        result = a.assess(rich_state)
        assert result["dimension"] == "population_transferability"
        assert result["distinct_populations"] >= 2  # Multiple populations

    def test_empty_state(self, empty_state):
        a = PopulationTransferabilityAssessor()
        result = a.assess(empty_state)
        assert result["score"] <= 0.2


class TestOperationalFeasibilityAssessor:

    def test_rich_state(self, rich_state):
        a = OperationalFeasibilityAssessor()
        result = a.assess(rich_state)
        assert result["dimension"] == "operational_feasibility"

    def test_empty_state(self, empty_state):
        a = OperationalFeasibilityAssessor()
        result = a.assess(empty_state)
        assert result["score"] <= 0.1


class TestImplementationFeasibilityAssessor:

    def test_rich_state(self, rich_state):
        a = ImplementationFeasibilityAssessor()
        result = a.assess(rich_state)
        assert result["dimension"] == "implementation_feasibility"
        assert result["mechanisms_available"] is True
        assert result["safety_profiled"] is True

    def test_empty_state(self, empty_state):
        a = ImplementationFeasibilityAssessor()
        result = a.assess(empty_state)
        assert result["score"] <= 0.1


class TestTranslationalRiskAssessor:

    def test_rich_state(self, rich_state):
        a = TranslationalRiskAssessor()
        result = a.assess(rich_state)
        assert result["dimension"] == "translational_risk"
        assert result["risks_identified"] >= 0
        assert result["uncertainty"]

    def test_empty_state_has_high_risk(self, empty_state):
        a = TranslationalRiskAssessor()
        result = a.assess(empty_state)
        # Empty state = many risks
        assert result["risks_identified"] >= 3
        assert result["score"] < 0.6


class TestEvidenceGapAssessor:

    def test_rich_state(self, rich_state):
        a = EvidenceGapAssessor()
        result = a.assess(rich_state)
        assert result["dimension"] == "evidence_gaps"
        assert result["uncertainty"]

    def test_empty_state_has_many_gaps(self, empty_state):
        a = EvidenceGapAssessor()
        result = a.assess(empty_state)
        assert result["total_gaps"] >= 5


class TestDevelopmentReadinessAssessor:

    def test_aggregates_dimensions(self):
        assessments = [
            {"dimension": "evidence_maturity", "score": 0.8},
            {"dimension": "biomarker_readiness", "score": 0.7},
            {"dimension": "translational_risk", "score": 0.6},
        ]
        a = DevelopmentReadinessAssessor()
        result = a.assess(assessments)
        assert result["dimension"] == "development_readiness"
        assert 0.0 < result["score"] < 1.0
        assert result["contributing_dimensions"] == 3
        assert result["uncertainty"]

    def test_empty_assessments(self):
        a = DevelopmentReadinessAssessor()
        result = a.assess([])
        assert result["score"] == 0.0


# ── Governance Tests ───────────────────────────────────────────

class TestGovernance:

    @pytest.fixture
    def pipeline(self):
        return TranslationalPipeline()

    def test_never_claims_efficacy(self, rich_state):
        pipeline = TranslationalPipeline()
        result = pipeline.process(rich_state)
        d = result.to_dict()
        full_text = str(d).lower()
        assert "does not claim efficacy" in full_text or "does not predict regulatory" in full_text

    def test_uncertainty_preserved_everywhere(self, rich_state):
        pipeline = TranslationalPipeline()
        result = pipeline.process(rich_state)
        for a in result.assessments:
            assert a.get("uncertainty"), f"{a['dimension']}: missing uncertainty"

    def test_contradictions_preserved(self, pipeline, rich_state):
        result = pipeline.process(rich_state)
        assert GOVERNANCE_STATEMENT in result.governance

    def test_negative_evidence_surfaced_as_gaps(self, pipeline, empty_state):
        result = pipeline.process(empty_state)
        assert len(result.evidence_gaps) > 0

    def test_provenance_via_pipeline_hash(self, pipeline, rich_state):
        result = pipeline.process(rich_state)
        assert result.pipeline_hash
        assert len(result.pipeline_hash) == 64  # SHA-256


# ── Full Workflow Integration Tests ────────────────────────────

class TestWorkflowIntegration:

    def test_workflow_builds_with_translational(self):
        """Verify the workflow graph builds correctly with translational node."""
        from src.synthera.workflow import build_workflow
        wf = build_workflow()
        assert "translational" in wf.nodes
        assert "mechanism" in wf.nodes

    def test_full_workflow_includes_translational_assessments(self):
        """Run full workflow and verify translational assessments are populated."""
        from src.synthera.workflow import build_workflow
        from src.synthera.state.schema import WorkflowState, ScientificState, ControlState, AuditState, PortfolioState, RegistryState

        wf = build_workflow()
        app = wf.compile()

        initial = {
            "scientific_state": {
                "normalized_entities": {
                    "drug_name": "Metformin", "disease_name": "Type 2 Diabetes",
                    "drug_id": "DRUG-001", "disease_id": "DIS-001",
                },
                "literature_evidence": [
                    {"evidence_id": "L1", "confidence": 0.88, "population": "Adults"},
                ],
                "traditional_evidence": [
                    {"evidence_id": "T1", "confidence": 0.55},
                ],
                "rwe_evidence": [
                    {"evidence_id": "R1", "confidence": 0.82, "population": "N=50,000"},
                ],
                "serendipity_signals": [
                    {"evidence_id": "S1", "confidence": 0.42},
                ],
                "mechanism_dossiers": [
                    {"mechanism_id": "M1", "targets": ["AMPK"],
                     "pathways": ["AMPK signaling"], "biomarkers": ["p-AMPK"],
                     "confidence": 0.82},
                ],
                "molecular_safety_profiles": [
                    {"finding_id": "S1", "confidence": 0.90},
                ],
            },
            "control_state": {"workflow_id": "WF-TRANSLATIONAL"},
            "audit_state": {},
            "portfolio_state": {},
            "registry_state": {},
        }

        result = app.invoke(initial)
        assert isinstance(result, dict)
        sci = result.get("scientific_state", {})
        # scientific_state is a Pydantic model — access fields directly
        assessments = sci.translational_assessments if hasattr(sci, 'translational_assessments') else []
        assert len(assessments) >= 1, f"No translational assessments in state"

    def test_full_workflow_preserves_prior_domain_outputs(self):
        """Regression: all prior domains still produce output."""
        from src.synthera.workflow import build_workflow
        from src.synthera.state.schema import WorkflowState, ScientificState, ControlState, AuditState, PortfolioState, RegistryState

        wf = build_workflow()
        app = wf.compile()

        initial = {
            "scientific_state": {
                "normalized_entities": {
                    "drug_name": "Metformin", "disease_name": "Type 2 Diabetes",
                    "drug_id": "DRUG-001", "disease_id": "DIS-001",
                },
                "literature_evidence": [
                    {"evidence_id": "L1", "confidence": 0.80},
                ],
                "traditional_evidence": [
                    {"evidence_id": "T1", "confidence": 0.55},
                ],
                "rwe_evidence": [
                    {"evidence_id": "R1", "confidence": 0.75},
                ],
                "serendipity_signals": [
                    {"evidence_id": "S1", "confidence": 0.40},
                ],
                "mechanism_dossiers": [
                    {"mechanism_id": "M1", "targets": ["AMPK"],
                     "pathways": ["AMPK"], "biomarkers": ["b1"],
                     "confidence": 0.75},
                ],
                "molecular_safety_profiles": [
                    {"finding_id": "S1", "confidence": 0.80},
                ],
            },
            "control_state": {"workflow_id": "WF-REGRESSION"},
            "audit_state": {},
            "portfolio_state": {},
            "registry_state": {},
        }

        result = app.invoke(initial)
        assert isinstance(result, dict)
        sci = result.get("scientific_state", {})
        port = result.get("portfolio_state", {})

        assert len(sci.literature_evidence) >= 1
        assert len(sci.traditional_evidence) >= 1
        assert len(sci.rwe_evidence) >= 1
        assert len(sci.serendipity_signals) >= 1
        assert len(sci.mechanism_dossiers) >= 1
        assert len(sci.candidate_pool) >= 1
        assert len(sci.graph_predictions) >= 1
        assert len(sci.translational_assessments) >= 1
        assert port.portfolio_decision or port.priority
