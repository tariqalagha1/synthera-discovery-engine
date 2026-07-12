"""Shared types for the review queue package — avoids circular imports."""
from __future__ import annotations
from enum import Enum


class ReviewState(str, Enum):
    NEW = "NEW"
    ASSIGNED = "ASSIGNED"
    IN_REVIEW = "IN_REVIEW"
    WAITING_FOR_INPUT = "WAITING_FOR_INPUT"
    ESCALATED = "ESCALATED"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"


class ReviewPriority(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    NORMAL = "NORMAL"
    LOW = "LOW"

    @property
    def sort_order(self) -> int:
        return {ReviewPriority.CRITICAL: 0, ReviewPriority.HIGH: 1,
                ReviewPriority.NORMAL: 2, ReviewPriority.LOW: 3}[self]


ALLOWED_TRANSITIONS: dict[ReviewState, set[ReviewState]] = {
    ReviewState.NEW: {ReviewState.ASSIGNED, ReviewState.REJECTED},
    ReviewState.ASSIGNED: {ReviewState.IN_REVIEW, ReviewState.REJECTED},
    ReviewState.IN_REVIEW: {ReviewState.WAITING_FOR_INPUT, ReviewState.COMPLETED, ReviewState.ESCALATED},
    ReviewState.WAITING_FOR_INPUT: {ReviewState.IN_REVIEW, ReviewState.ESCALATED},
    ReviewState.ESCALATED: {ReviewState.IN_REVIEW, ReviewState.COMPLETED, ReviewState.REJECTED},
    ReviewState.COMPLETED: set(),
    ReviewState.REJECTED: set(),
}
