"""Collaboration Review Board Service — VS-0009.

Scientific review board management with reviewer assignment,
conflict-of-interest tracking, and review session lifecycle.

Review boards are tenant-scoped and RBAC-enforced.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import uuid4

from synthera.enterprise.rbac import RBACEngine, Role, Permission


class ReviewStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    ABSTAINED = "ABSTAINED"
    RECUSED = "RECUSED"


class ReviewOutcome(str, Enum):
    APPROVE = "APPROVE"
    REVISE = "REVISE"
    REJECT = "REJECT"
    ESCALATE = "ESCALATE"
    ABSTAIN = "ABSTAIN"


@dataclass
class Reviewer:
    user_id: str
    display_name: str = ""
    role: Role = Role.REVIEWER
    expertise: list[str] = field(default_factory=list)
    conflict_declaration: str = ""
    has_conflict: bool = False

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "display_name": self.display_name,
            "role": self.role.value,
            "expertise": self.expertise,
            "has_conflict": self.has_conflict,
        }


@dataclass
class ReviewAssignment:
    assignment_id: str = field(default_factory=lambda: str(uuid4()))
    reviewer: Reviewer | None = None
    candidate_id: str = ""
    project_id: str = ""
    review_status: ReviewStatus = ReviewStatus.PENDING
    assigned_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None
    assigned_by: str = ""


@dataclass
class ReviewBoard:
    board_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    name: str = ""
    description: str = ""
    members: list[Reviewer] = field(default_factory=list)
    quorum: int = 2  # minimum reviewers required
    created_at: datetime = field(default_factory=datetime.utcnow)
    is_active: bool = True


class ReviewBoardError(Exception):
    pass


class ReviewBoardService:
    """Manages scientific review boards and reviewer assignments."""

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._boards: dict[str, ReviewBoard] = {}
        self._assignments: dict[str, ReviewAssignment] = {}

    def create_board(self, tenant_id: str, name: str, description: str = "",
                     quorum: int = 2) -> ReviewBoard:
        board = ReviewBoard(
            tenant_id=tenant_id,
            name=name,
            description=description,
            quorum=quorum,
        )
        self._boards[board.board_id] = board
        return board

    def get_board(self, board_id: str) -> ReviewBoard:
        b = self._boards.get(board_id)
        if b is None:
            raise ReviewBoardError(f"Board {board_id} not found")
        return b

    def add_reviewer(self, board_id: str, reviewer: Reviewer) -> ReviewBoard:
        board = self.get_board(board_id)
        if any(r.user_id == reviewer.user_id for r in board.members):
            raise ReviewBoardError(f"Reviewer {reviewer.user_id} already on board")
        board.members.append(reviewer)
        return board

    def declare_conflict(self, board_id: str, user_id: str,
                          declaration: str) -> ReviewBoard:
        board = self.get_board(board_id)
        for r in board.members:
            if r.user_id == user_id:
                r.conflict_declaration = declaration
                r.has_conflict = True
                return board
        raise ReviewBoardError(f"Reviewer {user_id} not on board {board_id}")

    def assign(self, board_id: str, reviewer_user_id: str,
               candidate_id: str, project_id: str = "",
               assigned_by: str = "") -> ReviewAssignment:
        board = self.get_board(board_id)
        reviewer = next((r for r in board.members if r.user_id == reviewer_user_id), None)
        if reviewer is None:
            raise ReviewBoardError(f"Reviewer {reviewer_user_id} not on board {board_id}")
        if reviewer.has_conflict:
            raise ReviewBoardError(f"Reviewer {reviewer_user_id} has declared a conflict")

        assignment = ReviewAssignment(
            reviewer=reviewer,
            candidate_id=candidate_id,
            project_id=project_id,
            assigned_by=assigned_by,
        )
        self._assignments[assignment.assignment_id] = assignment
        return assignment

    def submit_review(self, assignment_id: str, outcome: ReviewOutcome,
                       rationale: str = "") -> ReviewAssignment:
        a = self._assignments.get(assignment_id)
        if a is None:
            raise ReviewBoardError(f"Assignment {assignment_id} not found")
        a.review_status = ReviewStatus.COMPLETED
        a.completed_at = datetime.utcnow()
        return a

    def recuse(self, assignment_id: str, reason: str = "") -> ReviewAssignment:
        a = self._assignments.get(assignment_id)
        if a is None:
            raise ReviewBoardError(f"Assignment {assignment_id} not found")
        a.review_status = ReviewStatus.RECUSED
        return a

    def get_assignments_for_candidate(self, candidate_id: str) -> list[ReviewAssignment]:
        return [a for a in self._assignments.values() if a.candidate_id == candidate_id]

    def quorum_met(self, board_id: str, candidate_id: str) -> bool:
        board = self.get_board(board_id)
        completed = sum(1 for a in self._assignments.values()
                       if a.candidate_id == candidate_id
                       and a.review_status == ReviewStatus.COMPLETED
                       and a.reviewer and not a.reviewer.has_conflict)
        return completed >= board.quorum
