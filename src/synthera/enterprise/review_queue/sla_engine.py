"""
sla_engine.py — SLA timer engine for scientific review items.

Defines SLA tiers, computes deadlines, tracks compliance,
and generates targets per priority level.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Any

from .types import ReviewPriority


@dataclass
class SLATarget:
    priority: ReviewPriority
    response_hours: float
    completion_hours: float
    warning_threshold_pct: float = 0.75

    def to_dict(self) -> dict[str, Any]:
        return {
            "priority": self.priority.value,
            "response_hours": self.response_hours,
            "completion_hours": self.completion_hours,
            "warning_at_hours": round(self.completion_hours * self.warning_threshold_pct, 1),
            "warning_threshold_pct": self.warning_threshold_pct,
        }


class SLAEngine:
    """
    SLA timer engine for review items.

    SLA targets by priority:

    CRITICAL: 24h response, 72h completion
    HIGH:     48h response, 120h (5d) completion
    NORMAL:   72h response, 168h (7d) completion
    LOW:      120h response, 336h (14d) completion

    Warning fires at 75% of completion target.
    Breach fires at 100%.
    """

    SLA_TABLE: dict[ReviewPriority, tuple[float, float]] = {
        ReviewPriority.CRITICAL: (24, 72),
        ReviewPriority.HIGH: (48, 120),
        ReviewPriority.NORMAL: (72, 168),
        ReviewPriority.LOW: (120, 336),
    }

    def get_target(self, priority: ReviewPriority) -> SLATarget:
        """Get SLA target for a priority level."""
        response, completion = self.SLA_TABLE.get(
            priority, self.SLA_TABLE[ReviewPriority.NORMAL]
        )
        return SLATarget(
            priority=priority,
            response_hours=response,
            completion_hours=completion,
        )

    def compute_deadline(
        self, priority: ReviewPriority, created_at: str
    ) -> dict[str, Any]:
        """Compute response and completion deadlines from creation time."""
        target = self.get_target(priority)

        try:
            created = datetime.fromisoformat(created_at)
        except (ValueError, TypeError):
            created = datetime.now(timezone.utc)

        response_deadline = created + timedelta(hours=target.response_hours)
        completion_deadline = created + timedelta(hours=target.completion_hours)
        warning_deadline = created + timedelta(hours=target.completion_hours * target.warning_threshold_pct)

        now = datetime.now(timezone.utc)

        return {
            "priority": priority.value,
            "created_at": created.isoformat(),
            "current_time": now.isoformat(),
            "response_deadline": response_deadline.isoformat(),
            "warning_deadline": warning_deadline.isoformat(),
            "completion_deadline": completion_deadline.isoformat(),
            "response_hours_remaining": max(0, (response_deadline - now).total_seconds() / 3600),
            "completion_hours_remaining": max(0, (completion_deadline - now).total_seconds() / 3600),
            "response_overdue": now > response_deadline,
            "warning_triggered": now > warning_deadline,
            "completion_overdue": now > completion_deadline,
        }

    def get_status(
        self, priority: ReviewPriority, age_hours: float
    ) -> dict[str, Any]:
        """Get SLA status for an item given its age in hours."""
        target = self.get_target(priority)
        warning_hours = target.completion_hours * target.warning_threshold_pct

        if age_hours >= target.completion_hours:
            status = "BREACHED"
        elif age_hours >= warning_hours:
            status = "WARNING"
        else:
            status = "OK"

        return {
            "status": status,
            "age_hours": round(age_hours, 1),
            "completion_target_hours": target.completion_hours,
            "warning_at_hours": round(warning_hours, 1),
            "hours_until_warning": round(max(0, warning_hours - age_hours), 1),
            "hours_until_breach": round(max(0, target.completion_hours - age_hours), 1),
            "compliance_pct": round(
                min(100, age_hours / target.completion_hours * 100), 1
            ),
        }

    def get_all_targets(self) -> list[dict[str, Any]]:
        """Get SLA targets for all priority levels."""
        return [self.get_target(p).to_dict() for p in ReviewPriority]
