"""Tests for Multi-Agent Orchestration Engine — MISSION-M5."""

import time
import pytest
from typing import Any

from src.synthera.enterprise.orchestration.orchestration_types import (
    PackageState, MissionExecutionState, FailureClass, EscalationLevel,
    ArtifactRef, ArtifactBus,
    SpecialistCapability, SpecialistPlugin,
    PackageExecutionRecord, MissionExecutionRecord,
    ExecutionCheckpoint,
    OrchestrationEventType, OrchestrationEvent,
)
from src.synthera.enterprise.orchestration.specialist_registry import SpecialistRegistry
from src.synthera.enterprise.orchestration.scheduler import WaveScheduler
from src.synthera.enterprise.orchestration.executor import WaveExecutor
from src.synthera.enterprise.orchestration.artifact_router import ArtifactRouter
from src.synthera.enterprise.orchestration.execution_support import (
    StateTracker, RetryManager, FailureIsolator,
    CheckpointManager, ProgressReporter, EscalationTrigger,
)
from src.synthera.enterprise.orchestration.orchestration_engine import OrchestrationEngine


# ── Test Specialist Plugins ──

class MockLiteratureSpecialist(SpecialistPlugin):
    """Test literature specialist that produces evidence artifacts."""

    @property
    def capability(self) -> SpecialistCapability:
        return SpecialistCapability(
            name="Literature Evidence Mining",
            domain="LITERATURE",
            version="1.0.0",
            input_artifacts=[],
            output_artifacts=["literature_evidence.json", "publication_corpus.json"],
        )

    def execute(self, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return {
            "artifacts": [
                {"name": "literature_evidence.json", "content": "evidence data"},
                {"name": "publication_corpus.json", "content": "corpus data"},
            ],
            "metadata": {"source": "literature"},
        }


class MockMechanismSpecialist(SpecialistPlugin):
    """Test mechanism specialist that depends on literature evidence."""

    @property
    def capability(self) -> SpecialistCapability:
        return SpecialistCapability(
            name="Mechanism Analysis",
            domain="MECHANISM",
            version="1.0.0",
            input_artifacts=["literature_evidence.json"],
            output_artifacts=["mechanism_map.json", "pathway_analysis.json"],
        )

    def execute(self, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        # Verify upstream artifact is available
        has_literature = "literature_evidence.json" in inputs
        return {
            "artifacts": [
                {"name": "mechanism_map.json", "content": "mechanism data"},
                {"name": "pathway_analysis.json", "content": "pathway data"},
            ],
            "metadata": {"has_upstream": has_literature},
        }


class MockTranslationalSpecialist(SpecialistPlugin):
    """Test translational specialist that depends on mechanism + literature."""

    @property
    def capability(self) -> SpecialistCapability:
        return SpecialistCapability(
            name="Translational Assessment",
            domain="TRANSLATIONAL",
            version="1.0.0",
            input_artifacts=["mechanism_map.json", "literature_evidence.json"],
            output_artifacts=["translational_assessment.json"],
        )

    def execute(self, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        return {
            "artifacts": [
                {"name": "translational_assessment.json", "content": "translational data"},
            ],
            "metadata": {},
        }


class MockFailingSpecialist(SpecialistPlugin):
    """Test specialist that always fails."""

    @property
    def capability(self) -> SpecialistCapability:
        return SpecialistCapability(
            name="Failing Specialist",
            domain="FAILING",
            version="1.0.0",
            input_artifacts=[],
            output_artifacts=["failing_output.json"],
        )

    def execute(self, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("Intentional failure for testing")


class MockSlowSpecialist(SpecialistPlugin):
    """Test specialist that is deliberately slow."""

    @property
    def capability(self) -> SpecialistCapability:
        return SpecialistCapability(
            name="Slow Specialist",
            domain="SLOW",
            version="1.0.0",
            input_artifacts=[],
            output_artifacts=["slow_output.json"],
        )

    def execute(self, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        time.sleep(0.1)
        return {
            "artifacts": [{"name": "slow_output.json", "content": "done"}],
            "metadata": {},
        }


# ── Types Tests ─────────────────────────────────────────────────

class TestOrchestrationTypes:

    def test_package_states(self):
        assert PackageState.PENDING.value == "PENDING"
        assert PackageState.COMPLETED.value == "COMPLETED"

    def test_artifact_ref(self):
        ref = ArtifactRef(name="test.json", producer_domain="LITERATURE")
        d = ref.to_dict()
        assert d["name"] == "test.json"
        assert d["producer_domain"] == "LITERATURE"

    def test_artifact_bus_publish_subscribe(self):
        bus = ArtifactBus()
        bus.subscribe("pkg1", "artifact_a")
        ref = ArtifactRef(name="artifact_a")
        bus.publish(ref)
        assert bus.is_available("artifact_a")
        assert bus.get("artifact_a") == ref

    def test_specialist_capability(self):
        cap = SpecialistCapability(
            name="Test", domain="TEST",
            input_artifacts=["input.json"],
            output_artifacts=["output.json"],
        )
        d = cap.to_dict()
        assert d["domain"] == "TEST"
        assert "input.json" in d["input_artifacts"]

    def test_package_execution_record_to_dict(self):
        rec = PackageExecutionRecord(
            package_id="p1", domain="LITERATURE",
            state=PackageState.COMPLETED,
            artifacts_produced=["a.json"],
        )
        d = rec.to_dict()
        assert d["state"] == "COMPLETED"

    def test_mission_execution_record_progress(self):
        rec = MissionExecutionRecord()
        rec.package_records = {
            "p1": PackageExecutionRecord(package_id="p1", state=PackageState.COMPLETED),
            "p2": PackageExecutionRecord(package_id="p2", state=PackageState.RUNNING),
            "p3": PackageExecutionRecord(package_id="p3", state=PackageState.COMPLETED),
        }
        assert rec.progress_pct() == pytest.approx(66.7, abs=0.1)  # 2 of 3 completed

    def test_mission_execution_record_all_complete(self):
        rec = MissionExecutionRecord()
        rec.package_records = {
            "p1": PackageExecutionRecord(package_id="p1", state=PackageState.COMPLETED),
            "p2": PackageExecutionRecord(package_id="p2", state=PackageState.COMPLETED),
        }
        assert rec.all_complete()

    def test_execution_checkpoint_hash(self):
        cp = ExecutionCheckpoint(
            mission_id="m1", wave=1,
            package_states={"p1": PackageState.COMPLETED},
            artifact_bus_snapshot=["a.json"],
        )
        h1 = cp.compute_hash()
        h2 = cp.compute_hash()
        assert h1 == h2
        assert len(h1) == 64

    def test_orchestration_event_to_dict(self):
        event = OrchestrationEvent(
            event_type=OrchestrationEventType.EXECUTION_STARTED,
            mission_id="m1",
        )
        d = event.to_dict()
        assert d["event_type"] == "EXECUTION_STARTED"


# ── Specialist Registry Tests ──────────────────────────────────

class TestSpecialistRegistry:

    @pytest.fixture
    def registry(self):
        return SpecialistRegistry()

    def test_register_and_get(self, registry):
        plugin = MockLiteratureSpecialist()
        registry.register(plugin)
        retrieved = registry.get("LITERATURE", "1.0.0")
        assert retrieved.capability.domain == "LITERATURE"

    def test_register_duplicate_raises(self, registry):
        registry.register(MockLiteratureSpecialist())
        with pytest.raises(ValueError):
            registry.register(MockLiteratureSpecialist())

    def test_get_latest(self, registry):
        registry.register(MockLiteratureSpecialist())
        latest = registry.get_latest("LITERATURE")
        assert latest is not None

    def test_get_nonexistent(self, registry):
        with pytest.raises(KeyError):
            registry.get("NONEXISTENT")

    def test_list_domains(self, registry):
        registry.register(MockLiteratureSpecialist())
        registry.register(MockMechanismSpecialist())
        domains = registry.list_domains()
        assert "LITERATURE" in domains
        assert "MECHANISM" in domains

    def test_list_plugins(self, registry):
        registry.register(MockLiteratureSpecialist())
        plugins = registry.list_plugins()
        assert len(plugins) == 1
        assert plugins[0]["domain"] == "LITERATURE"

    def test_validate_contracts(self, registry):
        registry.register(MockLiteratureSpecialist())
        assert registry.validate_contracts("LITERATURE", [], ["literature_evidence.json"])
        assert not registry.validate_contracts("LITERATURE", ["missing.json"], [])

    def test_unregister(self, registry):
        registry.register(MockLiteratureSpecialist())
        registry.unregister("LITERATURE", "1.0.0")
        assert "LITERATURE" not in registry.list_domains()


# ── Scheduler Tests ────────────────────────────────────────────

class TestScheduler:

    @pytest.fixture
    def scheduler(self):
        return WaveScheduler()

    def test_schedule_first_wave(self, scheduler):
        waves = [["p1", "p2"], ["p3"]]
        states = {"p1": PackageState.PENDING, "p2": PackageState.PENDING, "p3": PackageState.PENDING}
        deps = {"p3": ["p1", "p2"]}

        ready = scheduler.schedule(waves, states, deps)
        assert len(ready) == 2
        assert "p1" in ready
        assert "p2" in ready

    def test_schedule_second_wave(self, scheduler):
        waves = [["p1"], ["p2"]]
        states = {"p1": PackageState.COMPLETED, "p2": PackageState.PENDING}
        deps = {"p2": ["p1"]}

        ready = scheduler.schedule(waves, states, deps)
        assert len(ready) == 1
        assert "p2" in ready

    def test_schedule_all_done(self, scheduler):
        waves = [["p1"]]
        states = {"p1": PackageState.COMPLETED}
        deps = {}

        ready = scheduler.schedule(waves, states, deps)
        assert len(ready) == 0

    def test_schedule_blocked_by_failure(self, scheduler):
        waves = [["p1"], ["p2"]]
        states = {"p1": PackageState.FAILED, "p2": PackageState.PENDING}
        deps = {"p2": ["p1"]}

        ready = scheduler.schedule(waves, states, deps)
        # p2 is blocked because p1 failed and dependencies not satisfied
        assert "p2" not in ready


# ── Executor Tests ─────────────────────────────────────────────

class TestWaveExecutor:

    @pytest.fixture
    def executor(self):
        return WaveExecutor(max_workers=2)

    def test_execute_wave_parallel(self, executor):
        bus = ArtifactBus()
        records = {}
        pkg_fns = {
            "p1": lambda: {"artifacts": [{"name": "a.json"}]},
            "p2": lambda: {"artifacts": [{"name": "b.json"}]},
        }

        updated = executor.execute_wave(
            ["p1", "p2"], pkg_fns, records, bus, "m1",
        )
        assert updated["p1"].state == PackageState.COMPLETED
        assert updated["p2"].state == PackageState.COMPLETED
        assert "a.json" in bus.list_available()
        assert "b.json" in bus.list_available()

    def test_execute_wave_with_failure(self, executor):
        bus = ArtifactBus()
        records = {}
        pkg_fns = {
            "p1": lambda: (_ for _ in ()).throw(RuntimeError("fail")),
            "p2": lambda: {"artifacts": [{"name": "ok.json"}]},
        }

        updated = executor.execute_wave(
            ["p1", "p2"], pkg_fns, records, bus, "m1",
        )
        assert updated["p1"].state == PackageState.FAILED
        assert updated["p2"].state == PackageState.COMPLETED  # Isolated from p1

    def test_executor_skips_missing_functions(self, executor):
        bus = ArtifactBus()
        records = {}
        pkg_fns = {}  # No functions registered

        updated = executor.execute_wave(
            ["p1"], pkg_fns, records, bus, "m1",
        )
        assert updated.get("p1") is not None


# ── Artifact Router Tests ──────────────────────────────────────

class TestArtifactRouter:

    @pytest.fixture
    def router(self):
        return ArtifactRouter()

    def test_route_available(self, router):
        ref = ArtifactRef(name="data.json")
        router.publish(ref)

        resolved = router.route(["data.json"], "consumer1")
        assert "data.json" in resolved

    def test_route_missing(self, router):
        resolved = router.route(["missing.json"], "consumer1")
        assert "missing.json" not in resolved

    def test_check_satisfied(self, router):
        router.publish(ArtifactRef(name="a.json"))
        assert router.check_satisfied(["a.json"])
        assert not router.check_satisfied(["b.json"])

    def test_get_missing(self, router):
        router.publish(ArtifactRef(name="present.json"))
        missing = router.get_missing(["present.json", "absent.json"])
        assert missing == ["absent.json"]


# ── Support Module Tests ───────────────────────────────────────

class TestStateTracker:

    @pytest.fixture
    def tracker(self):
        return StateTracker()

    def test_init_mission(self, tracker):
        rec = tracker.init_mission("m1", ["p1", "p2", "p3"], total_waves=3)
        assert rec.mission_id == "m1"
        assert rec.total_waves == 3
        assert rec.state == MissionExecutionState.EXECUTING

    def test_transition_package(self, tracker):
        tracker.init_mission("m1", ["p1"])
        tracker.transition_package("m1", "p1", PackageState.RUNNING)
        state = tracker.get_package_state("m1", "p1")
        assert state == PackageState.RUNNING

    def test_mark_complete(self, tracker):
        tracker.init_mission("m1", ["p1"])
        tracker.mark_complete("m1")
        rec = tracker.get_mission_record("m1")
        assert rec.state == MissionExecutionState.COMPLETED


class TestRetryManager:

    @pytest.fixture
    def retry(self):
        return RetryManager(max_retries=3)

    def test_should_retry_transient(self, retry):
        assert retry.should_retry("p1", FailureClass.TRANSIENT)

    def test_should_not_retry_permanent(self, retry):
        assert not retry.should_retry("p1", FailureClass.PERMANENT)

    def test_exponential_backoff(self, retry):
        d1 = retry.record_retry("p1")  # 1s
        d2 = retry.record_retry("p1")  # 2s
        d3 = retry.record_retry("p1")  # 4s
        assert d1 == 1.0
        assert d2 == 2.0
        assert d3 == 4.0

    def test_exhausted(self, retry):
        for _ in range(3):
            retry.record_retry("p1")
        assert retry.exhausted("p1")
        assert not retry.should_retry("p1", FailureClass.TRANSIENT)


class TestFailureIsolator:

    @pytest.fixture
    def isolator(self):
        return FailureIsolator()

    def test_isolate_permanent(self, isolator):
        isolator.isolate("p1", FailureClass.PERMANENT)
        assert isolator.is_isolated("p1")

    def test_not_isolate_transient(self, isolator):
        isolator.isolate("p1", FailureClass.TRANSIENT)
        assert not isolator.is_isolated("p1")


class TestCheckpointManager:

    @pytest.fixture
    def cpm(self):
        return CheckpointManager()

    def test_create_and_restore(self, cpm):
        cp = cpm.create_checkpoint(
            "m1", 1,
            {"p1": PackageState.COMPLETED, "p2": PackageState.PENDING},
            ["artifact_a.json"],
        )
        assert len(cp.sha256_hash) == 64

        restored = cpm.restore_state(cp.checkpoint_id)
        assert restored is not None
        assert restored["wave"] == 1
        assert restored["package_states"]["p1"] == PackageState.COMPLETED

    def test_get_latest(self, cpm):
        cpm.create_checkpoint("m1", 1, {}, [])
        cpm.create_checkpoint("m1", 2, {}, [])
        latest = cpm.get_latest("m1")
        assert latest is not None
        assert latest.wave == 2


class TestProgressReporter:

    @pytest.fixture
    def reporter(self):
        return ProgressReporter()

    def test_on_event(self, reporter):
        event = OrchestrationEvent(
            event_type=OrchestrationEventType.PACKAGE_COMPLETED,
            mission_id="m1", package_id="p1",
        )
        reporter.on_event(event)
        assert len(reporter.get_events()) == 1

    def test_subscriber_called(self, reporter):
        called = []
        reporter.subscribe(lambda e: called.append(e.event_type.value))
        reporter.on_event(OrchestrationEvent(
            event_type=OrchestrationEventType.WAVE_STARTED,
            mission_id="m1",
        ))
        assert "WAVE_STARTED" in called

    def test_get_summary(self, reporter):
        reporter.on_event(OrchestrationEvent(event_type=OrchestrationEventType.EXECUTION_STARTED, mission_id="m1"))
        reporter.on_event(OrchestrationEvent(event_type=OrchestrationEventType.PACKAGE_COMPLETED, mission_id="m1"))
        reporter.on_event(OrchestrationEvent(event_type=OrchestrationEventType.PACKAGE_COMPLETED, mission_id="m1"))
        summary = reporter.get_summary()
        assert summary["total_events"] == 3


class TestEscalationTrigger:

    @pytest.fixture
    def trigger(self):
        return EscalationTrigger()

    def test_package_failure_escalates(self, trigger):
        trigger.on_event(OrchestrationEvent(
            event_type=OrchestrationEventType.PACKAGE_FAILED,
            mission_id="m1", package_id="p1",
        ))
        escalations = trigger.get_escalations()
        assert len(escalations) >= 1

    def test_governance_failure_escalates_higher(self, trigger):
        trigger.on_event(OrchestrationEvent(
            event_type=OrchestrationEventType.PACKAGE_FAILED,
            mission_id="m1", package_id="p1",
            detail={"failure_class": "GOVERNANCE"},
        ))
        escalations = trigger.get_escalations()
        assert any(e["level"] == "SUPERVISOR" for e in escalations)

    def test_multiple_failures_escalate_to_committee(self, trigger):
        for i in range(3):
            trigger.on_event(OrchestrationEvent(
                event_type=OrchestrationEventType.PACKAGE_FAILED,
                mission_id="m1", package_id=f"p{i}",
            ))
        escalations = trigger.get_escalations()
        assert any(e["level"] == "COMMITTEE" for e in escalations)


# ── Orchestration Engine Integration Tests ─────────────────────

class TestOrchestrationEngine:

    @pytest.fixture
    def engine(self):
        eng = OrchestrationEngine()
        eng.register_specialist(MockLiteratureSpecialist())
        eng.register_specialist(MockMechanismSpecialist())
        eng.register_specialist(MockTranslationalSpecialist())
        return eng

    def test_register_specialist(self, engine):
        domains = engine.registry.list_domains()
        assert "LITERATURE" in domains
        assert "MECHANISM" in domains
        assert "TRANSLATIONAL" in domains

    def test_execute_simple_mission(self, engine):
        """Execute a simple mission with one specialist."""
        # Create a minimal mock manifest
        class MockPackage:
            def __init__(self, pid, domain_str):
                self.package_id = pid
                self.domain = domain_str
                self.inputs = type('obj', (object,), {'upstream_packages': []})()
                self.outputs = type('obj', (object,), {'artifacts': []})()

        class MockManifest:
            manifest_id = "test-m1"
            required_domains = ["LITERATURE"]
            work_packages = [MockPackage("p1", "LITERATURE")]
            dependency_graph = None

        result = engine.execute_manifest(MockManifest())
        assert result["state"] == "COMPLETED"
        assert result["packages_completed"] == 1
        assert result["packages_failed"] == 0
        assert "literature_evidence.json" in result["artifacts"]

    def test_execute_with_failing_specialist(self, engine):
        """Execute a mission with a failing specialist — should not crash engine."""
        engine.register_specialist(MockFailingSpecialist())

        class MockPackage:
            def __init__(self, pid, domain_str):
                self.package_id = pid
                self.domain = domain_str
                self.inputs = type('obj', (object,), {'upstream_packages': []})()
                self.outputs = type('obj', (object,), {'artifacts': []})()

        class MockManifest:
            manifest_id = "test-m2"
            required_domains = ["FAILING"]
            work_packages = [MockPackage("p1", "FAILING")]
            dependency_graph = None

        result = engine.execute_manifest(MockManifest())
        assert result["state"] == "FAILED"
        assert result["packages_failed"] == 1
        # Engine should still be operational

    def test_execution_history(self, engine):
        class MockPackage:
            def __init__(self, pid, domain_str):
                self.package_id = pid
                self.domain = domain_str
                self.inputs = type('obj', (object,), {'upstream_packages': []})()
                self.outputs = type('obj', (object,), {'artifacts': []})()

        class MockManifest:
            manifest_id = "test-m3"
            required_domains = ["LITERATURE"]
            work_packages = [MockPackage("p1", "LITERATURE")]
            dependency_graph = None

        engine.execute_manifest(MockManifest())
        history = engine.get_execution_history()
        assert len(history) == 1

    def test_certification(self, engine):
        cert = engine.generate_certification()
        assert cert["component"] == "ORCHESTRATION_ENGINE"
        assert cert["status"] == "CERTIFIED"
        assert len(cert["capabilities"]) >= 3
        assert "certification_hash" in cert

    def test_plugin_extensibility(self, engine):
        """New specialist can be added without modifying the engine."""
        initial_domains = len(engine.registry.list_domains())

        class NewSpecialist(SpecialistPlugin):
            @property
            def capability(self):
                return SpecialistCapability(
                    name="New Domain Specialist",
                    domain="NEW_DOMAIN",
                    version="1.0.0",
                    input_artifacts=[],
                    output_artifacts=["new_output.json"],
                )
            def execute(self, inputs, context):
                return {"artifacts": [{"name": "new_output.json"}]}

        engine.register_specialist(NewSpecialist())
        assert len(engine.registry.list_domains()) == initial_domains + 1
        assert "NEW_DOMAIN" in engine.registry.list_domains()

    def test_specialist_contract_validation(self, engine):
        """Specialists validate their own input contracts.
        
        Literature specialist has no input requirements, so any inputs pass.
        Mechanism specialist requires literature_evidence.json.
        """
        lit = engine.get_specialist("LITERATURE")
        # No inputs needed — any input set passes (empty required set is subset of anything)
        assert lit.validate_inputs({})
        assert lit.validate_inputs({"extra": "data"})  # Extra inputs are fine

        mech = engine.get_specialist("MECHANISM")
        # Mechanism requires literature_evidence.json
        assert mech.validate_inputs({"literature_evidence.json": "data"})
        assert not mech.validate_inputs({})  # Missing required input

    def test_retry_exhaustion(self, engine):
        """Retry manager exhausts after max retries."""
        retry = engine.retry_manager
        for _ in range(3):
            retry.record_retry("p1")
        assert retry.exhausted("p1")
        assert not retry.should_retry("p1", FailureClass.TRANSIENT)


# ── Integration Scenario: Full Multi-Agent Workflow ────────────

class TestMultiAgentWorkflow:

    def test_full_parallel_execution(self):
        """Execute a full multi-agent workflow with parallel waves.

        Wave 1: Literature (parallel)
        Wave 2: Mechanism (depends on Literature)
        Wave 3: Translational (depends on Mechanism + Literature)
        """
        engine = OrchestrationEngine()
        engine.register_specialist(MockLiteratureSpecialist())
        engine.register_specialist(MockMechanismSpecialist())
        engine.register_specialist(MockTranslationalSpecialist())

        class MockPackage:
            def __init__(self, pid, domain_str, upstream=None):
                self.package_id = pid
                self.domain = domain_str
                self.inputs = type('obj', (object,), {
                    'upstream_packages': upstream or [],
                })()
                self.outputs = type('obj', (object,), {'artifacts': []})()

        # Build a DAG-like waves structure
        p1 = MockPackage("lit-1", "LITERATURE")
        p2 = MockPackage("mech-1", "MECHANISM", ["literature_evidence.json"])
        p3 = MockPackage("trans-1", "TRANSLATIONAL",
                         ["mechanism_map.json", "literature_evidence.json"])

        class MockDAG:
            @staticmethod
            def execution_order():
                return [[p1.package_id], [p2.package_id], [p3.package_id]]

        class MockManifest:
            manifest_id = "full-workflow-1"
            required_domains = ["LITERATURE", "MECHANISM", "TRANSLATIONAL"]
            work_packages = [p1, p2, p3]
            dependency_graph = MockDAG()

        result = engine.execute_manifest(MockManifest())
        assert result["state"] == "COMPLETED"
        assert result["packages_completed"] == 3
        assert result["packages_failed"] == 0

        # Verify all artifacts produced
        artifacts = result["artifacts"]
        assert "literature_evidence.json" in artifacts
        assert "mechanism_map.json" in artifacts
        assert "translational_assessment.json" in artifacts

    def test_specialist_does_not_perform_scientific_reasoning(self):
        """Principle: the orchestrator coordinates — it does not perform work.

        The engine should never produce scientific conclusions.
        It only manages execution flow.
        """
        engine = OrchestrationEngine()
        # Engine without any scientific knowledge
        assert len(engine.registry.list_domains()) == 0

        # Register a specialist — engine still doesn't know what the specialist does
        engine.register_specialist(MockLiteratureSpecialist())
        # Engine knows domains but not what they compute
        cert = engine.generate_certification()
        assert cert["principle"] == "The orchestrator coordinates work — it does not perform work."
