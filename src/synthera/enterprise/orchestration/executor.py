"""Executor — concurrent parallel wave executor.

Executes work packages in parallel within a wave using thread pools.
Manages lifecycle: QUEUED → RUNNING → COMPLETED/FAILED.
Coordinates with the artifact bus for upstream artifact retrieval
and downstream artifact publishing.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Callable

from .orchestration_types import (
    PackageState, PackageExecutionRecord, ArtifactRef,
    ArtifactBus, FailureClass, OrchestrationEvent,
    OrchestrationEventType,
)


class WaveExecutor:
    """Concurrent wave-based work package executor.

    Executes all packages in a wave simultaneously using thread pools.
    Each package runs in isolation — failures in one package do not
    affect other packages in the same wave.
    """

    def __init__(self, max_workers: int = 8):
        self.max_workers = max_workers
        self._on_event: Callable[[OrchestrationEvent], None] | None = None
        self._execution_history: list[PackageExecutionRecord] = []

    def set_event_handler(self, handler: Callable[[OrchestrationEvent], None]) -> None:
        """Set the event handler for execution events."""
        self._on_event = handler

    def execute_wave(
        self,
        package_ids: list[str],
        package_fns: dict[str, Callable[[], dict[str, Any]]],
        package_records: dict[str, PackageExecutionRecord],
        artifact_bus: ArtifactBus,
        mission_id: str = "",
    ) -> dict[str, PackageExecutionRecord]:
        """Execute all packages in a wave in parallel.

        Args:
            package_ids: Package IDs to execute
            package_fns: Dict of package_id → callable that executes the work
            package_records: Current execution records (mutated in-place)
            artifact_bus: Shared artifact bus for artifact exchange
            mission_id: Mission identifier for event context

        Returns:
            Updated package_records
        """
        if not package_ids:
            return package_records

        self._emit(OrchestrationEvent(
            event_type=OrchestrationEventType.WAVE_STARTED,
            mission_id=mission_id,
            detail={"packages": package_ids},
        ))

        with ThreadPoolExecutor(max_workers=min(self.max_workers, len(package_ids))) as executor:
            futures = {}
            for pid in package_ids:
                if pid not in package_fns:
                    record = package_records.get(pid) or PackageExecutionRecord(package_id=pid)
                    record.state = PackageState.SKIPPED
                    record.error_message = f"No executor registered for package {pid}"
                    package_records[pid] = record
                    continue

                record = package_records.get(pid) or PackageExecutionRecord(package_id=pid)
                record.attempt_number += 1
                record.state = PackageState.RUNNING
                record.started_at = datetime.now(timezone.utc).isoformat()
                package_records[pid] = record

                self._emit(OrchestrationEvent(
                    event_type=OrchestrationEventType.PACKAGE_STARTED,
                    mission_id=mission_id,
                    package_id=pid,
                ))

                future = executor.submit(package_fns[pid])
                futures[future] = pid

            for future in as_completed(futures):
                pid = futures[future]
                record = package_records[pid]
                start = time.time()

                try:
                    result = future.result()
                    elapsed_ms = (time.time() - start) * 1000

                    record.state = PackageState.COMPLETED
                    record.duration_ms = elapsed_ms
                    record.completed_at = datetime.now(timezone.utc).isoformat()

                    # Publish produced artifacts to the bus
                    artifacts = result.get("artifacts", [])
                    for art_data in artifacts:
                        if isinstance(art_data, ArtifactRef):
                            artifact_bus.publish(art_data)
                            record.artifacts_produced.append(art_data.name)
                        elif isinstance(art_data, dict):
                            ref = ArtifactRef(
                                name=art_data.get("name", f"artifact-{pid}"),
                                producer_package_id=pid,
                                metadata=art_data,
                            )
                            artifact_bus.publish(ref)
                            record.artifacts_produced.append(ref.name)

                    self._emit(OrchestrationEvent(
                        event_type=OrchestrationEventType.PACKAGE_COMPLETED,
                        mission_id=mission_id,
                        package_id=pid,
                        detail={"duration_ms": elapsed_ms, "artifacts": record.artifacts_produced},
                    ))

                except Exception as e:
                    elapsed_ms = (time.time() - start) * 1000
                    record.state = PackageState.FAILED
                    record.duration_ms = elapsed_ms
                    record.error_message = str(e)
                    record.failure_class = self._classify_failure(e)
                    record.completed_at = datetime.now(timezone.utc).isoformat()

                    self._emit(OrchestrationEvent(
                        event_type=OrchestrationEventType.PACKAGE_FAILED,
                        mission_id=mission_id,
                        package_id=pid,
                        detail={"error": str(e), "failure_class": record.failure_class.value},
                    ))

                package_records[pid] = record

        self._emit(OrchestrationEvent(
            event_type=OrchestrationEventType.WAVE_COMPLETED,
            mission_id=mission_id,
            detail={"packages": package_ids},
        ))

        return package_records

    def get_execution_history(self) -> list[dict]:
        return [r.to_dict() for r in self._execution_history]

    # ── Internal ──

    def _emit(self, event: OrchestrationEvent) -> None:
        if self._on_event:
            self._on_event(event)

    @staticmethod
    def _classify_failure(exception: Exception) -> FailureClass:
        name = type(exception).__name__
        msg = str(exception).lower()

        if "timeout" in msg or "timed" in msg or "timeout" in name.lower():
            return FailureClass.TIMEOUT
        if "connection" in msg or "network" in msg or "unavailable" in msg:
            return FailureClass.TRANSIENT
        if "resource" in msg or "memory" in msg or "cpu" in msg:
            return FailureClass.RESOURCE
        if "governance" in msg or "policy" in msg or "violation" in msg:
            return FailureClass.GOVERNANCE
        if "dependency" in msg or "upstream" in msg:
            return FailureClass.DEPENDENCY
        return FailureClass.PERMANENT
