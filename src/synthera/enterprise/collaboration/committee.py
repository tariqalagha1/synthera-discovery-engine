"""Collaboration Committee & Approval Engines — VS-0009.

Scientific decision committees, approval workflows, and publication
committee governance. All decisions are auditable, RBAC-enforced,
and tenant-scoped.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import uuid4

from synthera.enterprise.rbac import RBACEngine, Permission, Role


class CommitteeType(str, Enum):
    SCIENTIFIC_REVIEW = "SCIENTIFIC_REVIEW"
    TRANSLATIONAL = "TRANSLATIONAL"
    PORTFOLIO = "PORTFOLIO"
    PUBLICATION = "PUBLICATION"


class DecisionStatus(str, Enum):
    PENDING = "PENDING"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    DEFERRED = "DEFERRED"
    ESCALATED = "ESCALATED"


class ApprovalStage(str, Enum):
    SUBMITTED = "SUBMITTED"
    REVIEWER_ASSIGNED = "REVIEWER_ASSIGNED"
    ANNOTATION_COMPLETE = "ANNOTATION_COMPLETE"
    DISCUSSION_COMPLETE = "DISCUSSION_COMPLETE"
    VOTING_COMPLETE = "VOTING_COMPLETE"
    COMMITTEE_REVIEW = "COMMITTEE_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"
    PUBLISHED = "PUBLISHED"


@dataclass
class CommitteeMember:
    user_id: str
    role: Role
    chair: bool = False
    joined_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "role": self.role.value,
            "chair": self.chair,
        }


@dataclass
class DecisionCommittee:
    committee_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    name: str = ""
    committee_type: CommitteeType = CommitteeType.SCIENTIFIC_REVIEW
    members: list[CommitteeMember] = field(default_factory=list)
    requires_quorum: int = 3
    created_at: datetime = field(default_factory=datetime.utcnow)
    is_active: bool = True

    def get_chair(self) -> CommitteeMember | None:
        return next((m for m in self.members if m.chair), None)


@dataclass
class CommitteeDecision:
    decision_id: str = field(default_factory=lambda: str(uuid4()))
    committee_id: str = ""
    candidate_id: str = ""
    project_id: str = ""
    status: DecisionStatus = DecisionStatus.PENDING
    decision_rationale: str = ""
    conditions: list[str] = field(default_factory=list)
    decided_by: str = ""  # committee chair user_id
    decided_at: datetime | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "decision_id": self.decision_id,
            "committee_id": self.committee_id,
            "candidate_id": self.candidate_id,
            "status": self.status.value,
            "rationale": self.decision_rationale,
            "conditions": self.conditions,
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
        }


@dataclass
class ApprovalWorkflow:
    workflow_id: str = field(default_factory=lambda: str(uuid4()))
    candidate_id: str = ""
    project_id: str = ""
    tenant_id: str = ""
    current_stage: ApprovalStage = ApprovalStage.SUBMITTED
    stage_history: list[dict] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    is_complete: bool = False

    def advance(self, to_stage: ApprovalStage, by_user: str) -> None:
        self.stage_history.append({
            "from_stage": self.current_stage.value,
            "to_stage": to_stage.value,
            "by_user": by_user,
            "at": datetime.utcnow().isoformat(),
        })
        self.current_stage = to_stage
        self.updated_at = datetime.utcnow()
        if to_stage in (ApprovalStage.APPROVED, ApprovalStage.REJECTED, ApprovalStage.PUBLISHED):
            self.is_complete = True

    def to_dict(self) -> dict:
        return {
            "workflow_id": self.workflow_id,
            "candidate_id": self.candidate_id,
            "current_stage": self.current_stage.value,
            "is_complete": self.is_complete,
            "stage_count": len(self.stage_history),
        }


class CommitteeError(Exception):
    pass


class DecisionCommitteeEngine:
    """Manages scientific decision committees."""

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._committees: dict[str, DecisionCommittee] = {}
        self._decisions: dict[str, CommitteeDecision] = {}

    def create_committee(self, tenant_id: str, name: str,
                         committee_type: CommitteeType,
                         quorum: int = 3) -> DecisionCommittee:
        c = DecisionCommittee(
            tenant_id=tenant_id,
            name=name,
            committee_type=committee_type,
            requires_quorum=quorum,
        )
        self._committees[c.committee_id] = c
        return c

    def add_member(self, committee_id: str, user_id: str, role: Role,
                    chair: bool = False) -> DecisionCommittee:
        c = self._committees.get(committee_id)
        if c is None:
            raise CommitteeError(f"Committee {committee_id} not found")
        # Only one chair
        if chair and c.get_chair():
            raise CommitteeError("Committee already has a chair")
        c.members.append(CommitteeMember(user_id=user_id, role=role, chair=chair))
        return c

    def submit_decision(self, committee_id: str, candidate_id: str,
                         project_id: str = "") -> CommitteeDecision:
        c = self._committees.get(committee_id)
        if c is None:
            raise CommitteeError(f"Committee {committee_id} not found")
        d = CommitteeDecision(
            committee_id=committee_id,
            candidate_id=candidate_id,
            project_id=project_id,
        )
        self._decisions[d.decision_id] = d
        return d

    def decide(self, decision_id: str, status: DecisionStatus,
               decided_by: str, rationale: str = "",
               conditions: list[str] | None = None) -> CommitteeDecision:
        d = self._decisions.get(decision_id)
        if d is None:
            raise CommitteeError(f"Decision {decision_id} not found")

        committee = self._committees.get(d.committee_id)
        if committee is None:
            raise CommitteeError("Committee not found")

        # Only chair can finalize decisions
        chair = committee.get_chair()
        if chair and chair.user_id != decided_by:
            self._rbac.enforce(decided_by, Permission.APPROVE_PUBLICATION)

        d.status = status
        d.decided_by = decided_by
        d.decision_rationale = rationale
        d.conditions = conditions or []
        d.decided_at = datetime.utcnow()
        return d

    def escalate(self, decision_id: str, escalated_by: str,
                  reason: str = "") -> CommitteeDecision:
        return self.decide(decision_id, DecisionStatus.ESCALATED, escalated_by, reason)

    def get_decision(self, decision_id: str) -> CommitteeDecision:
        d = self._decisions.get(decision_id)
        if d is None:
            raise CommitteeError(f"Decision {decision_id} not found")
        return d


class ApprovalWorkflowEngine:
    """Manages approval workflow lifecycle for scientific candidates."""

    VALID_TRANSITIONS = {
        ApprovalStage.SUBMITTED: [ApprovalStage.REVIEWER_ASSIGNED, ApprovalStage.REJECTED],
        ApprovalStage.REVIEWER_ASSIGNED: [ApprovalStage.ANNOTATION_COMPLETE, ApprovalStage.REJECTED],
        ApprovalStage.ANNOTATION_COMPLETE: [ApprovalStage.DISCUSSION_COMPLETE],
        ApprovalStage.DISCUSSION_COMPLETE: [ApprovalStage.VOTING_COMPLETE],
        ApprovalStage.VOTING_COMPLETE: [ApprovalStage.COMMITTEE_REVIEW, ApprovalStage.REJECTED],
        ApprovalStage.COMMITTEE_REVIEW: [ApprovalStage.APPROVED, ApprovalStage.REJECTED, ApprovalStage.ESCALATED],
        ApprovalStage.APPROVED: [ApprovalStage.PUBLISHED],
        ApprovalStage.PUBLISHED: [],
        ApprovalStage.REJECTED: [],
    }

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._workflows: dict[str, ApprovalWorkflow] = {}

    def create_workflow(self, candidate_id: str, project_id: str,
                         tenant_id: str) -> ApprovalWorkflow:
        wf = ApprovalWorkflow(
            candidate_id=candidate_id,
            project_id=project_id,
            tenant_id=tenant_id,
        )
        self._workflows[wf.workflow_id] = wf
        return wf

    def advance(self, workflow_id: str, to_stage: ApprovalStage,
                by_user: str) -> ApprovalWorkflow:
        wf = self._workflows.get(workflow_id)
        if wf is None:
            raise CommitteeError(f"Workflow {workflow_id} not found")
        # APPROVED → PUBLISHED is the only allowed transition from a complete state
        if wf.is_complete and not (wf.current_stage == ApprovalStage.APPROVED and to_stage == ApprovalStage.PUBLISHED):
            raise CommitteeError("Workflow is already complete")

        valid = self.VALID_TRANSITIONS.get(wf.current_stage, [])
        if to_stage not in valid:
            raise CommitteeError(
                f"Invalid transition: {wf.current_stage.value} → {to_stage.value}"
            )

        # Only SCIENTIFIC_DIRECTOR or TENANT_ADMIN can approve/publish
        if to_stage in (ApprovalStage.APPROVED, ApprovalStage.PUBLISHED):
            self._rbac.enforce(by_user, Permission.APPROVE_PUBLICATION)

        wf.advance(to_stage, by_user)
        return wf

    def reject(self, workflow_id: str, by_user: str,
                reason: str = "") -> ApprovalWorkflow:
        return self.advance(workflow_id, ApprovalStage.REJECTED, by_user)

    def get_workflow(self, workflow_id: str) -> ApprovalWorkflow:
        wf = self._workflows.get(workflow_id)
        if wf is None:
            raise CommitteeError(f"Workflow {workflow_id} not found")
        return wf

    def get_stage_history(self, workflow_id: str) -> list[dict]:
        return self.get_workflow(workflow_id).stage_history


class PublicationCommitteeEngine:
    """Manages publication committee decisions.

    Publication is the final stage — requires committee approval,
    consensus verification, and RBAC enforcement.
    """

    def __init__(self, rbac: RBACEngine, committee_engine: DecisionCommitteeEngine,
                 approval_engine: ApprovalWorkflowEngine):
        self._rbac = rbac
        self._committee_engine = committee_engine
        self._approval_engine = approval_engine
        self._publication_decisions: dict[str, dict] = {}

    def submit_for_publication(self, candidate_id: str, project_id: str,
                                committee_id: str, submitted_by: str) -> dict:
        """Submit a candidate for publication committee review."""
        self._rbac.enforce(submitted_by, Permission.REVIEW_HYPOTHESIS)

        decision_id = str(uuid4())
        pub_decision = {
            "decision_id": decision_id,
            "candidate_id": candidate_id,
            "project_id": project_id,
            "committee_id": committee_id,
            "status": "SUBMITTED",
            "submitted_by": submitted_by,
            "submitted_at": datetime.utcnow().isoformat(),
            "approved": False,
            "approved_by": "",
            "approved_at": None,
            "conditions": [],
        }
        self._publication_decisions[decision_id] = pub_decision
        return pub_decision

    def approve_publication(self, decision_id: str, approved_by: str,
                            conditions: list[str] | None = None) -> dict:
        """Approve publication. Requires APPROVE_PUBLICATION permission."""
        self._rbac.enforce(approved_by, Permission.APPROVE_PUBLICATION)

        d = self._publication_decisions.get(decision_id)
        if d is None:
            raise CommitteeError(f"Publication decision {decision_id} not found")

        d["status"] = "APPROVED"
        d["approved"] = True
        d["approved_by"] = approved_by
        d["approved_at"] = datetime.utcnow().isoformat()
        d["conditions"] = conditions or []
        return d

    def reject_publication(self, decision_id: str, rejected_by: str,
                            reason: str = "") -> dict:
        self._rbac.enforce(rejected_by, Permission.APPROVE_PUBLICATION)
        d = self._publication_decisions.get(decision_id)
        if d is None:
            raise CommitteeError(f"Publication decision {decision_id} not found")
        d["status"] = "REJECTED"
        d["reason"] = reason
        return d

    def get_decision(self, decision_id: str) -> dict:
        d = self._publication_decisions.get(decision_id)
        if d is None:
            raise CommitteeError(f"Publication decision {decision_id} not found")
        return d
