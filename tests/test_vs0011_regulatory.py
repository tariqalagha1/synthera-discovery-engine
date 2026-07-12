"""E2E test for VS-0011 — Regulatory Intelligence and Development Strategy."""
import pytest
from synthera.state.schema import WorkflowState
from synthera.enterprise.regulatory import (
    RegulatoryPipeline, RegulatoryPathwayEngine, EvidenceGapAnalyzer,
    StudyRecommendationEngine, ExclusivityStrategyEngine,
    GeographyStrategyEngine, SubmissionReadinessEngine,
    DevelopmentTimelineEngine, RegulatoryAggregationEngine,
    RegulatoryAgency, RegulatoryPathway, DevelopmentPhase,
)


def _build_state() -> WorkflowState:
    state = WorkflowState()
    sci = state.scientific_state
    sci.normalized_entities = {"drug_name": "metformin", "drug_id": "DB00331",
                               "disease_name": "type 2 diabetes", "disease_id": "DOID:9352"}
    sci.candidate_pool = [{"candidate_id": "C1", "drug_id": "DB00331",
                           "hypothesis_type": "drug_repurposing", "confidence": 0.85}]
    sci.molecular_safety_profiles = [{"safety_score": 0.85, "toxicity_flags": []}]
    sci.mechanism_dossiers = [{"targets": ["AMPK"], "pathways": ["AMPK signaling"],
                               "confidence": {"adjusted_score": 0.68}}]
    sci.graph_predictions = [{"pathway": "AMPK-mTOR"}]
    state.portfolio_state.strategic_fit = "STRONG"
    return state


@pytest.fixture
def state():
    return _build_state()


@pytest.fixture
def pipeline():
    return RegulatoryPipeline()


class TestPathwayEngine:
    def test_repurposing_pathway(self, state):
        engine = RegulatoryPathwayEngine()
        result = engine.analyze(state, RegulatoryAgency.FDA)
        assert result["is_repurposing"]
        assert result["primary_pathway"] == RegulatoryPathway.FIFTYFIVE_B_TWO.value

    def test_fda_expedited(self, state):
        engine = RegulatoryPathwayEngine()
        result = engine.analyze(state, RegulatoryAgency.FDA)
        pathways = [p["pathway"] for p in result["pathways"]]
        assert RegulatoryPathway.ACCELERATED_APPROVAL.value in pathways

    def test_ema_conditional(self, state):
        engine = RegulatoryPathwayEngine()
        result = engine.analyze(state, RegulatoryAgency.EMA)
        pathways = [p["pathway"] for p in result["pathways"]]
        assert RegulatoryPathway.CONDITIONAL_APPROVAL.value in pathways


class TestEvidenceGaps:
    def test_all_phases_have_gaps(self, state):
        engine = EvidenceGapAnalyzer()
        result = engine.analyze(state)
        assert result["total_gaps"] > 0
        assert len(result["gaps"]) >= 3  # at least 3 phases have gaps


class TestStudyRecommendations:
    def test_recommends_studies(self, state):
        gap_engine = EvidenceGapAnalyzer()
        gaps = gap_engine.analyze(state)
        engine = StudyRecommendationEngine()
        result = engine.recommend(state, gaps, RegulatoryAgency.FDA)
        assert result["total_studies"] > 0


class TestExclusivity:
    def test_repurposing_exclusivity(self, state):
        engine = ExclusivityStrategyEngine()
        result = engine.analyze(state)
        types = [o["type"] for o in result["opportunities"]]
        assert "NCI_3_YEAR" in types  # repurposing = new clinical investigation


class TestGeography:
    def test_prioritize(self, state):
        engine = GeographyStrategyEngine()
        result = engine.prioritize(state)
        assert len(result["strategy"]) == 3  # 3 waves
        assert result["recommended_primary"].startswith("FDA")


class TestSubmissionReadiness:
    def test_all_modules(self, state):
        gap_engine = EvidenceGapAnalyzer()
        gaps = gap_engine.analyze(state)
        engine = SubmissionReadinessEngine()
        result = engine.assess(state, gaps)
        assert result["total_modules"] == 5
        assert result["readiness_assessment"] in ("NEAR_READY", "SIGNIFICANT_GAPS", "SUBMISSION_READY")


class TestTimeline:
    def test_all_phases(self, state):
        gap_engine = EvidenceGapAnalyzer()
        gaps = gap_engine.analyze(state)
        study_engine = StudyRecommendationEngine()
        studies = study_engine.recommend(state, gaps, RegulatoryAgency.FDA)
        path_engine = RegulatoryPathwayEngine()
        pathways = path_engine.analyze(state, RegulatoryAgency.FDA)

        engine = DevelopmentTimelineEngine()
        result = engine.generate(state, studies, pathways, RegulatoryAgency.FDA)
        assert len(result["phases"]) == 6
        assert result["total_development_years"] > 0


class TestPipeline:
    def test_full_pipeline(self, state, pipeline):
        result = pipeline.process(state, RegulatoryAgency.EMA)
        assert result.pipeline_hash
        assert result.pathways["target_agency"] == "EMA"
        assert result.evidence_gaps["total_gaps"] > 0
        assert result.studies["total_studies"] > 0
        assert result.exclusivity["total_opportunities"] > 0
        assert result.timeline["total_development_years"] > 0
        assert result.strategy["submission_readiness"]

    def test_different_agencies(self, state):
        pipe = RegulatoryPipeline()
        fda = pipe.process(state, RegulatoryAgency.FDA)
        ema = pipe.process(state, RegulatoryAgency.EMA)
        assert fda.pathways["target_agency"] == "FDA"
        assert ema.pathways["target_agency"] == "EMA"
        # Different agencies → different pathway lists
        fda_paths = [p["pathway"] for p in fda.pathways["pathways"]]
        ema_paths = [p["pathway"] for p in ema.pathways["pathways"]]
        assert fda_paths != ema_paths

    def test_governance_rules(self, state, pipeline):
        result = pipeline.process(state)
        # Strategy must not claim approval likelihood
        assert "does not predict" in result.strategy["governance_rule"]
        assert "does not guarantee" in result.pathways["governance_note"]
        # Timelines are estimates
        assert "estimates" in result.timeline["governance_note"]
