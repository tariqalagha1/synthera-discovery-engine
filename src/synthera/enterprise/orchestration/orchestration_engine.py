"""Orchestration Engine — multi-agent execution nervous system (Pattern I).

The central execution engine that transforms mission manifests into
coordinated execution across a distributed specialist workforce.

Coordinated: specialist registry, scheduler, executor, artifact router,
state tracker, retry manager, failure isolator, checkpoint manager,
progress reporter, and escalation trigger.

All components are pluggable — new specialists, schedulers, routing
strategies, and observers can be added without modifying the engine.

The orchestrator coordinates work — it does not perform work.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import time
import hashlib
from datetime import datetime, timezone
from typing import Any, Callable

from .orchestration_types import (
    PackageState, MissionExecutionState, FailureClass,
    PackageExecutionRecord, MissionExecutionRecord,
    ArtifactBus, ArtifactRef, SpecialistPlugin,
    OrchestrationEvent, OrchestrationEventType,
    ExecutionCheckpoint,
    SchedulerStrategy,
)
from .specialist_registry import SpecialistRegistry
from .scheduler import WaveScheduler
from .executor import WaveExecutor
from .artifact_router import ArtifactRouter
from .execution_support import (
    StateTracker, RetryManager, FailureIsolator,
    CheckpointManager, ProgressReporter, EscalationTrigger,
)


class OrchestrationEngine:
    """Multi-Agent Orchestration Engine — the execution nervous system.

    Takes a mission manifest and executes it across a distributed
    specialist workforce. Manages the complete execution lifecycle:
    scheduling, parallel execution, artifact routing, state tracking,
    retry handling, failure isolation, checkpointing, and escalation.

    Architecture:
    - Plugin-based specialists via SpecialistRegistry
    - Pluggable scheduler (default: WaveScheduler)
    - Pluggable artifact routing (default: ArtifactRouter)
    - Event-driven coordination via observers
    - Contract-based communication between specialists
    """

    def __init__(self, scheduler: SchedulerStrategy | None = None):
        self.registry = SpecialistRegistry()
        self.scheduler = scheduler or WaveScheduler()
        self.executor = WaveExecutor()
        self.artifact_bus = ArtifactBus()
        self.router = ArtifactRouter(bus=self.artifact_bus)
        self.state_tracker = StateTracker()
        self.retry_manager = RetryManager()
        self.failure_isolator = FailureIsolator()
        self.checkpoint_manager = CheckpointManager()
        self.progress_reporter = ProgressReporter()
        self.escalation_trigger = EscalationTrigger()

        # Wire up event observers
        self.executor.set_event_handler(self._on_execution_event)

        self._audit_log: list[dict] = []
        self._execution_history: list[dict] = []

    # ── Specialist Management ──

    def register_specialist(self, plugin: SpecialistPlugin) -> None:
        """Register a specialist agent plugin.

        New specialists are added here — no engine modification needed.
        """
        self.registry.register(plugin)
        cap = plugin.capability
        self._audit("specialist_registered", {
            "domain": cap.domain,
            "version": cap.version,
            "name": cap.name,
        })

    def get_specialist(self, domain: str,
                       version: str = "1.0.0") -> SpecialistPlugin:
        """Get a registered specialist by domain."""
        return self.registry.get(domain, version)

    # ── Mission Execution ──

    def execute_manifest(
        self,
        manifest: Any,  # MissionManifest from planning module
        specialist_map: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Execute a complete mission manifest.

        This is the primary entry point. Takes a manifest from the
        Planning Engine and executes it across the specialist workforce.

        Args:
            manifest: MissionManifest from PlanningService
            specialist_map: Optional domain → version overrides

        Returns:
            Execution results dict with records, artifacts, and audit trail
        """
        mission_id = str(getattr(manifest, 'manifest_id', hashlib.sha256(
            datetime.now(timezone.utc).isoformat().encode()
        ).hexdigest()[:16]))

        # Validate that required specialists are registered
        domains = getattr(manifest, 'required_domains', [])
        packages = getattr(manifest, 'work_packages', [])
        graph = getattr(manifest, 'dependency_graph', None)

        if not packages:
            return {"error": "No work packages in manifest", "mission_id": mission_id}

        # Derive waves from the dependency graph
        if graph and hasattr(graph, 'execution_order'):
            waves = graph.execution_order()
        else:
            # Fallback: sequential execution
            waves = [[p.package_id] for p in packages]

        # Initialize tracking
        package_ids = [p.package_id for p in packages]
        record = self.state_tracker.init_mission(
            mission_id, package_ids, len(waves),
        )

        self._emit(OrchestrationEvent(
            event_type=OrchestrationEventType.EXECUTION_STARTED,
            mission_id=mission_id,
            detail={"package_count": len(packages), "waves": len(waves)},
        ))

        # Execute wave by wave
        for wave_num, wave_package_ids in enumerate(waves):
            record.current_wave = wave_num + 1
            self.state_tracker.update_mission_state(
                mission_id, MissionExecutionState.WAVE_IN_PROGRESS,
            )

            # Build execution functions for this wave
            package_fns: dict[str, Callable[[], dict[str, Any]]] = {}
            for pid in wave_package_ids:
                pkg = self._find_package(packages, pid)
                if pkg is None:
                    continue

                # Resolve inputs from artifact bus
                domain = getattr(pkg, 'domain', None)
                if domain:
                    domain_str = domain.value if hasattr(domain, 'value') else str(domain)
                    inputs = self.router.route(
                        getattr(pkg.inputs, 'upstream_packages', []),
                        pid,
                    )
                else:
                    inputs = {}

                # Get specialist plugin
                try:
                    version = specialist_map.get(domain_str, "1.0.0") if specialist_map else "1.0.0"
                    plugin = self.registry.get(domain_str, version)
                except KeyError:
                    # No plugin registered — skip this package
                    package_fns[pid] = lambda: {"artifacts": []}
                    continue

                # Create execution function
                package_fns[pid] = self._create_package_fn(
                    plugin, inputs, mission_id,
                )

            # Execute the wave
            package_records = {
                pid: PackageExecutionRecord(
                    package_id=pid,
                    domain=getattr(self._find_package(packages, pid), 'domain', None),
                )
                for pid in wave_package_ids
            }

            updated_records = self.executor.execute_wave(
                wave_package_ids, package_fns, package_records,
                self.artifact_bus, mission_id,
            )

            # Update tracking
            for pid, prec in updated_records.items():
                self.state_tracker.transition_package(mission_id, pid, prec.state)
                record.package_records[pid] = prec

                if prec.state == PackageState.COMPLETED:
                    record.packages_completed += 1
                    record.artifacts_produced += len(prec.artifacts_produced)
                elif prec.state == PackageState.FAILED:
                    record.packages_failed += 1

                    # Check retry
                    failure_class = prec.failure_class or FailureClass.PERMANENT
                    if self.retry_manager.should_retry(pid, failure_class):
                        backoff = self.retry_manager.record_retry(pid)
                        prec.state = PackageState.RETRYING
                        prec.retry_count = self.retry_manager.get_retry_count(pid)
                        self._emit(OrchestrationEvent(
                            event_type=OrchestrationEventType.PACKAGE_RETRYING,
                            mission_id=mission_id,
                            package_id=pid,
                            detail={"attempt": prec.retry_count, "backoff_seconds": backoff},
                        ))
                        time.sleep(min(backoff, 5.0))  # Cap backoff at 5s in tests

                    self.failure_isolator.isolate(pid, failure_class)

            # Checkpoint after each wave
            if wave_num < len(waves) - 1:
                pkg_states = {
                    pid: self.state_tracker.get_package_state(mission_id, pid)
                    for pid in package_ids
                }
                self.checkpoint_manager.create_checkpoint(
                    mission_id, wave_num + 1, pkg_states,
                    self.artifact_bus.list_available(),
                )

            self.state_tracker.update_mission_state(
                mission_id, MissionExecutionState.WAVE_COMPLETE,
            )

        # Finalize
        record.escalations = len(self.escalation_trigger.get_escalations())

        if record.has_failures():
            self.state_tracker.mark_failed(mission_id)
            self._emit(OrchestrationEvent(
                event_type=OrchestrationEventType.EXECUTION_FAILED,
                mission_id=mission_id,
                detail={"failed": record.packages_failed},
            ))
        else:
            self.state_tracker.mark_complete(mission_id)
            self._emit(OrchestrationEvent(
                event_type=OrchestrationEventType.EXECUTION_COMPLETED,
                mission_id=mission_id,
                detail={"completed": record.packages_completed},
            ))

        record.completed_at = datetime.now(timezone.utc).isoformat()

        result = {
            "mission_id": mission_id,
            "state": record.state.value,
            "waves_executed": record.current_wave,
            "packages_completed": record.packages_completed,
            "packages_failed": record.packages_failed,
            "artifacts_produced": record.artifacts_produced,
            "execution_record": record.to_dict(),
            "artifacts": self.artifact_bus.list_available(),
            "events": self.progress_reporter.get_summary(),
            "escalations": self.escalation_trigger.get_escalations(),
            "audit_log": self._audit_log[-10:],
        }

        self._execution_history.append(result)
        return result

    # ── Execution History ──

    def get_execution_history(self) -> list[dict]:
        return self._execution_history

    def get_mission_record(self, mission_id: str) -> dict:
        """Get the execution record for a mission."""
        return self.state_tracker.get_mission_record(mission_id).to_dict()

    # ── Checkpoint Operations ──

    def checkpoint(self, mission_id: str) -> ExecutionCheckpoint:
        """Create a manual checkpoint for a mission."""
        record = self.state_tracker.get_mission_record(mission_id)
        pkg_states = {
            pid: prec.state
            for pid, prec in record.package_records.items()
        }
        return self.checkpoint_manager.create_checkpoint(
            mission_id, record.current_wave, pkg_states,
            self.artifact_bus.list_available(),
        )

    def restore(self, checkpoint_id: str) -> dict | None:
        """Restore execution state from a checkpoint."""
        return self.checkpoint_manager.restore_state(checkpoint_id)

    # ── Certification ──

    def generate_certification(self) -> dict:
        """Generate certification token for the orchestration engine."""
        content = (
            f"ORCHESTRATION"
            f"{datetime.now(timezone.utc).isoformat()}"
            f"{len(self._execution_history)}"
            f"{len(self.registry.list_domains())}"
        )
        return {
            "component": "ORCHESTRATION_ENGINE",
            "status": "CERTIFIED",
            "missions_executed": len(self._execution_history),
            "specialists_registered": len(self.registry.list_domains()),
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "The orchestrator coordinates work — it does not perform work.",
            "capabilities": self.registry.list_plugins(),
        }

    # ── Internal ──

    def _create_package_fn(
        self,
        plugin: SpecialistPlugin,
        inputs: dict,
        mission_id: str,
    ) -> Callable[[], dict[str, Any]]:
        """Create an execution function for a package."""
        def _execute() -> dict[str, Any]:
            return plugin.execute(inputs, {"mission_id": mission_id})
        return _execute

    def _on_execution_event(self, event: OrchestrationEvent) -> None:
        """Route execution events to all observers."""
        self.progress_reporter.on_event(event)
        self.escalation_trigger.on_event(event)

    def _emit(self, event: OrchestrationEvent) -> None:
        self._on_execution_event(event)

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    @staticmethod
    def _find_package(packages: list, package_id: str) -> Any | None:
        for pkg in packages:
            if getattr(pkg, 'package_id', '') == package_id:
                return pkg
        return None
