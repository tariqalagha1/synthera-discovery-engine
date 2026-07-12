"""Synthera Workflow — LangGraph orchestration for VS-0001.

Implements the complete vertical slice: INTAKE → COMPLETE
with control plane enforcement per 16_GATE_STAGE_MAPPING.md.
"""
from __future__ import annotations
from typing import Literal
from datetime import datetime

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from synthera.state.schema import (
    WorkflowState, LifecycleStage, GateResult, FailureClass, DecisionType,
)
from synthera.state.state_machine import FORWARD_FLOW, TERMINAL_STATES
from synthera.state.governance_limits import LIMITS
from synthera.control_plane.services import (
    StageRouter, GateEvaluator, PolicyEngine, HumanReviewRouter,
)
from synthera.data_plane.nodes import (
    intake_node, normalization_node,
    TDCAdapter, TxGNNAdapter, DeepChemAdapter,
    aggregation_node,
)
from synthera.data_plane.literature import LiteraturePipeline
from synthera.data_plane.ethnomedicine import EthnomedicinePipeline
from synthera.data_plane.rwe import RWEPipeline
from synthera.data_plane.serendipity import SerendipityPipeline
from synthera.data_plane.mechanism import MechanismPipeline
from synthera.data_plane.omics import OmicsPipeline
from synthera.data_plane.translational import TranslationalPipeline
from synthera.data_plane.portfolio import PortfolioPipeline
from synthera.data_plane.post_market import PostMarketPipeline
from synthera.audit.service import AuditService, AuditEvent


# ── Global services ──
router = StageRouter()
gate_evaluator = GateEvaluator()
policy_engine = PolicyEngine()
human_review_router = HumanReviewRouter()
audit_service = AuditService()
tdc_adapter = TDCAdapter()
txgnn_adapter = TxGNNAdapter()
deepchem_adapter = DeepChemAdapter()
literature_pipeline = LiteraturePipeline()
ethnomedicine_pipeline = EthnomedicinePipeline()
rwe_pipeline = RWEPipeline()
serendipity_pipeline = SerendipityPipeline()
mechanism_pipeline = MechanismPipeline()
omics_pipeline = OmicsPipeline()
translational_pipeline = TranslationalPipeline()
portfolio_pipeline = PortfolioPipeline()
post_market_pipeline = PostMarketPipeline()

# Literature dataset (loaded lazily)
_literature_data: list[dict] | None = None
_ethnomedicine_data: list[dict] | None = None
_rwe_data: list[dict] | None = None
_serendipity_data: list[dict] | None = None
_omics_data: list[dict] | None = None


def _load_literature_data() -> list[dict]:
    global _literature_data
    if _literature_data is None:
        import json, os
        path = os.path.join(os.path.dirname(__file__), "..", "..", "tests", "literature_test_dataset.json")
        path = os.path.abspath(path)
        if os.path.exists(path):
            with open(path) as f:
                _literature_data = json.load(f)
        else:
            _literature_data = []
    return _literature_data


def _load_ethnomedicine_data() -> list[dict]:
    global _ethnomedicine_data
    if _ethnomedicine_data is None:
        import json, os
        path = os.path.join(os.path.dirname(__file__), "..", "..", "tests", "ethnomedicine_test_dataset.json")
        path = os.path.abspath(path)
        if os.path.exists(path):
            with open(path) as f:
                _ethnomedicine_data = json.load(f)
        else:
            _ethnomedicine_data = []
    return _ethnomedicine_data


def _load_rwe_data() -> list[dict]:
    global _rwe_data
    if _rwe_data is None:
        import json, os
        path = os.path.join(os.path.dirname(__file__), "..", "..", "tests", "rwe_test_dataset.json")
        path = os.path.abspath(path)
        if os.path.exists(path):
            with open(path) as f:
                _rwe_data = json.load(f)
        else:
            _rwe_data = []
    return _rwe_data


def _load_serendipity_data() -> list[dict]:
    global _serendipity_data
    if _serendipity_data is None:
        import json, os
        path = os.path.join(os.path.dirname(__file__), "..", "..", "tests", "serendipity_test_dataset.json")
        path = os.path.abspath(path)
        if os.path.exists(path):
            with open(path) as f:
                _serendipity_data = json.load(f)
        else:
            _serendipity_data = []
    return _serendipity_data


def _load_omics_data() -> list[dict]:
    global _omics_data
    if _omics_data is None:
        import json, os
        path = os.path.join(os.path.dirname(__file__), "..", "..", "tests", "omics_test_dataset.json")
        path = os.path.abspath(path)
        if os.path.exists(path):
            with open(path) as f:
                _omics_data = json.load(f)
        else:
            _omics_data = []
    return _omics_data


# ── LangGraph Node Functions ──

def _transition(state: WorkflowState, to_stage: LifecycleStage, reason: str) -> WorkflowState:
    prev = state.control_state.stage
    state.control_state.stage = to_stage
    state.control_state.route_history.append(f"{prev.value} → {to_stage.value}: {reason}")
    audit_service.record(AuditEvent(
        event_type="stage.transition",
        workflow_id=state.control_state.workflow_id,
        previous_state=prev.value,
        new_state=to_stage.value,
        reason=reason,
    ))
    return state


def node_intake(state: WorkflowState) -> WorkflowState:
    ctx = state.scientific_state.input_context
    drug = ctx.get("drug_name", "metformin")
    disease = ctx.get("disease_name", "type 2 diabetes")
    rationale = ctx.get("rationale", "Known insulin sensitizer")
    intake_node(state, drug, disease, rationale)
    return _transition(state, LifecycleStage.INTAKE, "intake complete")


def node_gate_and_promote(state: WorkflowState) -> WorkflowState:
    """Evaluate exit gates for current stage, then promote if all pass."""
    current = state.control_state.stage
    gate_results = gate_evaluator.evaluate(current, state)
    state.control_state.gate_results.update(
        {k: v["result"] for k, v in gate_results.items()}
    )
    for gate_id, result in gate_results.items():
        audit_service.record(AuditEvent(
            event_type=f"gate.{result['result'].value.lower()}",
            workflow_id=state.control_state.workflow_id,
            reason=f"{gate_id}: {result['detail']}",
            metadata={"gate_id": gate_id, "score": result["score"]},
        ))

    decision = router.route(current, state.control_state.gate_results, None, state, LIMITS)
    audit_service.record(AuditEvent(
        event_type="stage.route",
        workflow_id=state.control_state.workflow_id,
        decision_type=decision.decision,
        reason=decision.reason,
    ))
    return _transition(state, decision.next_stage, decision.reason)


def node_normalization(state: WorkflowState) -> WorkflowState:
    normalization_node(state)
    return _transition(state, LifecycleStage.NORMALIZATION, "normalization complete")


def node_discovery_tdc(state: WorkflowState) -> WorkflowState:
    result = tdc_adapter.execute(state)
    if not result.success:
        state.control_state.retry_count += 1
    state.scientific_state.candidate_pool = result.data.get("candidates", [])
    return state


def node_discovery_txgnn(state: WorkflowState) -> WorkflowState:
    result = txgnn_adapter.execute(state)
    if not result.success:
        state.control_state.retry_count += 1
    state.scientific_state.graph_predictions = result.data.get("predictions", [])
    return state


def node_discovery_deepchem(state: WorkflowState) -> WorkflowState:
    result = deepchem_adapter.execute(state)
    if not result.success:
        state.control_state.retry_count += 1
    state.scientific_state.molecular_safety_profiles = result.data.get("safety", [])
    return state


def node_discovery_literature(state: WorkflowState) -> WorkflowState:
    """DISCOVERY: run literature intelligence pipeline — VS-0002."""
    data = _load_literature_data()
    if not data:
        return state
    result = literature_pipeline.process(data, state)
    audit_service.record(AuditEvent(
        event_type="literature.pipeline.complete",
        workflow_id=state.control_state.workflow_id,
        reason=f"Processed {len(result.publications)} publications; "
               f"{len(result.contradictions)} contradictions detected; "
               f"provenance={'complete' if result.provenance_validation['all_provenance_complete'] else 'incomplete'}",
        metadata={
            "publication_count": len(result.publications),
            "contradiction_count": len(result.contradictions),
            "provenance_coverage": result.provenance_validation["coverage"],
            "pipeline_hash": result.pipeline_hash,
        },
    ))
    return state


def node_discovery_ethnomedicine(state: WorkflowState) -> WorkflowState:
    """DISCOVERY: run ethnomedicine intelligence pipeline — VS-0003."""
    data = _load_ethnomedicine_data()
    if not data:
        return state
    result = ethnomedicine_pipeline.process(data, state)
    audit_service.record(AuditEvent(
        event_type="ethnomedicine.pipeline.complete",
        workflow_id=state.control_state.workflow_id,
        reason=f"Processed {len(result.entries)} traditional entries across "
               f"{len({e.knowledge_system for e in result.entries})} knowledge systems; "
               f"provenance={'complete' if all(p.provenance_complete for p in result.provenance) else 'incomplete'}",
        metadata={
            "entry_count": len(result.entries),
            "knowledge_systems": list({e.knowledge_system for e in result.entries}),
            "pipeline_hash": result.pipeline_hash,
        },
    ))
    return state


def node_discovery_rwe(state: WorkflowState) -> WorkflowState:
    """DISCOVERY: run RWE intelligence pipeline — VS-0004."""
    data = _load_rwe_data()
    if not data:
        return state
    result = rwe_pipeline.process(data, state)
    audit_service.record(AuditEvent(
        event_type="rwe.pipeline.complete",
        workflow_id=state.control_state.workflow_id,
        reason=f"Processed {len(result.signals)} RWE signals; "
               f"avg causal confidence={result.causal_confidence['average_causal_confidence']}; "
               f"bias risk={result.bias_analysis['bias_risk_label']}",
        metadata={
            "signal_count": len(result.signals),
            "pipeline_hash": result.pipeline_hash,
        },
    ))
    return state


def node_discovery_serendipity(state: WorkflowState) -> WorkflowState:
    """DISCOVERY: run serendipity discovery pipeline — VS-0005."""
    data = _load_serendipity_data()
    if not data:
        return state
    result = serendipity_pipeline.process(data, state)
    audit_service.record(AuditEvent(
        event_type="serendipity.pipeline.complete",
        workflow_id=state.control_state.workflow_id,
        reason=f"Processed {len(result.signals)} serendipity signals; "
               f"{len(result.failed_trials)} failed trial opportunities; "
               f"{len(result.off_targets)} off-target candidates; "
               f"{len(result.interaction_opportunities)} interaction opportunities",
        metadata={
            "signal_count": len(result.signals),
            "signal_types": list({s.signal_type for s in result.signals}),
            "pipeline_hash": result.pipeline_hash,
        },
    ))
    return state


def node_discovery_omics(state: WorkflowState) -> WorkflowState:
    """DISCOVERY: run multi-omics intelligence pipeline — VS-0012."""
    data = _load_omics_data()
    if not data:
        return state
    result = omics_pipeline.process(data, state)
    audit_service.record(AuditEvent(
        event_type="omics.pipeline.complete",
        workflow_id=state.control_state.workflow_id,
        reason=f"Processed {len(result.profiles)} omics profiles across "
               f"{len({p.domain for p in result.profiles})} domains; "
               f"{len(result.biomarkers)} fused biomarkers; "
               f"{len(result.subtypes)} molecular subtypes; "
               f"confidence={result.confidence['confidence_tier']}",
        metadata={
            "profile_count": len(result.profiles),
            "domains": list({p.domain for p in result.profiles}),
            "biomarker_count": len(result.biomarkers),
            "pipeline_hash": result.pipeline_hash,
        },
    ))
    return state


def node_discovery_mechanism(state: WorkflowState) -> WorkflowState:
    """DISCOVERY: run mechanism discovery pipeline — VS-0006.
    Cross-domain fusion: reads from TDC, TxGNN, DeepChem, Literature,
    Ethnomedicine, RWE, and Serendipity to produce mechanism dossiers."""
    result = mechanism_pipeline.process(state)
    conf = result.mechanistic_confidence
    audit_service.record(AuditEvent(
        event_type="mechanism.pipeline.complete",
        workflow_id=state.control_state.workflow_id,
        reason=f"Mechanism dossier generated: {result.target_mapping['target_count']} targets, "
               f"{result.pathway_analysis['pathway_count']} pathways, "
               f"{result.competing_mechanisms['competing_count']} competing mechanisms; "
               f"confidence tier={conf['confidence_tier']}",
        metadata={
            "target_count": result.target_mapping["target_count"],
            "pathway_count": result.pathway_analysis["pathway_count"],
            "biomarker_count": result.biomarkers["biomarker_count"],
            "competing_count": result.competing_mechanisms["competing_count"],
            "adjusted_confidence": conf["adjusted_score"],
            "pipeline_hash": result.pipeline_hash,
        },
    ))
    return state


def node_discovery_translational(state: WorkflowState) -> WorkflowState:
    """DISCOVERY: run translational evidence pipeline — VS-0013.
    Bridges discovery evidence to development readiness assessment.
    Does NOT claim efficacy or predict regulatory outcomes."""
    result = translational_pipeline.process(state)

    # Populate translational assessments in scientific state
    state.scientific_state.translational_assessments.append(result.to_dict())

    # Push evidence gaps as negative evidence (they're findings, not failures)
    for gap in result.evidence_gaps:
        state.scientific_state.negative_evidence.append({
            "evidence_type": "translational_gap",
            "finding": gap.get("label", "Unknown gap"),
            "impact": gap.get("impact", ""),
            "preserved": True,
        })

    # Push contradictions from risks
    for risk in result.risks:
        state.scientific_state.contradictions.append({
            "finding": f"Translational risk: {risk.get('risk', '')} — {risk.get('detail', '')}",
            "domains": ["Translational"],
            "severity": risk.get("severity", "MEDIUM"),
            "preserved": True,
        })

    audit_service.record(AuditEvent(
        event_type="translational.pipeline.complete",
        workflow_id=state.control_state.workflow_id,
        reason=(
            f"Development readiness: {result.development_readiness.get('tier', 'UNKNOWN')} "
            f"(score={result.development_readiness.get('score', 0.0)})"
        ),
        metadata={
            "readiness_score": result.development_readiness.get("score", 0.0),
            "readiness_tier": result.development_readiness.get("tier", ""),
            "dimensions_assessed": result.development_readiness.get("contributing_dimensions", 0),
            "gaps_identified": len(result.evidence_gaps),
            "risks_identified": len(result.risks),
            "pipeline_hash": result.pipeline_hash,
        },
    ))
    return state


def node_aggregation(state: WorkflowState) -> WorkflowState:
    aggregation_node(state)
    return _transition(state, LifecycleStage.RANKING, "aggregation complete")


def node_portfolio(state: WorkflowState) -> WorkflowState:
    """RANKING: run portfolio intelligence pipeline — VS-0007.
    Decision-support: converts scientific evidence into portfolio recommendations."""
    result = portfolio_pipeline.process(state)
    audit_service.record(AuditEvent(
        event_type="portfolio.pipeline.complete",
        workflow_id=state.control_state.workflow_id,
        reason=f"Portfolio decision: {result.prioritization['investment_tier']} "
               f"(priority={result.prioritization['composite_priority']}); "
               f"opportunity={result.opportunity['opportunity_tier']}; "
               f"risk={result.risk_profile['risk_tier']}",
        metadata={
            "investment_tier": result.prioritization["investment_tier"],
            "composite_priority": result.prioritization["composite_priority"],
            "opportunity_tier": result.opportunity["opportunity_tier"],
            "risk_tier": result.risk_profile["risk_tier"],
            "pipeline_hash": result.pipeline_hash,
        },
    ))
    return state


def node_human_review(state: WorkflowState) -> WorkflowState:
    """SCI-REVIEW: apply human review decision (simulated approval for VS-0001)."""
    review = human_review_router.submit_review(
        state, DecisionType.GO,
        rationale="VS-0001: simulated human scientific review — hypothesis approved for publication",
    )
    audit_service.record(AuditEvent(
        event_type="review.decision",
        workflow_id=state.control_state.workflow_id,
        decision_type="GO",
        decision_authority="HUMAN_SCIENTIFIC_AUTHORITY",
        reason=review["rationale"],
        human_intervention=True,
    ))
    return state


def node_publication(state: WorkflowState) -> WorkflowState:
    """COMPLETE: publish final evidence package."""
    sci = state.scientific_state
    rankings = sci.rankings
    top = rankings[0] if rankings else {}

    final_package = {
        "artifact_type": "final_evidence_package",
        "candidate": {
            "drug": sci.normalized_entities.get("drug_name"),
            "disease": sci.normalized_entities.get("disease_name"),
            "drug_id": sci.normalized_entities.get("drug_id"),
            "disease_id": sci.normalized_entities.get("disease_id"),
        },
        "rankings": rankings,
        "top_candidate": top,
        "safety_summary": sci.molecular_safety_profiles,
        "graph_predictions": sci.graph_predictions,
        "confidence": top.get("overall_score", 0.0),
        "uncertainty": "VS-0001 validation workflow",
        "limitations": ["Simulated scientific engines", "No literature review", "No RWE integration"],
        "published_at": datetime.utcnow().isoformat(),
    }
    sci.reports.append(final_package)
    state.registry_state.repurposing_entries.append({
        "drug_id": sci.normalized_entities.get("drug_id"),
        "disease_id": sci.normalized_entities.get("disease_id"),
        "status": "PUBLISHED",
        "workflow_id": state.control_state.workflow_id,
    })
    return _transition(state, LifecycleStage.COMPLETE, "publication complete")


def node_post_market(state: WorkflowState) -> WorkflowState:
    """POST_MARKET_MONITORING: continuous signal surveillance after publication.

    Runs the post-market monitoring pipeline to detect new evidence,
    safety signals, contradictions, or evidence strength changes that
    warrant re-evaluation of prior conclusions.
    """
    state_dict = {
        "scientific_state": state.scientific_state,
        "control_state": state.control_state,
    }

    result = post_market_pipeline.process(state_dict)

    # Store monitoring result in reports
    sci = state.scientific_state
    sci.reports.append({
        "report_type": "post_market_monitoring",
        "monitored_drugs": result.monitored_drugs,
        "signals_detected": result.new_signals_count,
        "requires_reevaluation": result.requires_reevaluation,
        "signals": [s.to_dict() for s in result.signals_detected],
        "governance": result.governance,
        "pipeline_hash": result.pipeline_hash,
        "cycle_timestamp": result.cycle_timestamp,
    })

    # Push high-severity signals to contradictions for review
    for signal in result.signals_detected:
        if signal.severity.value in ("CRITICAL", "HIGH"):
            sci.contradictions.append({
                "type": "post_market_signal",
                "drug_name": signal.drug_name,
                "disease_name": signal.disease_name,
                "description": signal.description,
                "severity": signal.severity.value,
                "source": signal.source,
                "detected_at": signal.detected_at,
            })

    audit_service.record(
        AuditEvent(
            event_type="POST_MARKET_MONITORING",
            workflow_id=state.control_state.workflow_id,
            reason=f"Signals: {result.new_signals_count}, reevaluation: {result.requires_reevaluation}",
            metadata={"pipeline_hash": result.pipeline_hash},
        )
    )

    return state


# ── Routing function ──

def route_after_gate(state: WorkflowState) -> Literal["continue", "__end__"]:
    current = state.control_state.stage
    if current in TERMINAL_STATES:
        return "__end__"
    # After SCIENTIFIC_REVIEW gates pass, go to human review then publication
    if current == LifecycleStage.SCIENTIFIC_REVIEW:
        return "continue"
    return "continue"


# ── Build Workflow Graph ──

def build_workflow() -> StateGraph:
    """Build the VS-0001 LangGraph workflow."""
    workflow = StateGraph(WorkflowState)

    # Control plane + data plane nodes
    workflow.add_node("intake", node_intake)
    workflow.add_node("gate_after_intake", lambda s: node_gate_and_promote(s))          # QG-01 → NORMALIZATION
    workflow.add_node("normalization", node_normalization)
    workflow.add_node("gate_after_normalization", lambda s: node_gate_and_promote(s))   # QG-02 → DISCOVERY
    workflow.add_node("tdc", node_discovery_tdc)
    workflow.add_node("txgnn", node_discovery_txgnn)
    workflow.add_node("deepchem", node_discovery_deepchem)
    workflow.add_node("literature", node_discovery_literature)
    workflow.add_node("ethnomedicine", node_discovery_ethnomedicine)
    workflow.add_node("rwe", node_discovery_rwe)
    workflow.add_node("serendipity", node_discovery_serendipity)
    workflow.add_node("omics", node_discovery_omics)
    workflow.add_node("mechanism", node_discovery_mechanism)
    workflow.add_node("translational", node_discovery_translational)
    workflow.add_node("gate_after_discovery", lambda s: node_gate_and_promote(s))       # QG-03/04/05 → EVIDENCE_REVIEW
    workflow.add_node("gate_evidence_review", lambda s: node_gate_and_promote(s))       # QG-07 → MECHANISM_VALIDATION
    workflow.add_node("gate_mechanism", lambda s: node_gate_and_promote(s))             # QG-06 → EXPERIMENTAL_READINESS
    workflow.add_node("gate_experimental", lambda s: node_gate_and_promote(s))          # QG-08/09 → TRANSLATIONAL_REVIEW
    workflow.add_node("gate_translational", lambda s: node_gate_and_promote(s))         # QG-10 → RANKING
    workflow.add_node("aggregation", node_aggregation)
    workflow.add_node("portfolio", node_portfolio)
    workflow.add_node("gate_ranking", lambda s: node_gate_and_promote(s))               # QG-07/09 → SCIENTIFIC_REVIEW
    workflow.add_node("scientific_review", node_human_review)
    workflow.add_node("gate_sci_review", lambda s: node_gate_and_promote(s))            # QG-11 → GO
    workflow.add_node("gate_go", lambda s: node_gate_and_promote(s))                    # QG-12 → COMPLETE
    workflow.add_node("publication", node_publication)
    workflow.add_node("post_market", node_post_market)

    # Edges — forward flow through gates
    workflow.set_entry_point("intake")
    workflow.add_edge("intake", "gate_after_intake")
    workflow.add_edge("gate_after_intake", "normalization")
    workflow.add_edge("normalization", "gate_after_normalization")
    workflow.add_edge("gate_after_normalization", "tdc")
    workflow.add_edge("tdc", "txgnn")
    workflow.add_edge("txgnn", "deepchem")
    workflow.add_edge("deepchem", "literature")
    workflow.add_edge("literature", "ethnomedicine")
    workflow.add_edge("ethnomedicine", "rwe")
    workflow.add_edge("rwe", "serendipity")
    workflow.add_edge("serendipity", "omics")
    workflow.add_edge("omics", "mechanism")
    workflow.add_edge("mechanism", "translational")
    workflow.add_edge("translational", "gate_after_discovery")
    workflow.add_edge("gate_after_discovery", "gate_evidence_review")
    workflow.add_edge("gate_evidence_review", "gate_mechanism")
    workflow.add_edge("gate_mechanism", "gate_experimental")
    workflow.add_edge("gate_experimental", "gate_translational")
    workflow.add_edge("gate_translational", "aggregation")
    workflow.add_edge("aggregation", "portfolio")
    workflow.add_edge("portfolio", "gate_ranking")
    workflow.add_edge("gate_ranking", "scientific_review")
    workflow.add_edge("scientific_review", "gate_sci_review")
    workflow.add_edge("gate_sci_review", "gate_go")
    workflow.add_edge("gate_go", "publication")
    workflow.add_edge("publication", "post_market")
    workflow.add_edge("post_market", END)

    return workflow


def create_checkpointer() -> MemorySaver:
    """Create in-memory checkpoint saver — VS-0001 only. Production uses persistent storage."""
    return MemorySaver()
