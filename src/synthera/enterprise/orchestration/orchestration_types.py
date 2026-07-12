"""Orchestration Types — plugin-based, contract-driven multi-agent execution.

Foundation for the Multi-Agent Orchestration Engine. Defines:
- Specialist plugins with versioned interfaces
- Execution state machine
- Artifact contracts for inter-specialist communication
- Event-driven coordination primitives
- Checkpoint and recovery structures

Architecture: plugin-based specialists, contract-based communication,
versioned interfaces, event-driven coordination, replaceable schedulers.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Protocol
from uuid import uuid4


# ── Execution States ──

class PackageState(str, Enum):
    PENDING = "PENDING"
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRYING = "RETRYING"
    SKIPPED = "SKIPPED"
    BLOCKED = "BLOCKED"


class MissionExecutionState(str, Enum):
    PLANNED = "PLANNED"
    EXECUTING = "EXECUTING"
    WAVE_IN_PROGRESS = "WAVE_IN_PROGRESS"
    WAVE_COMPLETE = "WAVE_COMPLETE"
    COMMITTEE_PENDING = "COMMITTEE_PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    PAUSED = "PAUSED"


class FailureClass(str, Enum):
    TRANSIENT = "TRANSIENT"
    PERMANENT = "PERMANENT"
    DEPENDENCY = "DEPENDENCY"
    TIMEOUT = "TIMEOUT"
    RESOURCE = "RESOURCE"
    GOVERNANCE = "GOVERNANCE"


class EscalationLevel(str, Enum):
    NONE = "NONE"
    SPECIALIST_LEAD = "SPECIALIST_LEAD"
    SUPERVISOR = "SUPERVISOR"
    COMMITTEE = "COMMITTEE"
    HUMAN_INTERVENTION = "HUMAN_INTERVENTION"


# ── Artifact Contracts ──

@dataclass
class ArtifactRef:
    """Reference to an artifact produced by a specialist."""
    artifact_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    content_type: str = "application/json"
    producer_package_id: str = ""
    producer_domain: str = ""
    size_bytes: int = 0
    sha256_hash: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "artifact_id": self.artifact_id,
            "name": self.name,
            "content_type": self.content_type,
            "producer_package_id": self.producer_package_id,
            "producer_domain": self.producer_domain,
            "size_bytes": self.size_bytes,
            "sha256_hash": self.sha256_hash,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }


@dataclass
class ArtifactBus:
    """In-memory artifact exchange bus between specialists.

    Downstream packages subscribe to upstream artifacts by name.
    The bus routes artifacts from producers to consumers based on
    contract matching.
    """
    artifacts: dict[str, ArtifactRef] = field(default_factory=dict)
    subscriptions: dict[str, list[str]] = field(default_factory=dict)

    def publish(self, artifact: ArtifactRef) -> None:
        """Publish an artifact to the bus."""
        self.artifacts[artifact.name] = artifact

    def subscribe(self, package_id: str, artifact_name: str) -> None:
        """Subscribe a package to an artifact."""
        if artifact_name not in self.subscriptions:
            self.subscriptions[artifact_name] = []
        if package_id not in self.subscriptions[artifact_name]:
            self.subscriptions[artifact_name].append(package_id)

    def get(self, artifact_name: str) -> ArtifactRef | None:
        """Get an artifact by name."""
        return self.artifacts.get(artifact_name)

    def is_available(self, artifact_name: str) -> bool:
        """Check if an artifact is available."""
        return artifact_name in self.artifacts

    def list_available(self) -> list[str]:
        return list(self.artifacts.keys())

    def to_dict(self) -> dict:
        return {
            "artifact_count": len(self.artifacts),
            "artifacts": [a.to_dict() for a in self.artifacts.values()],
            "subscriptions": self.subscriptions,
        }


# ── Specialist Plugin Interface ──

@dataclass
class SpecialistCapability:
    """Capability declaration for a specialist plugin."""
    capability_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    domain: str = ""
    version: str = "1.0.0"
    input_artifacts: list[str] = field(default_factory=list)
    output_artifacts: list[str] = field(default_factory=list)
    min_confidence: float = 0.60
    max_duration_minutes: int = 30
    retry_max: int = 3

    def to_dict(self) -> dict:
        return {
            "capability_id": self.capability_id,
            "name": self.name,
            "description": self.description,
            "domain": self.domain,
            "version": self.version,
            "input_artifacts": self.input_artifacts,
            "output_artifacts": self.output_artifacts,
        }


class SpecialistPlugin(ABC):
    """Abstract base for all specialist agent plugins.

    Every specialist must implement:
    - capability: declares what it produces/consumes
    - execute: performs the specialist's work given inputs
    - version: versioned interface for upgradeability

    New specialists are added by implementing this interface —
    no orchestrator modification required.
    """

    @property
    @abstractmethod
    def capability(self) -> SpecialistCapability:
        """Declare this specialist's capabilities and contracts."""
        ...

    @abstractmethod
    def execute(self, inputs: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        """Execute the specialist's work.

        Args:
            inputs: Artifacts from upstream packages (keyed by name)
            context: Execution context (tenant_id, workflow_id, etc.)

        Returns:
            Dict with 'artifacts' (list of ArtifactRef) and 'metadata'
        """
        ...

    @property
    def version(self) -> str:
        return self.capability.version

    def validate_inputs(self, inputs: dict[str, Any]) -> bool:
        """Validate that required input artifacts are present."""
        required = set(self.capability.input_artifacts)
        available = set(inputs.keys())
        return required.issubset(available)


# ── Execution Tracking ──

@dataclass
class PackageExecutionRecord:
    """Execution record for a single work package."""
    package_id: str = ""
    package_name: str = ""
    domain: str = ""
    state: PackageState = PackageState.PENDING
    attempt_number: int = 0
    started_at: str = ""
    completed_at: str = ""
    duration_ms: float = 0.0
    error_message: str = ""
    failure_class: FailureClass | None = None
    artifacts_produced: list[str] = field(default_factory=list)
    retry_count: int = 0
    escalated: bool = False
    escalation_level: EscalationLevel = EscalationLevel.NONE

    def to_dict(self) -> dict:
        return {
            "package_id": self.package_id,
            "package_name": self.package_name,
            "domain": self.domain,
            "state": self.state.value,
            "attempt_number": self.attempt_number,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "duration_ms": self.duration_ms,
            "error_message": self.error_message,
            "failure_class": self.failure_class.value if self.failure_class else None,
            "artifacts_produced": self.artifacts_produced,
            "retry_count": self.retry_count,
            "escalated": self.escalated,
        }


@dataclass
class MissionExecutionRecord:
    """Execution record for an entire mission."""
    mission_id: str = ""
    manifest_id: str = ""
    state: MissionExecutionState = MissionExecutionState.PLANNED
    current_wave: int = 0
    total_waves: int = 0
    package_records: dict[str, PackageExecutionRecord] = field(default_factory=dict)
    started_at: str = ""
    completed_at: str = ""
    total_duration_ms: float = 0.0
    packages_completed: int = 0
    packages_failed: int = 0
    artifacts_produced: int = 0
    escalations: int = 0
    audit_events: list[dict] = field(default_factory=list)

    def progress_pct(self) -> float:
        total = len(self.package_records)
        if total == 0:
            return 0.0
        completed = sum(
            1 for r in self.package_records.values()
            if r.state in (PackageState.COMPLETED, PackageState.SKIPPED)
        )
        return round(completed / total * 100, 1)

    def all_complete(self) -> bool:
        return all(
            r.state in (PackageState.COMPLETED, PackageState.SKIPPED)
            for r in self.package_records.values()
        )

    def has_failures(self) -> bool:
        return any(
            r.state == PackageState.FAILED
            for r in self.package_records.values()
        )

    def to_dict(self) -> dict:
        return {
            "mission_id": self.mission_id,
            "manifest_id": self.manifest_id,
            "state": self.state.value,
            "current_wave": self.current_wave,
            "total_waves": self.total_waves,
            "progress_pct": self.progress_pct(),
            "packages_completed": self.packages_completed,
            "packages_failed": self.packages_failed,
            "artifacts_produced": self.artifacts_produced,
            "escalations": self.escalations,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "total_duration_ms": self.total_duration_ms,
            "package_records": [
                r.to_dict() for r in self.package_records.values()
            ],
        }


# ── Checkpoint ──

@dataclass
class ExecutionCheckpoint:
    """Execution checkpoint for pause/resume/recovery."""
    checkpoint_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    wave: int = 0
    package_states: dict[str, PackageState] = field(default_factory=dict)
    artifact_bus_snapshot: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    sha256_hash: str = ""

    def compute_hash(self) -> str:
        content = (
            f"{self.checkpoint_id}{self.mission_id}{self.wave}"
            f"{sorted(self.package_states.items())}"
            f"{self.created_at}"
        )
        self.sha256_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.sha256_hash

    def to_dict(self) -> dict:
        return {
            "checkpoint_id": self.checkpoint_id,
            "mission_id": self.mission_id,
            "wave": self.wave,
            "package_states": {k: v.value for k, v in self.package_states.items()},
            "artifact_count": len(self.artifact_bus_snapshot),
            "created_at": self.created_at,
            "sha256_hash": self.sha256_hash,
        }


# ── Events ──

class OrchestrationEventType(str, Enum):
    EXECUTION_STARTED = "EXECUTION_STARTED"
    WAVE_STARTED = "WAVE_STARTED"
    WAVE_COMPLETED = "WAVE_COMPLETED"
    PACKAGE_STARTED = "PACKAGE_STARTED"
    PACKAGE_COMPLETED = "PACKAGE_COMPLETED"
    PACKAGE_FAILED = "PACKAGE_FAILED"
    PACKAGE_RETRYING = "PACKAGE_RETRYING"
    ESCALATION_TRIGGERED = "ESCALATION_TRIGGERED"
    CHECKPOINT_CREATED = "CHECKPOINT_CREATED"
    CHECKPOINT_RESTORED = "CHECKPOINT_RESTORED"
    EXECUTION_COMPLETED = "EXECUTION_COMPLETED"
    EXECUTION_FAILED = "EXECUTION_FAILED"
    EXECUTION_PAUSED = "EXECUTION_PAUSED"


@dataclass
class OrchestrationEvent:
    """An event in the orchestration event stream."""
    event_id: str = field(default_factory=lambda: str(uuid4()))
    event_type: OrchestrationEventType = OrchestrationEventType.EXECUTION_STARTED
    mission_id: str = ""
    package_id: str = ""
    detail: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "mission_id": self.mission_id,
            "package_id": self.package_id,
            "detail": self.detail,
            "timestamp": self.timestamp,
        }


# ── Scheduler Interface (pluggable) ──

class SchedulerStrategy(ABC):
    """Abstract scheduler strategy — pluggable scheduling algorithm.

    Implementations:
    - WaveScheduler: DAG-based wave execution (default)
    - PriorityScheduler: priority-based within waves
    - ResourceAwareScheduler: resource-constrained scheduling
    """

    @abstractmethod
    def schedule(
        self,
        waves: list[list[str]],
        package_states: dict[str, PackageState],
        dependencies: dict[str, list[str]],
    ) -> list[str]:
        """Return the next set of package IDs to execute."""
        ...


# ── Observer Interface ──

class ExecutionObserver(ABC):
    """Observer interface for monitoring execution progress.

    Implementations:
    - ProgressReporter: logs progress to console/file
    - EscalationTrigger: watches for escalation conditions
    - AuditLogger: records all events to audit trail
    """

    @abstractmethod
    def on_event(self, event: OrchestrationEvent) -> None:
        """Handle an orchestration event."""
        ...
