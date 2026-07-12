"""
review_queue_service.py — Core scientific review queue with SLA enforcement.

Manages the lifecycle of review items through 7 states, with priority-based
ordering, tenant isolation, deterministic assignment, and aging analytics.

Architecture: Data plane operational service. No control plane changes.
No schema modifications. Tenant-scoped. Full audit trail.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from .types import ReviewState, ReviewPriority, ALLOWED_TRANSITIONS
from .sla_engine import SLAEngine
from .escalation_service import EscalationService, EscalationLevel
from .reminder_service import ReminderService
from .reviewer_assignment_engine import ReviewerAssignmentEngine, Reviewer


# ── Review Item ────────────────────────────────────────────────

@dataclass
class ReviewItem:
    """A single review item in the queue — tenant-scoped."""
    item_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    tenant_id: str = ""
    candidate_id: str = ""
    dossier_id: str = ""
    title: str = ""
    priority: ReviewPriority = ReviewPriority.NORMAL
    state: ReviewState = ReviewState.NEW
    assigned_reviewer: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    state_changed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: Optional[str] = None
    sla_target: Optional[dict[str, Any]] = None
    sla_breached: bool = False
    escalation_level: int = 0
    reminders_sent: int = 0
    annotations: list[dict[str, Any]] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def age_hours(self) -> float:
        """Age of item in hours since creation."""
        created = datetime.fromisoformat(self.created_at)
        delta = datetime.now(timezone.utc) - created
        return delta.total_seconds() / 3600

    def state_age_hours(self) -> float:
        """Hours in current state."""
        changed = datetime.fromisoformat(self.state_changed_at)
        delta = datetime.now(timezone.utc) - changed
        return delta.total_seconds() / 3600

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "tenant_id": self.tenant_id,
            "candidate_id": self.candidate_id,
            "dossier_id": self.dossier_id,
            "title": self.title,
            "priority": self.priority.value,
            "state": self.state.value,
            "assigned_reviewer": self.assigned_reviewer,
            "created_at": self.created_at,
            "state_changed_at": self.state_changed_at,
            "completed_at": self.completed_at,
            "age_hours": round(self.age_hours(), 1),
            "state_age_hours": round(self.state_age_hours(), 1),
            "sla_target": self.sla_target,
            "sla_breached": self.sla_breached,
            "escalation_level": self.escalation_level,
            "reminders_sent": self.reminders_sent,
        }


# ── Review Queue Service ───────────────────────────────────────

class ReviewQueueService:
    """
    Core review queue with SLA enforcement.

    Responsibilities:
    - Manage review item lifecycle (NEW → COMPLETED/REJECTED)
    - Enforce deterministic state transitions
    - Prioritize queue by priority level + age
    - Integrate SLA timers, escalation, reminders, and assignment
    - Tenant-scoped with full audit history per item
    """

    def __init__(self, tenant_id: str):
        if not tenant_id:
            raise ValueError("tenant_id is required for tenant isolation")
        self.tenant_id = tenant_id
        self._items: dict[str, ReviewItem] = {}
        self._sla = SLAEngine()
        self._escalation = EscalationService(tenant_id)
        self._reminders = ReminderService()
        self._assigner = ReviewerAssignmentEngine(tenant_id)
        self._audit_events: list[dict[str, Any]] = []

    # ── Item Lifecycle ──────────────────────────────────────────

    def enqueue(
        self,
        candidate_id: str,
        dossier_id: str,
        title: str = "",
        priority: ReviewPriority = ReviewPriority.NORMAL,
        metadata: Optional[dict[str, Any]] = None,
    ) -> ReviewItem:
        """Create a new review item and add to queue."""
        item = ReviewItem(
            tenant_id=self.tenant_id,
            candidate_id=candidate_id,
            dossier_id=dossier_id,
            title=title or f"Review: {candidate_id}",
            priority=priority,
            metadata=metadata or {},
        )
        # Set SLA targets based on priority
        item.sla_target = self._sla.get_target(priority).to_dict()
        item.sla_breached = False

        self._items[item.item_id] = item
        self._log(item, "ENQUEUED")
        return item

    def assign(self, item_id: str, reviewer_id: str) -> ReviewItem:
        """Assign a reviewer to an item."""
        item = self._get(item_id)
        self._validate_transition(item, ReviewState.ASSIGNED)

        # Verify reviewer exists and can take more work
        self._assigner.assign(item_id, reviewer_id, item.priority)

        item.assigned_reviewer = reviewer_id
        item.state = ReviewState.ASSIGNED
        item.state_changed_at = datetime.now(timezone.utc).isoformat()
        item.sla_target = self._sla.get_target(item.priority).to_dict()
        self._log(item, "ASSIGNED", detail={"reviewer": reviewer_id})
        return item

    def start_review(self, item_id: str) -> ReviewItem:
        """Mark item as actively being reviewed."""
        item = self._get(item_id)
        self._validate_transition(item, ReviewState.IN_REVIEW)
        item.state = ReviewState.IN_REVIEW
        item.state_changed_at = datetime.now(timezone.utc).isoformat()
        self._log(item, "IN_REVIEW")
        return item

    def request_input(self, item_id: str, reason: str = "") -> ReviewItem:
        """Pause review waiting for external input."""
        item = self._get(item_id)
        self._validate_transition(item, ReviewState.WAITING_FOR_INPUT)
        item.state = ReviewState.WAITING_FOR_INPUT
        item.state_changed_at = datetime.now(timezone.utc).isoformat()
        item.annotations.append({"type": "WAITING_FOR_INPUT", "reason": reason,
                                 "timestamp": datetime.now(timezone.utc).isoformat()})
        self._log(item, "WAITING_FOR_INPUT", detail={"reason": reason})
        return item

    def escalate(self, item_id: str, reason: str = "") -> ReviewItem:
        """Escalate an item to next level."""
        item = self._get(item_id)
        self._validate_transition(item, ReviewState.ESCALATED)

        next_level = self._escalation.escalate(
            item_id=item_id,
            current_level=item.escalation_level,
            priority=item.priority,
            age_hours=item.age_hours(),
        )

        item.state = ReviewState.ESCALATED
        item.escalation_level = next_level.value if isinstance(next_level, EscalationLevel) else item.escalation_level + 1
        item.state_changed_at = datetime.now(timezone.utc).isoformat()
        item.annotations.append({"type": "ESCALATED", "reason": reason, "level": item.escalation_level,
                                 "timestamp": datetime.now(timezone.utc).isoformat()})
        self._log(item, "ESCALATED", detail={"level": item.escalation_level, "reason": reason})
        return item

    def complete(self, item_id: str, verdict: str = "", notes: str = "") -> ReviewItem:
        """Mark review as complete with verdict."""
        item = self._get(item_id)
        self._validate_transition(item, ReviewState.COMPLETED)
        item.state = ReviewState.COMPLETED
        item.completed_at = datetime.now(timezone.utc).isoformat()
        item.state_changed_at = item.completed_at
        item.annotations.append({"type": "COMPLETED", "verdict": verdict, "notes": notes,
                                 "timestamp": item.completed_at})
        if item.assigned_reviewer:
            self._assigner.release(item.assigned_reviewer, item_id)
        self._log(item, "COMPLETED", detail={"verdict": verdict, "review_time_hours": round(item.age_hours(), 1)})
        return item

    def reject(self, item_id: str, reason: str = "") -> ReviewItem:
        """Reject a review item (invalid, duplicate, withdrawn)."""
        item = self._get(item_id)
        self._validate_transition(item, ReviewState.REJECTED)
        item.state = ReviewState.REJECTED
        item.completed_at = datetime.now(timezone.utc).isoformat()
        item.state_changed_at = item.completed_at
        item.annotations.append({"type": "REJECTED", "reason": reason,
                                 "timestamp": item.completed_at})
        if item.assigned_reviewer:
            self._assigner.release(item.assigned_reviewer, item_id)
        self._log(item, "REJECTED", detail={"reason": reason})
        return item

    # ── Queue Operations ────────────────────────────────────────

    def get_queue(self, state_filter: Optional[list[ReviewState]] = None) -> list[ReviewItem]:
        """Get all items, optionally filtered by state, sorted by priority + age."""
        items = list(self._items.values())
        if state_filter:
            items = [i for i in items if i.state in state_filter]
        # Sort: priority first, then age (oldest first)
        items.sort(key=lambda i: (i.priority.sort_order, -i.age_hours()))
        return items

    def get_active_queue(self) -> list[ReviewItem]:
        """Get items waiting for human attention."""
        active_states = {ReviewState.NEW, ReviewState.ASSIGNED, ReviewState.IN_REVIEW,
                         ReviewState.WAITING_FOR_INPUT, ReviewState.ESCALATED}
        return self.get_queue(state_filter=list(active_states))

    def get_item(self, item_id: str) -> Optional[ReviewItem]:
        """Get a single item by ID."""
        return self._items.get(item_id)

    def get_reviewer_queue(self, reviewer_id: str) -> list[ReviewItem]:
        """Get all items assigned to a specific reviewer."""
        return [i for i in self._items.values()
                if i.assigned_reviewer == reviewer_id and i.state != ReviewState.COMPLETED]

    def get_escalated_items(self) -> list[ReviewItem]:
        """Get all items in escalated state."""
        return [i for i in self._items.values() if i.state == ReviewState.ESCALATED]

    def check_sla(self) -> dict[str, Any]:
        """Check SLA status for all active items. Returns items in breach/warning."""
        warnings: list[str] = []
        breaches: list[str] = []
        ok: list[str] = []

        for item in self._items.values():
            if item.state in (ReviewState.COMPLETED, ReviewState.REJECTED):
                continue

            target = self._sla.get_target(item.priority)
            age = item.age_hours()

            if age >= target.completion_hours:
                breaches.append(item.item_id)
                item.sla_breached = True
            elif age >= target.completion_hours * 0.75:
                warnings.append(item.item_id)
            else:
                ok.append(item.item_id)

        return {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "tenant_id": self.tenant_id,
            "total_active": len(warnings) + len(breaches) + len(ok),
            "sla_ok": len(ok),
            "sla_warning": len(warnings),
            "sla_breached": len(breaches),
            "warning_ids": warnings,
            "breached_ids": breaches,
            "sla_compliance_pct": round(len(ok) / max(len(warnings) + len(breaches) + len(ok), 1) * 100, 1),
        }

    def get_analytics(self) -> dict[str, Any]:
        """Generate queue analytics dashboard."""
        all_items = list(self._items.values())
        active = [i for i in all_items if i.state not in (ReviewState.COMPLETED, ReviewState.REJECTED)]
        completed = [i for i in all_items if i.state == ReviewState.COMPLETED]

        by_state = {}
        for state in ReviewState:
            count = sum(1 for i in all_items if i.state == state)
            if count > 0:
                by_state[state.value] = count

        by_priority = {}
        for p in ReviewPriority:
            count = sum(1 for i in active if i.priority == p)
            if count > 0:
                by_priority[p.value] = count

        completion_times = [i.age_hours() for i in completed]
        avg_time = sum(completion_times) / len(completion_times) if completion_times else 0

        reviewer_workload = self._assigner.get_workload_summary()

        return {
            "tenant_id": self.tenant_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "queue_summary": {
                "total_items": len(all_items),
                "active": len(active),
                "completed": len(completed),
                "escalated": sum(1 for i in all_items if i.state == ReviewState.ESCALATED),
                "breached_sla": sum(1 for i in all_items if i.sla_breached),
            },
            "by_state": by_state,
            "by_priority": by_priority,
            "sla": self.check_sla(),
            "timing": {
                "avg_completion_hours": round(avg_time, 1),
                "fastest_completion_hours": round(min(completion_times) if completion_times else 0, 1),
                "slowest_completion_hours": round(max(completion_times) if completion_times else 0, 1),
            },
            "reviewers": reviewer_workload,
            "oldest_active_hours": round(max((i.age_hours() for i in active), default=0), 1),
        }

    def get_audit_log(self) -> list[dict[str, Any]]:
        """Return the full audit trail."""
        return self._audit_events

    # ── Internal ────────────────────────────────────────────────

    def _get(self, item_id: str) -> ReviewItem:
        item = self._items.get(item_id)
        if item is None:
            raise KeyError(f"Review item not found: {item_id}")
        if item.tenant_id != self.tenant_id:
            raise ValueError(f"Tenant isolation violation: item {item_id} belongs to {item.tenant_id}")
        return item

    def _validate_transition(self, item: ReviewItem, target: ReviewState):
        allowed = ALLOWED_TRANSITIONS.get(item.state, set())
        if target not in allowed:
            raise ValueError(
                f"Invalid state transition: {item.state.value} → {target.value}. "
                f"Allowed: {[s.value for s in allowed]}"
            )

    def _log(self, item: ReviewItem, action: str, detail: Optional[dict[str, Any]] = None):
        event = {
            "event_id": str(uuid.uuid4())[:8],
            "action": action,
            "item_id": item.item_id,
            "tenant_id": self.tenant_id,
            "from_state": item.state.value if action != "ENQUEUED" else None,
            "to_state": item.state.value if action != "ENQUEUED" else "NEW",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "detail": detail or {},
        }
        item.history.append(event)
        self._audit_events.append(event)
