"""E2E test for VS-0001 — complete governed workflow INTAKE → COMPLETE."""
import pytest
from synthera.state.schema import WorkflowState, LifecycleStage
from synthera.workflow import build_workflow, create_checkpointer, audit_service


@pytest.fixture
def workflow():
    return build_workflow()


@pytest.fixture
def checkpointer():
    return create_checkpointer()


def test_full_workflow_intake_to_complete(workflow, checkpointer):
    """VS-0001: one hypothesis completes the full governed workflow."""
    graph = workflow.compile(checkpointer=checkpointer)

    # Create initial state with hypothesis
    initial = WorkflowState()
    initial.scientific_state.input_context = {
        "drug_name": "metformin",
        "disease_name": "type 2 diabetes",
        "rationale": "Known insulin sensitizer with AMPK activation. Repurposing investigation for cardiovascular outcomes.",
        "source": "VS-0001-test",
        "owner": "researcher",
    }

    # Execute the full workflow
    config = {"configurable": {"thread_id": "vs-0001-test-001"}}
    result = graph.invoke(initial, config)

    # LangGraph returns dict; reconstruct WorkflowState
    final_state = WorkflowState(**result) if isinstance(result, dict) else result

    # Verify final state
    assert final_state is not None
    ctrl = final_state.control_state
    sci = final_state.scientific_state

    # Workflow reached COMPLETE
    assert ctrl.stage == LifecycleStage.COMPLETE, (
        f"Expected COMPLETE, got {ctrl.stage}. Route history: {ctrl.route_history}"
    )

    # All data plane nodes executed
    assert len(sci.candidate_pool) == 1, "TDC should generate one candidate"
    assert len(sci.graph_predictions) == 1, "TxGNN should generate predictions"
    assert len(sci.molecular_safety_profiles) == 1, "DeepChem should generate safety profile"
    assert len(sci.mechanism_dossiers) == 1, "Mechanism dossier should be generated"
    assert len(sci.rankings) >= 1, "Aggregation should produce rankings"

    # Evidence package published (+ post_market monitoring appended)
    assert len(sci.reports) >= 3, f"Reports should include review + final package + post_market, got {len(sci.reports)}"
    final_package = sci.reports[-2]  # Second-to-last: final_evidence_package (post_market is last)
    assert final_package["artifact_type"] == "final_evidence_package"

    # Registry updated
    assert len(final_state.registry_state.repurposing_entries) == 1

    # Audit trail exists
    events = audit_service.summary(ctrl.workflow_id)
    assert events["event_count"] > 0, "Audit trail should have events"


def test_state_machine_validates_transitions(workflow, checkpointer):
    """Verify state machine rejects invalid transitions."""
    from synthera.state.state_machine import validate_transition
    assert validate_transition(LifecycleStage.INTAKE, LifecycleStage.NORMALIZATION) is True
    assert validate_transition(LifecycleStage.INTAKE, LifecycleStage.COMPLETE) is False
    assert validate_transition(LifecycleStage.COMPLETE, LifecycleStage.INTAKE) is False


def test_gate_evaluator_qg01(workflow, checkpointer):
    """QG-01: intake completeness — must have drug, disease, rationale."""
    from synthera.control_plane.services import GateEvaluator
    evaluator = GateEvaluator()

    state = WorkflowState()
    state.scientific_state.input_context = {"drug_name": "aspirin"}
    results = evaluator.evaluate(LifecycleStage.INTAKE, state)
    assert results["QG-01"]["result"].value == "FAIL", "Missing disease and rationale"

    state.scientific_state.input_context = {
        "drug_name": "aspirin", "disease_name": "pain", "rationale": "COX inhibition"
    }
    results = evaluator.evaluate(LifecycleStage.INTAKE, state)
    assert results["QG-01"]["result"].value == "PASS"


def test_governance_limits_enforced():
    """Verify hard limits are enforced."""
    from synthera.control_plane.services import StageRouter, GateEvaluator
    from synthera.state.governance_limits import GovernanceLimits
    from synthera.state.schema import GateResult, FailureClass

    router = StageRouter()
    strict_limits = GovernanceLimits(max_workflow_loops=1)
    state = WorkflowState()
    state.control_state.loop_count = 5  # exceeds limit

    decision = router.route(LifecycleStage.SCIENTIFIC_REVIEW, {}, None, state, strict_limits)
    assert decision.decision == "KILL"
    assert "WL-01" in decision.reason


def test_artifact_validation():
    """Verify artifact envelope validation."""
    from synthera.artifacts.validation import validate_envelope, create_envelope

    # Missing required fields
    valid, errors = validate_envelope({})
    assert not valid
    assert len(errors) > 0

    # Valid artifact
    artifact = create_envelope(
        artifact_type="intake_hypothesis",
        workflow_id="wf-001",
        candidate_id="cand-001",
        producer_team="Intake Control Node",
        producer_agent="intake_node",
        payload={"hypothesis": "test"},
        confidence=0.5,
        uncertainty="VS-0001 test artifact",
    )
    assert artifact["validation_status"] == "VALIDATED"
    assert artifact["artifact_hash"]


def test_audit_service():
    """Verify append-only audit service."""
    from synthera.audit.service import AuditService, AuditEvent

    svc = AuditService()
    e1 = svc.record(AuditEvent("test.event", workflow_id="wf-1", reason="test 1"))
    e2 = svc.record(AuditEvent("test.event", workflow_id="wf-1", reason="test 2"))

    assert e1.sequence_number == 1
    assert e2.sequence_number == 2
    assert len(svc.events) == 2

    summary = svc.summary("wf-1")
    assert summary["event_count"] == 2
