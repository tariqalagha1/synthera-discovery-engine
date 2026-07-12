"""Customer Success — health monitoring, QBR templates, renewal workflows.

Generates customer health scorecards, quarterly business review templates,
and proactive engagement recommendations for customer success teams.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone

from .commercial_types import CustomerHealthScore, QBRTemplate, PilotHealth


class CustomerSuccess:
    """Customer success management and health monitoring.

    Provides: health scorecards, QBR templates, renewal risk detection,
    and expansion opportunity identification.
    """

    def __init__(self):
        self._health_scores: dict[str, CustomerHealthScore] = {}
        self._qbrs: dict[str, QBRTemplate] = {}

    # ── Health Monitoring ──

    def assess_health(
        self,
        customer_id: str,
        usage_metrics: dict | None = None,
        engagement_signals: dict | None = None,
        satisfaction_score: float | None = None,
        technical_issues: int = 0,
        days_since_last_login: int = 0,
        subscription_status: str = "active",
    ) -> CustomerHealthScore:
        """Generate a customer health scorecard.

        Combines usage, engagement, satisfaction, technical, and commercial
        signals into a single health score.
        """
        usage_health = self._compute_usage_health(usage_metrics or {})
        engagement_health = self._compute_engagement_health(
            engagement_signals or {}, days_since_last_login,
        )
        satisfaction_health = self._compute_satisfaction_health(satisfaction_score or 4.0)
        technical_health = self._compute_technical_health(technical_issues)
        commercial_health = self._compute_commercial_health(subscription_status)

        overall = (
            usage_health * 0.25
            + engagement_health * 0.20
            + satisfaction_health * 0.20
            + technical_health * 0.20
            + commercial_health * 0.15
        )

        risk_factors = self._identify_risks(
            usage_health, engagement_health, satisfaction_health,
            technical_health, commercial_health,
        )

        recommendations = self._generate_recommendations(risk_factors)

        score = CustomerHealthScore(
            customer_id=customer_id,
            overall_score=round(overall, 1),
            usage_health=round(usage_health, 1),
            engagement_health=round(engagement_health, 1),
            satisfaction_health=round(satisfaction_health, 1),
            technical_health=round(technical_health, 1),
            commercial_health=round(commercial_health, 1),
            risk_factors=risk_factors,
            recommendations=recommendations,
        )

        self._health_scores[customer_id] = score
        return score

    def get_health(self, customer_id: str) -> CustomerHealthScore:
        """Get the latest health score for a customer."""
        if customer_id not in self._health_scores:
            raise KeyError(f"No health score for customer '{customer_id}'")
        return self._health_scores[customer_id]

    def health_summary(self) -> dict:
        """Get a summary of all customer health scores."""
        scores = list(self._health_scores.values())
        if not scores:
            return {"total": 0, "healthy": 0, "at_risk": 0, "critical": 0}

        healthy = sum(1 for s in scores if s.overall_score >= 80)
        at_risk = sum(1 for s in scores if 50 <= s.overall_score < 80)
        critical = sum(1 for s in scores if s.overall_score < 50)

        return {
            "total": len(scores),
            "healthy": healthy,
            "at_risk": at_risk,
            "critical": critical,
            "avg_score": round(sum(s.overall_score for s in scores) / len(scores), 1),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── QBR Templates ──

    def generate_qbr(
        self,
        customer_id: str,
        quarter: str = "Q3",
        year: int = 2026,
        usage_data: dict | None = None,
        value_stories: list[str] | None = None,
        expansion_ops: list[str] | None = None,
    ) -> QBRTemplate:
        """Generate a Quarterly Business Review template."""
        health = self._health_scores.get(customer_id)
        score = health.overall_score if health else 100.0

        qbr = QBRTemplate(
            customer_id=customer_id,
            quarter=quarter,
            year=year,
            executive_summary=self._generate_qbr_summary(customer_id, score),
            usage_metrics=usage_data or {
                "workflows_run": 0,
                "candidates_analyzed": 0,
                "reports_generated": 0,
                "active_users": 0,
            },
            value_delivered=value_stories or [
                "Accelerated evidence synthesis workflow",
                "Reduced time-to-insight for key candidates",
                "Generated regulatory-grade evidence packages",
            ],
            roi_actual={"estimated_annual_savings": "$0", "roi_multiple": "N/A"},
            roadmap_alignment=[
                "Continued platform enhancements",
                "New data source integrations as requested",
                "Feature prioritization based on customer feedback",
            ],
            expansion_opportunities=expansion_ops or [
                "Expand to additional therapeutic areas",
                "Add more user seats for broader team adoption",
                "Upgrade to Enterprise tier for advanced features",
            ],
            action_items=[
                "Schedule follow-up on expansion opportunities",
                "Address any outstanding technical issues",
                "Plan next quarter success milestones",
            ],
        )

        self._qbrs[qbr.qbr_id] = qbr
        return qbr

    def get_qbr(self, qbr_id: str) -> QBRTemplate:
        """Get a QBR by ID."""
        if qbr_id not in self._qbrs:
            raise KeyError(f"QBR '{qbr_id}' not found")
        return self._qbrs[qbr_id]

    def list_qbrs(self, customer_id: str | None = None) -> list[dict]:
        """List QBRs, optionally filtered by customer."""
        if customer_id:
            return [q.to_dict() for q in self._qbrs.values()
                    if q.customer_id == customer_id]
        return [q.to_dict() for q in self._qbrs.values()]

    # ── Renewal Playbook ──

    def generate_renewal_playbook(self, customer_id: str) -> dict:
        """Generate a renewal playbook for a customer approaching renewal."""
        health = self._health_scores.get(customer_id)

        playbook = {
            "customer_id": customer_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "renewal_recommendation": "RENEW",
        }

        if health:
            playbook["health_score"] = health.overall_score
            if health.overall_score >= 80:
                playbook["strategy"] = "EXPAND — Customer is healthy, pursue expansion"
                playbook["talking_points"] = [
                    "Highlight ROI delivered to date",
                    "Present expansion use cases",
                    "Introduce Enterprise tier benefits",
                    "Secure multi-year commitment",
                ]
            elif health.overall_score >= 50:
                playbook["strategy"] = "REMEDIATE — Address concerns before renewal"
                playbook["renewal_recommendation"] = "RENEW_WITH_REMEDIATION"
                playbook["talking_points"] = [
                    "Acknowledge and address risk factors",
                    "Present remediation plan with timeline",
                    "Offer additional support during renewal period",
                    "Demonstrate commitment to their success",
                ]
            else:
                playbook["strategy"] = "RESCUE — Critical intervention required"
                playbook["renewal_recommendation"] = "AT_RISK"
                playbook["talking_points"] = [
                    "Escalate to executive sponsor immediately",
                    "Present comprehensive recovery plan",
                    "Consider temporary pricing concession",
                    "Assign dedicated technical resources",
                ]

        return playbook

    # ── Internal ──

    @staticmethod
    def _compute_usage_health(metrics: dict) -> float:
        workflows = metrics.get("workflows_run", 0)
        candidates = metrics.get("candidates_analyzed", 0)
        if workflows == 0:
            return 30.0  # Registered but not using
        if workflows < 5:
            return 60.0
        if workflows < 20:
            return 80.0
        return 100.0

    @staticmethod
    def _compute_engagement_health(
        signals: dict, days_since_login: int,
    ) -> float:
        if days_since_login > 30:
            return 10.0
        if days_since_login > 14:
            return 40.0
        if days_since_login > 7:
            return 70.0
        return 100.0

    @staticmethod
    def _compute_satisfaction_health(score: float) -> float:
        if score >= 4.0:
            return 100.0
        if score >= 3.0:
            return 75.0
        if score >= 2.0:
            return 50.0
        return 25.0

    @staticmethod
    def _compute_technical_health(issues: int) -> float:
        if issues == 0:
            return 100.0
        if issues <= 3:
            return 70.0
        if issues <= 5:
            return 40.0
        return 10.0

    @staticmethod
    def _compute_commercial_health(status: str) -> float:
        scores = {
            "active": 100.0,
            "trial": 80.0,
            "past_due": 30.0,
            "suspended": 10.0,
            "cancelled": 0.0,
        }
        return scores.get(status, 50.0)

    @staticmethod
    def _identify_risks(
        usage: float, engagement: float, satisfaction: float,
        technical: float, commercial: float,
    ) -> list[str]:
        risks: list[str] = []
        if usage < 50:
            risks.append("Low platform usage — customer may not be realizing value")
        if engagement < 40:
            risks.append("Disengaged users — risk of churn")
        if satisfaction < 60:
            risks.append("Low satisfaction — address concerns proactively")
        if technical < 50:
            risks.append("Technical issues impacting experience")
        if commercial < 50:
            risks.append("Commercial risk — subscription or payment issues")
        return risks

    @staticmethod
    def _generate_recommendations(risks: list[str]) -> list[str]:
        recs: list[str] = []
        for risk in risks:
            if "usage" in risk.lower():
                recs.append("Schedule training session and workflow review")
            if "disengaged" in risk.lower():
                recs.append("Reach out to users — understand blockers, offer help")
            if "satisfaction" in risk.lower():
                recs.append("Conduct satisfaction survey and address top concerns")
            if "technical" in risk.lower():
                recs.append("Escalate to support — resolve outstanding issues within 48h")
            if "commercial" in risk.lower():
                recs.append("Engage account executive — address billing/contract issues")
        if not recs:
            recs.append("Customer is healthy — continue regular engagement cadence")
        return recs

    @staticmethod
    def _generate_qbr_summary(customer_id: str, health_score: float) -> str:
        if health_score >= 80:
            return (
                f"Customer {customer_id} is in excellent health ({health_score:.0f}/100). "
                "Platform adoption is strong and value delivery is on track. "
                "Recommended: explore expansion opportunities."
            )
        elif health_score >= 50:
            return (
                f"Customer {customer_id} shows moderate health ({health_score:.0f}/100). "
                "Some areas need attention. Recommended: address risk factors before next quarter."
            )
        return (
            f"Customer {customer_id} is at risk ({health_score:.0f}/100). "
            "Immediate intervention required. Recommended: executive escalation and recovery plan."
        )
