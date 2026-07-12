"""
reviewer_assignment_engine.py — Fair assignment of review items to reviewers
with workload balancing, availability tracking, and reviewer registry.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class Reviewer:
    reviewer_id: str
    name: str = ""
    role: str = "reviewer"
    max_concurrent: int = 5
    active_items: set[str] = field(default_factory=set)
    completed_items: int = 0
    is_available: bool = True

    @property
    def current_load(self) -> int:
        return len(self.active_items)

    @property
    def load_pct(self) -> float:
        return self.current_load / max(self.max_concurrent, 1)

    def to_dict(self) -> dict[str, Any]:
        return {
            "reviewer_id": self.reviewer_id,
            "name": self.name,
            "role": self.role,
            "current_load": self.current_load,
            "max_concurrent": self.max_concurrent,
            "load_pct": round(self.load_pct, 2),
            "completed_items": self.completed_items,
            "is_available": self.is_available,
        }


class ReviewerAssignmentEngine:
    """
    Assigns review items to reviewers with workload-aware balancing.

    Assignment strategy:
    1. Filter available reviewers
    2. Sort by current load (ascending)
    3. Assign to least-loaded reviewer
    4. If all at max, queue remains unassigned
    """

    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        self._reviewers: dict[str, Reviewer] = {}

    def register_reviewer(
        self,
        reviewer_id: str,
        name: str = "",
        role: str = "reviewer",
        max_concurrent: int = 5,
    ) -> Reviewer:
        """Register a reviewer in the pool."""
        if reviewer_id in self._reviewers:
            return self._reviewers[reviewer_id]

        reviewer = Reviewer(
            reviewer_id=reviewer_id,
            name=name or reviewer_id,
            role=role,
            max_concurrent=max_concurrent,
        )
        self._reviewers[reviewer_id] = reviewer
        return reviewer

    def assign(self, item_id: str, reviewer_id: str, priority: Any) -> Reviewer:
        """Assign an item to a specific reviewer."""
        reviewer = self._reviewers.get(reviewer_id)
        if reviewer is None:
            raise ValueError(f"Reviewer not registered: {reviewer_id}")
        if not reviewer.is_available:
            raise ValueError(f"Reviewer not available: {reviewer_id}")
        if reviewer.current_load >= reviewer.max_concurrent:
            raise ValueError(
                f"Reviewer at max capacity ({reviewer.current_load}/{reviewer.max_concurrent}): {reviewer_id}"
            )

        reviewer.active_items.add(item_id)
        return reviewer

    def auto_assign(self, item_id: str, priority: Any) -> Optional[str]:
        """
        Auto-assign to the least-loaded available reviewer.

        Returns reviewer_id if assigned, None if no reviewer available.
        """
        available = [
            r for r in self._reviewers.values()
            if r.is_available and r.current_load < r.max_concurrent
        ]
        if not available:
            return None

        # Sort by load (ascending), then completed (descending — reward completers)
        available.sort(key=lambda r: (r.current_load, -r.completed_items))
        reviewer = available[0]
        reviewer.active_items.add(item_id)
        return reviewer.reviewer_id

    def release(self, reviewer_id: str, item_id: str) -> Optional[Reviewer]:
        """Release an item from a reviewer (called on complete/reject)."""
        reviewer = self._reviewers.get(reviewer_id)
        if reviewer:
            reviewer.active_items.discard(item_id)
            reviewer.completed_items += 1
        return reviewer

    def get_reviewer(self, reviewer_id: str) -> Optional[Reviewer]:
        return self._reviewers.get(reviewer_id)

    def get_all_reviewers(self) -> list[Reviewer]:
        return list(self._reviewers.values())

    def get_available_count(self) -> int:
        return sum(
            1 for r in self._reviewers.values()
            if r.is_available and r.current_load < r.max_concurrent
        )

    def get_workload_summary(self) -> dict[str, Any]:
        """Get workload distribution across all reviewers."""
        reviewers_data = [r.to_dict() for r in self._reviewers.values()]
        loads = [r.current_load for r in self._reviewers.values()]
        total_capacity = sum(r.max_concurrent for r in self._reviewers.values())
        total_load = sum(loads)

        return {
            "total_reviewers": len(self._reviewers),
            "available_reviewers": self.get_available_count(),
            "total_active_items": total_load,
            "total_capacity": total_capacity,
            "capacity_utilization_pct": round(total_load / max(total_capacity, 1) * 100, 1),
            "avg_load_per_reviewer": round(total_load / max(len(self._reviewers), 1), 1),
            "reviewers": reviewers_data,
        }

    def set_availability(self, reviewer_id: str, available: bool):
        """Set reviewer availability status."""
        reviewer = self._reviewers.get(reviewer_id)
        if reviewer:
            reviewer.is_available = available

    def remove_reviewer(self, reviewer_id: str):
        """Remove a reviewer from the pool. Items stay assigned."""
        if reviewer_id in self._reviewers:
            del self._reviewers[reviewer_id]
