"""Access Governance — access reviews, certification, audit reports.

Provides: periodic access reviews, overprivileged user detection,
access certification reports, and segregation-of-duty analysis.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta
from typing import Any

from synthera.enterprise.rbac import RBACEngine, Role, Permission, ROLE_PERMISSIONS

from .identity_types import (
    AccessReview, AccessReviewStatus, CertificationReport,
)
from .role_mapper import RoleMapper


class AccessGovernance:
    """Enterprise access governance — reviews, certification, compliance.

    Supports: periodic access reviews, segregation of duty checks,
    overprivileged user detection, and certification reporting.
    """

    # Roles that should not coexist (segregation of duty)
    SOD_CONFLICTS: list[tuple[Role, Role]] = [
        (Role.TENANT_ADMIN, Role.AUDITOR),       # Admin shouldn't audit themselves
        (Role.SCIENTIST, Role.REVIEWER),          # Scientist shouldn't review own work
        (Role.BILLING_ADMIN, Role.TENANT_ADMIN),  # Billing should be separate
    ]

    # Roles requiring periodic certification
    ELEVATED_ROLES: set[Role] = {
        Role.TENANT_ADMIN,
        Role.SCIENTIFIC_DIRECTOR,
        Role.BILLING_ADMIN,
    }

    CERTIFICATION_PERIOD_DAYS: int = 90

    def __init__(self, rbac: RBACEngine):
        self._rbac = rbac
        self._reviews: list[AccessReview] = []

    # ── Access Reviews ──

    def review_user_access(self, tenant_id: str, user_id: str,
                           reviewer: str) -> AccessReview:
        """Perform an access review for a specific user."""
        user = self._rbac._users.get(user_id)
        if user is None:
            raise KeyError(f"User {user_id} not found")

        review = AccessReview(
            tenant_id=tenant_id,
            target_user_id=user_id,
            target_email=user.email,
            reviewer=reviewer,
            roles_reviewed=[r.value for r in user.roles],
            status=AccessReviewStatus.IN_PROGRESS,
        )

        # Check for overprivileged access
        if Role.TENANT_ADMIN in user.roles and not user.is_active:
            review.findings.append("Inactive user holds TENANT_ADMIN role")
            review.recommendations.append("Deactivate or revoke TENANT_ADMIN role")

        # Check SOD conflicts
        conflicts = self._detect_sod_conflicts(user)
        for conflict in conflicts:
            review.findings.append(
                f"Segregation of duty conflict: {conflict[0]} + {conflict[1]}"
            )
            review.recommendations.append(
                f"Remove one of the conflicting roles: {conflict[0]} or {conflict[1]}"
            )

        # Check elevated role certification
        for role in user.roles:
            if role in self.ELEVATED_ROLES:
                review.findings.append(f"Elevated role {role.value} requires periodic certification")
                review.recommendations.append(f"Certify {role.value} role assignment")

        # Determine status
        if review.findings:
            review.status = AccessReviewStatus.FLAGGED
        else:
            review.status = AccessReviewStatus.APPROVED

        review.expires_at = (
            datetime.now(timezone.utc) + timedelta(days=self.CERTIFICATION_PERIOD_DAYS)
        ).isoformat()

        self._reviews.append(review)
        return review

    def review_all_tenant_users(self, tenant_id: str,
                                 reviewer: str) -> list[AccessReview]:
        """Review all users in a tenant."""
        users = self._rbac.get_users_for_tenant(tenant_id)
        return [self.review_user_access(tenant_id, u.user_id, reviewer) for u in users]

    def approve_review(self, review_id: str, reviewer: str) -> dict[str, Any]:
        """Approve an access review."""
        for r in self._reviews:
            if r.review_id == review_id:
                r.status = AccessReviewStatus.APPROVED
                return r.to_dict()
        return {"error": f"Review {review_id} not found"}

    def revoke_access_from_review(self, review_id: str) -> dict[str, Any]:
        """Revoke access based on review findings."""
        for r in self._reviews:
            if r.review_id == review_id:
                user = self._rbac._users.get(r.target_user_id)
                if user:
                    user.is_active = False
                    user.roles = []
                r.status = AccessReviewStatus.REVOKED
                return {
                    "review_id": review_id,
                    "user_id": r.target_user_id,
                    "status": "REVOKED",
                    "user_deactivated": True,
                    "roles_cleared": True,
                }
        return {"error": f"Review {review_id} not found"}

    # ── Certification ──

    def generate_certification_report(self, tenant_id: str) -> CertificationReport:
        """Generate an access certification report for a tenant."""
        users = self._rbac.get_users_for_tenant(tenant_id)

        elevated = sum(
            1 for u in users
            if any(r in self.ELEVATED_ROLES for r in u.roles)
        )

        pending = sum(
            1 for r in self._reviews
            if r.tenant_id == tenant_id and r.status in (
                AccessReviewStatus.PENDING, AccessReviewStatus.FLAGGED,
            )
        )

        violations = sum(
            1 for u in users
            if self._detect_sod_conflicts(u)
        )

        return CertificationReport(
            tenant_id=tenant_id,
            total_users=len(users),
            active_users=sum(1 for u in users if u.is_active),
            inactive_users=sum(1 for u in users if not u.is_active),
            users_with_elevated_access=elevated,
            pending_reviews=pending,
            access_violations=violations,
            certifications_due=len([
                r for r in self._reviews
                if r.tenant_id == tenant_id
                and r.expires_at
                and r.expires_at < datetime.now(timezone.utc).isoformat()
            ]),
        )

    # ── Access Audit ──

    def get_access_audit(self, tenant_id: str) -> dict[str, Any]:
        """Generate an access audit for a tenant."""
        users = self._rbac.get_users_for_tenant(tenant_id)
        certification = self.generate_certification_report(tenant_id)

        return {
            "tenant_id": tenant_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "certification": certification.to_dict(),
            "user_access": [
                {
                    "user_id": u.user_id,
                    "email": u.email,
                    "is_active": u.is_active,
                    "roles": [r.value for r in u.roles],
                    "elevated_roles": [r.value for r in u.roles if r in self.ELEVATED_ROLES],
                    "sod_conflicts": [list(c) for c in self._detect_sod_conflicts(u)],
                    "last_review": next(
                        (r.to_dict() for r in reversed(self._reviews)
                         if r.target_user_id == u.user_id), None
                    ),
                }
                for u in users
            ],
            "total_reviews": len([r for r in self._reviews if r.tenant_id == tenant_id]),
        }

    def get_reviews(self, tenant_id: str = "") -> list[dict]:
        reviews = self._reviews
        if tenant_id:
            reviews = [r for r in reviews if r.tenant_id == tenant_id]
        return [r.to_dict() for r in reviews]

    # ── Internal ──

    def _detect_sod_conflicts(self, user) -> list[tuple[str, str]]:
        """Detect segregation of duty conflicts for a user."""
        conflicts = []
        user_roles = set(user.roles)
        for role_a, role_b in self.SOD_CONFLICTS:
            if role_a in user_roles and role_b in user_roles:
                conflicts.append((role_a.value, role_b.value))
        return conflicts
