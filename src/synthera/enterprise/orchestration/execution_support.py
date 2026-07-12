"""Execution Support Modules — state tracker, retry, failure isolation,
checkpointing, and progress reporting.

Each module is single-purpose, independently testable, and replaceable.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import time
import hashlib
from datetime import datetime, timezone
from typing import Any, Callable

from .orchestration_types import (
    PackageState, PackageExecutionRecord,
    MissionExecutionRecord, MissionExecutionState,
    FailureClass, EscalationLevel,
    ExecutionCheckpoint, OrchestrationEvent,
    OrchestrationEventType, ExecutionObserver,
)


# ── State Tracker ──

class StateTracker:
    """Tracks execution state for all packages in a mission.

    Maintains the single source of truth for package states,
    handles state transitions, and provides progress queries.
    """

    def __init__(self):
        self._missions: dict[str, MissionExecutionRecord] = {}
        self._package_states: dict[str, dict[str, PackageState]] = {}

    def init_mission(self, mission_id: str, package_ids: list[str],
                     total_waves: int = 0) -> MissionExecutionRecord:
        """Initialize tracking for a new mission execution."""
        record = MissionExecutionRecord(
            mission_id=mission_id,
            total_waves=total_waves,
            state=MissionExecutionState.EXECUTING,
            started_at=datetime.now(timezone.utc).isoformat(),
        )
        self._missions[mission_id] = record
        self._package_states[mission_id] = {
            pid: PackageState.PENDING for pid in package_ids
        }
        return record

    def transition_package(self, mission_id: str, package_id: str,
                           new_state: PackageState) -> None:
        """Transition a package to a new state."""
        if mission_id in self._package_states:
            self._package_states[mission_id][package_id] = new_state

    def get_package_state(self, mission_id: str,
                          package_id: str) -> PackageState:
        """Get the current state of a package."""
        return self._package_states.get(mission_id, {}).get(
            package_id, PackageState.PENDING,
        )

    def get_mission_record(self, mission_id: str) -> MissionExecutionRecord:
        """Get the mission execution record."""
        if mission_id not in self._missions:
            raise KeyError(f"Mission '{mission_id}' not tracked")
        return self._missions[mission_id]

    def update_mission_state(self, mission_id: str,
                             new_state: MissionExecutionState) -> None:
        """Update the mission execution state."""
        if mission_id in self._missions:
            self._missions[mission_id].state = new_state

    def mark_complete(self, mission_id: str) -> None:
        """Mark a mission as complete."""
        if mission_id in self._missions:
            rec = self._missions[mission_id]
            rec.state = MissionExecutionState.COMPLETED
            rec.completed_at = datetime.now(timezone.utc).isoformat()

    def mark_failed(self, mission_id: str) -> None:
        """Mark a mission as failed."""
        if mission_id in self._missions:
            self._missions[mission_id].state = MissionExecutionState.FAILED


# ── Retry Manager ──

class RetryManager:
    """Manages retry logic with exponential backoff.

    Respects governance limits on retry counts.
    Tracks retry attempts per package.
    """

    def __init__(self, max_retries: int = 3, base_backoff_seconds: float = 1.0):
        self.max_retries = max_retries
        self.base_backoff_seconds = base_backoff_seconds
        self._retry_counts: dict[str, int] = {}

    def should_retry(self, package_id: str,
                     failure_class: FailureClass) -> bool:
        """Determine if a failed package should be retried.

        Args:
            package_id: The package that failed
            failure_class: Class of failure

        Returns:
            True if retry should be attempted
        """
        if failure_class == FailureClass.PERMANENT:
            return False
        if failure_class == FailureClass.GOVERNANCE:
            return False

        count = self._retry_counts.get(package_id, 0)
        return count < self.max_retries

    def record_retry(self, package_id: str) -> float:
        """Record a retry attempt and return the backoff delay in seconds.

        Returns:
            Backoff delay in seconds (exponential)
        """
        count = self._retry_counts.get(package_id, 0) + 1
        self._retry_counts[package_id] = count

        # Exponential backoff: 1s, 2s, 4s, 8s...
        return self.base_backoff_seconds * (2 ** (count - 1))

    def reset(self, package_id: str) -> None:
        """Reset retry count for a package."""
        self._retry_counts.pop(package_id, None)

    def get_retry_count(self, package_id: str) -> int:
        """Get the current retry count for a package."""
        return self._retry_counts.get(package_id, 0)

    def exhausted(self, package_id: str) -> bool:
        """Check if retries are exhausted for a package."""
        return self._retry_counts.get(package_id, 0) >= self.max_retries


# ── Failure Isolator ──

class FailureIsolator:
    """Isolates failures to prevent cascading across wave boundaries.

    Ensures that a failure in one package does not:
    - Interrupt other packages in the same wave
    - Corrupt the artifact bus
    - Prevent independent downstream packages from executing
    """

    def __init__(self):
        self._isolated_packages: set[str] = set()

    def isolate(self, package_id: str, failure_class: FailureClass) -> None:
        """Isolate a failed package.

        Packages with GOVERNANCE or PERMANENT failures are isolated
        from further execution. TRANSIENT failures are allowed to retry.
        """
        if failure_class in (FailureClass.PERMANENT, FailureClass.GOVERNANCE):
            self._isolated_packages.add(package_id)

    def is_isolated(self, package_id: str) -> bool:
        """Check if a package has been isolated."""
        return package_id in self._isolated_packages

    def can_proceed_without(self, failed_package_id: str,
                            consumer_package_ids: list[str]) -> bool:
        """Check if downstream packages can proceed despite this failure.

        If the consumer packages have alternative upstream sources
        or the failed package is non-critical, they can proceed.
        """
        # For now, isolated packages block their direct consumers
        return failed_package_id not in self._isolated_packages

    def reset(self) -> None:
        """Reset all isolations."""
        self._isolated_packages.clear()


# ── Checkpoint Manager ──

class CheckpointManager:
    """Manages execution checkpoints for pause/resume/recovery.

    Checkpoints capture the complete execution state at a point in time,
    enabling recovery from interruptions without losing work.
    """

    def __init__(self):
        self._checkpoints: dict[str, ExecutionCheckpoint] = {}
        self._by_mission: dict[str, list[str]] = {}

    def create_checkpoint(
        self,
        mission_id: str,
        wave: int,
        package_states: dict[str, PackageState],
        artifact_names: list[str],
    ) -> ExecutionCheckpoint:
        """Create an execution checkpoint.

        Args:
            mission_id: The mission being executed
            wave: Current wave number
            package_states: Current states of all packages
            artifact_names: Artifacts produced so far

        Returns:
            ExecutionCheckpoint with SHA-256 hash
        """
        checkpoint = ExecutionCheckpoint(
            mission_id=mission_id,
            wave=wave,
            package_states=dict(package_states),
            artifact_bus_snapshot=list(artifact_names),
        )
        checkpoint.compute_hash()

        self._checkpoints[checkpoint.checkpoint_id] = checkpoint
        if mission_id not in self._by_mission:
            self._by_mission[mission_id] = []
        self._by_mission[mission_id].append(checkpoint.checkpoint_id)

        return checkpoint

    def get_latest(self, mission_id: str) -> ExecutionCheckpoint | None:
        """Get the latest checkpoint for a mission."""
        cids = self._by_mission.get(mission_id, [])
        if not cids:
            return None
        return self._checkpoints.get(cids[-1])

    def list_checkpoints(self, mission_id: str) -> list[dict]:
        """List all checkpoints for a mission."""
        cids = self._by_mission.get(mission_id, [])
        return [self._checkpoints[cid].to_dict() for cid in cids]

    def restore_state(self, checkpoint_id: str) -> dict | None:
        """Restore execution state from a checkpoint.

        Returns:
            Dict with package_states and artifact_names, or None
        """
        checkpoint = self._checkpoints.get(checkpoint_id)
        if checkpoint is None:
            return None

        return {
            "package_states": dict(checkpoint.package_states),
            "artifact_names": list(checkpoint.artifact_bus_snapshot),
            "wave": checkpoint.wave,
        }


# ── Progress Reporter ──

class ProgressReporter(ExecutionObserver):
    """Reports execution progress to registered observers.

    Implements ExecutionObserver interface. Logs progress events
    and provides summary statistics.
    """

    def __init__(self):
        self._events: list[OrchestrationEvent] = []
        self._subscribers: list[Callable[[OrchestrationEvent], None]] = []

    def subscribe(self, callback: Callable[[OrchestrationEvent], None]) -> None:
        """Subscribe to execution events."""
        self._subscribers.append(callback)

    def on_event(self, event: OrchestrationEvent) -> None:
        """Handle an orchestration event."""
        self._events.append(event)
        for callback in self._subscribers:
            try:
                callback(event)
            except Exception:
                pass  # Observer failures don't block execution

    def get_events(self, event_type: OrchestrationEventType | None = None) -> list[dict]:
        """Get events, optionally filtered by type."""
        if event_type:
            return [e.to_dict() for e in self._events if e.event_type == event_type]
        return [e.to_dict() for e in self._events]

    def get_summary(self) -> dict:
        """Get execution progress summary."""
        by_type: dict[str, int] = {}
        for e in self._events:
            key = e.event_type.value
            by_type[key] = by_type.get(key, 0) + 1

        return {
            "total_events": len(self._events),
            "by_type": by_type,
        }

    def clear(self) -> None:
        self._events.clear()


# ── Escalation Trigger ──

class EscalationTrigger(ExecutionObserver):
    """Watches execution events and triggers escalations when needed.

    Escalation rules:
    - PACKAGE_FAILED → SPECIALIST_LEAD after max retries
    - GOVERNANCE failure → SUPERVISOR immediately
    - 3+ failures in a wave → COMMITTEE
    - EXECUTION_FAILED → HUMAN_INTERVENTION
    """

    ESCALATION_RULES = {
        OrchestrationEventType.PACKAGE_FAILED: EscalationLevel.SPECIALIST_LEAD,
        OrchestrationEventType.EXECUTION_FAILED: EscalationLevel.HUMAN_INTERVENTION,
    }

    def __init__(self):
        self._escalations: list[dict] = []
        self._failure_count: dict[str, int] = {}

    def on_event(self, event: OrchestrationEvent) -> None:
        """Check for escalation conditions on each event."""
        level = self.ESCALATION_RULES.get(event.event_type)

        if event.event_type == OrchestrationEventType.PACKAGE_FAILED:
            mission_id = event.mission_id
            self._failure_count[mission_id] = self._failure_count.get(mission_id, 0) + 1

            failure_class = event.detail.get("failure_class", "")
            if failure_class == "GOVERNANCE":
                level = EscalationLevel.SUPERVISOR
            elif self._failure_count.get(mission_id, 0) >= 3:
                level = EscalationLevel.COMMITTEE

        if level and level != EscalationLevel.NONE:
            self._escalations.append({
                "event_type": event.event_type.value,
                "mission_id": event.mission_id,
                "package_id": event.package_id,
                "level": level.value,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "detail": event.detail,
            })

    def get_escalations(self) -> list[dict]:
        return self._escalations

    def get_failure_count(self, mission_id: str) -> int:
        return self._failure_count.get(mission_id, 0)

    def reset(self) -> None:
        self._escalations.clear()
        self._failure_count.clear()
