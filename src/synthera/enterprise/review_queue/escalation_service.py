"""
escalation_service.py — Automatic escalation of overdue review items.

Escalation path: Reviewer → Review Lead → Scientific Director → Tenant Admin
Each level has a specific escalation trigger and notification target.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import IntEnum
from typing import Any, Optional


class EscalationLevel(IntEnum):
    NONE = 0
    REVIEW_LEAD = 1
    SCIENTIFIC_DIRECTOR = 2
    TENANT_ADMIN = 3
    MAX = 3

    @property
    def label(self) -> str:
        return {
            EscalationLevel.NONE: "No Escalation",
            EscalationLevel.REVIEW_LEAD: "Review Lead",
            EscalationLevel.SCIENTIFIC_DIRECTOR: "Scientific Director",
            EscalationLevel.TENANT_ADMIN: "Tenant Admin",
        }[self]

    @property
    def next(self) -> EscalationLevel:
        if self.value >= EscalationLevel.MAX:
            return EscalationLevel.MAX
        return EscalationLevel(self.value + 1)


@dataclass
class EscalationEvent:
    item_id: str
    from_level: int
    to_level: int
    reason: str
    timestamp: str = ""
    acknowledged: bool = False

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "from_level": self.from_level,
            "to_level": self.to_level,
            "reason": self.reason,
            "timestamp": self.timestamp,
            "acknowledged": self.acknowledged,
        }


class EscalationService:
    """
    Automatically escalates overdue review items.

    Escalation path:
    Level 0: Reviewer (no escalation — item is assigned)
    Level 1: Review Lead — triggered when SLA warning fires (75% of completion)
    Level 2: Scientific Director — triggered when SLA breaches (100%)
    Level 3: Tenant Admin — triggered when escalated item still unresolved after 48h
    """

    # Additional delay after SLA breach before escalating to next level
    LEVEL_DELAYS: dict[int, float] = {
        1: 0,    # Immediate on SLA warning
        2: 0,    # Immediate on SLA breach
        3: 48,   # 48 hours after breach at level 2
    }

    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        self._events: list[EscalationEvent] = []

    def escalate(
        self,
        item_id: str,
        current_level: int,
        priority: Any,
        age_hours: float,
    ) -> EscalationLevel:
        """
        Determine next escalation level based on current state.

        Returns the EscalationLevel the item should move to.
        """
        current = EscalationLevel(current_level) if current_level < EscalationLevel.MAX else EscalationLevel.MAX
        next_level = current.next

        if current == EscalationLevel.MAX:
            return EscalationLevel.MAX

        reason = self._reason(current, next_level, priority, age_hours)

        event = EscalationEvent(
            item_id=item_id,
            from_level=current.value,
            to_level=next_level.value,
            reason=reason,
        )
        self._events.append(event)

        return next_level

    def should_escalate(
        self,
        current_level: int,
        sla_status: str,
        escalated_age_hours: float = 0,
    ) -> tuple[bool, str]:
        """
        Determine if an item should be escalated.

        Returns (should_escalate, reason).
        """
        if sla_status == "BREACHED" and current_level < EscalationLevel.SCIENTIFIC_DIRECTOR:
            return True, "SLA breached — auto-escalating to Scientific Director"
        if sla_status == "WARNING" and current_level == EscalationLevel.NONE:
            return True, "SLA warning triggered — auto-escalating to Review Lead"
        if (current_level >= EscalationLevel.SCIENTIFIC_DIRECTOR
                and escalated_age_hours >= 48
                and current_level < EscalationLevel.TENANT_ADMIN):
            return True, "Escalated item unresolved for 48h — escalating to Tenant Admin"

        return False, ""

    def get_escalation_history(self, item_id: str) -> list[dict[str, Any]]:
        """Get escalation history for a specific item."""
        return [e.to_dict() for e in self._events if e.item_id == item_id]

    def get_all_events(self) -> list[dict[str, Any]]:
        return [e.to_dict() for e in self._events]

    def acknowledge(self, item_id: str):
        """Acknowledge the most recent escalation for an item."""
        for event in reversed(self._events):
            if event.item_id == item_id and not event.acknowledged:
                event.acknowledged = True
                break

    def _reason(
        self,
        current: EscalationLevel,
        next_level: EscalationLevel,
        priority: Any,
        age_hours: float,
    ) -> str:
        priority_str = getattr(priority, "value", str(priority))
        return (
            f"Escalating from {current.label} to {next_level.label}. "
            f"Priority: {priority_str}. Age: {age_hours:.1f}h."
        )
