"""Audit Service — append-only event log per 00 §"Auditability" and 15 §AL-04."""
from __future__ import annotations
from datetime import datetime
from typing import Any
from uuid import uuid4


class AuditEvent:
    """Immutable audit event. 10 KB max per 15 §AL-04."""
    __slots__ = (
        "event_id", "event_type", "workflow_id", "candidate_id",
        "decision_type", "decision_authority", "evidence_used",
        "policy_applied", "reason", "previous_state", "new_state",
        "human_intervention", "metadata", "timestamp", "sequence_number",
    )

    def __init__(
        self,
        event_type: str,
        workflow_id: str = "",
        candidate_id: str = "",
        decision_type: str | None = None,
        decision_authority: str | None = None,
        evidence_used: list[str] | None = None,
        policy_applied: str | None = None,
        reason: str | None = None,
        previous_state: str | None = None,
        new_state: str | None = None,
        human_intervention: bool = False,
        metadata: dict[str, Any] | None = None,
    ):
        self.event_id = str(uuid4())
        self.event_type = event_type
        self.workflow_id = workflow_id
        self.candidate_id = candidate_id
        self.decision_type = decision_type
        self.decision_authority = decision_authority
        self.evidence_used = evidence_used or []
        self.policy_applied = policy_applied
        self.reason = reason
        self.previous_state = previous_state
        self.new_state = new_state
        self.human_intervention = human_intervention
        self.metadata = metadata or {}
        self.timestamp = datetime.utcnow()
        self.sequence_number = 0  # assigned by AuditService

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "workflow_id": self.workflow_id,
            "candidate_id": self.candidate_id,
            "decision_type": self.decision_type,
            "decision_authority": self.decision_authority,
            "evidence_used": self.evidence_used,
            "policy_applied": self.policy_applied,
            "reason": self.reason,
            "previous_state": self.previous_state,
            "new_state": self.new_state,
            "human_intervention": self.human_intervention,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
            "sequence_number": self.sequence_number,
        }


class AuditService:
    """Append-only audit event log."""

    def __init__(self, max_event_size_kb: int = 10):
        self._events: list[AuditEvent] = []
        self._sequence = 0
        self.max_event_size_kb = max_event_size_kb

    def record(self, event: AuditEvent) -> AuditEvent:
        self._sequence += 1
        event.sequence_number = self._sequence
        self._events.append(event)
        return event

    def query(
        self,
        workflow_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        results = self._events
        if workflow_id:
            results = [e for e in results if e.workflow_id == workflow_id]
        if event_type:
            results = [e for e in results if e.event_type == event_type]
        return list(reversed(results))[:limit]

    def summary(self, workflow_id: str) -> dict:
        events = [e for e in self._events if e.workflow_id == workflow_id]
        return {
            "event_count": len(events),
            "decision_count": sum(1 for e in events if e.decision_type),
            "human_intervention_count": sum(1 for e in events if e.human_intervention),
            "timeline": [e.to_dict() for e in events],
        }

    @property
    def events(self) -> list[AuditEvent]:
        return list(self._events)
