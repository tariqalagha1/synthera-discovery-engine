"""
reminder_service.py — Automated reminder scheduling for review items.

Sends reminders based on priority-determined frequencies.
Tracks reminder count per item and per reviewer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .types import ReviewPriority


# Reminder intervals in hours per priority level
REMINDER_INTERVALS: dict[ReviewPriority, float] = {
    ReviewPriority.CRITICAL: 8,    # Every 8 hours
    ReviewPriority.HIGH: 24,       # Every 24 hours
    ReviewPriority.NORMAL: 48,     # Every 48 hours
    ReviewPriority.LOW: 72,        # Every 72 hours
}

# Maximum reminders before escalation is forced
MAX_REMINDERS_BEFORE_ESCALATE: dict[ReviewPriority, int] = {
    ReviewPriority.CRITICAL: 3,
    ReviewPriority.HIGH: 4,
    ReviewPriority.NORMAL: 5,
    ReviewPriority.LOW: 6,
}


@dataclass
class Reminder:
    reminder_id: str
    item_id: str
    reviewer_id: str = ""
    priority: ReviewPriority = ReviewPriority.NORMAL
    message: str = ""
    sent_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    acknowledged: bool = False


class ReminderService:
    """
    Manages automated review reminders.

    Reminder rules:
    - CRITICAL items: reminder every 8 hours, max 3 before forced escalation
    - HIGH items: reminder every 24 hours, max 4
    - NORMAL items: reminder every 48 hours, max 5
    - LOW items: reminder every 72 hours, max 6
    """

    def __init__(self):
        self._reminders: dict[str, list[Reminder]] = {}
        self._reminder_id_counter = 0

    def should_remind(
        self,
        item_id: str,
        priority: ReviewPriority,
        age_hours: float,
    ) -> tuple[bool, str]:
        """
        Determine if a reminder should be sent.

        Returns (should_remind, message_or_reason).
        """
        interval = REMINDER_INTERVALS.get(priority, 48)
        max_reminders = MAX_REMINDERS_BEFORE_ESCALATE.get(priority, 5)

        item_reminders = self._reminders.get(item_id, [])
        count = len(item_reminders)

        # Check if we've hit the max
        if count >= max_reminders:
            return False, f"Max reminders ({max_reminders}) reached for {priority.value}"

        # First reminder: send immediately if past interval
        if count == 0 and age_hours >= interval:
            return True, self._message(priority, age_hours, 1)

        # Subsequent reminders: check interval since last reminder
        if count > 0 and item_reminders:
            last_sent = datetime.fromisoformat(item_reminders[-1].sent_at)
            hours_since_last = (datetime.now(timezone.utc) - last_sent).total_seconds() / 3600
            if hours_since_last >= interval:
                return True, self._message(priority, age_hours, count + 1)

        # Not yet time
        hours_until_next = interval - (age_hours % interval) if age_hours > 0 else interval
        return False, f"Next reminder in ~{hours_until_next:.0f}h"

    def send_reminder(
        self,
        item_id: str,
        reviewer_id: str,
        priority: ReviewPriority,
        age_hours: float,
        force: bool = False,
    ) -> Reminder:
        """Send a reminder (creates and stores the reminder record)."""
        if not force:
            should_send, message = self.should_remind(item_id, priority, age_hours)
            if not should_send:
                raise ValueError(message)
        else:
            message = self._message(priority, age_hours, self.get_reminder_count(item_id) + 1)

        self._reminder_id_counter += 1
        reminder = Reminder(
            reminder_id=f"R-{self._reminder_id_counter:05d}",
            item_id=item_id,
            reviewer_id=reviewer_id,
            priority=priority,
            message=message,
        )

        if item_id not in self._reminders:
            self._reminders[item_id] = []
        self._reminders[item_id].append(reminder)

        return reminder

    def get_reminders_for_item(self, item_id: str) -> list[dict[str, Any]]:
        """Get all reminders for a specific item."""
        return [
            {
                "reminder_id": r.reminder_id,
                "item_id": r.item_id,
                "reviewer_id": r.reviewer_id,
                "priority": r.priority.value,
                "message": r.message,
                "sent_at": r.sent_at,
                "acknowledged": r.acknowledged,
            }
            for r in self._reminders.get(item_id, [])
        ]

    def get_reminder_count(self, item_id: str) -> int:
        return len(self._reminders.get(item_id, []))

    def acknowledge(self, reminder_id: str):
        """Acknowledge a reminder."""
        for reminders in self._reminders.values():
            for r in reminders:
                if r.reminder_id == reminder_id:
                    r.acknowledged = True
                    return

    def get_summary(self) -> dict[str, Any]:
        """Get reminder analytics."""
        total = sum(len(v) for v in self._reminders.values())
        unacknowledged = sum(
            sum(1 for r in v if not r.acknowledged)
            for v in self._reminders.values()
        )
        return {
            "total_reminders_sent": total,
            "unacknowledged": unacknowledged,
            "items_with_reminders": len(self._reminders),
            "acknowledgment_rate": round(
                (total - unacknowledged) / max(total, 1) * 100, 1
            ) if total > 0 else 0,
        }

    def _message(self, priority: ReviewPriority, age_hours: float, reminder_num: int) -> str:
        interval = REMINDER_INTERVALS.get(priority, 48)
        return (
            f"[Reminder #{reminder_num}] {priority.value} priority review pending. "
            f"Age: {age_hours:.1f}h. Interval: {interval}h. "
            f"{'⚠️ SLA WARNING' if age_hours >= interval * 2 else 'Please review at your earliest convenience.'}"
        )
