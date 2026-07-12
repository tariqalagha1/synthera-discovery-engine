"""Tenant Health Monitor — health scoring, risk flags, intervention recommendations.

Monitors tenant activity, workflow success rate, queue backlog,
SLA compliance, storage growth, source health, and support incidents.
Generates health scores and risk flags with actionable recommendations.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta
from typing import Any

from .types import HealthGrade, RiskFlag, TenantHealthReport


class TenantHealthMonitor:
    """Monitors tenant operational health and generates risk assessments.

    Composes data from multiple enterprise services to produce
    health scores, risk flags, and intervention recommendations.
    """

    # Thresholds
    WORKFLOW_FAILURE_THRESHOLD = 15.0     # % — flag if success rate drops below 85%
    QUEUE_BACKLOG_THRESHOLD = 10          # Flag if backlog exceeds this
    SLA_COMPLIANCE_THRESHOLD = 95.0       # % — flag if SLA compliance drops below 95%
    STORAGE_GROWTH_THRESHOLD_MB = 50.0    # MB/day — flag anomalous growth
    INACTIVE_DAYS_THRESHOLD = 30          # Flag if no activity for 30 days
    QUOTA_WARNING_PCT = 80.0              # % — warn if usage exceeds this
    QUOTA_CRITICAL_PCT = 95.0             # % — critical if usage exceeds this

    def __init__(self):
        self._tenant_data: dict[str, dict[str, Any]] = {}

    def register_tenant_data(self, tenant_id: str, data: dict[str, Any]) -> None:
        """Register operational data for a tenant."""
        self._tenant_data[tenant_id] = data

    def assess_health(self, tenant_id: str, quota_snapshot: dict | None = None) -> TenantHealthReport:
        """Generate a comprehensive health assessment for a tenant."""
        data = self._tenant_data.get(tenant_id, {})

        report = TenantHealthReport(tenant_id=tenant_id)

        # Gather metrics
        report.active_workflows = data.get("active_workflows", 0)
        report.workflow_success_rate = data.get("workflow_success_rate", 100.0)
        report.queue_backlog = data.get("queue_backlog", 0)
        report.sla_compliance_pct = data.get("sla_compliance_pct", 100.0)
        report.storage_growth_mb_per_day = data.get("storage_growth_mb_per_day", 0.0)
        report.source_health_ok = data.get("source_health_ok", True)
        report.open_support_incidents = data.get("open_support_incidents", 0)

        # Assess risk flags
        risk_flags: list[RiskFlag] = []

        # Workflow failures
        if report.workflow_success_rate < (100.0 - self.WORKFLOW_FAILURE_THRESHOLD):
            risk_flags.append(RiskFlag.WORKFLOW_FAILURE_RATE_HIGH)

        # Queue backlog
        if report.queue_backlog > self.QUEUE_BACKLOG_THRESHOLD:
            risk_flags.append(RiskFlag.QUEUE_BACKLOG)

        # SLA breach
        if report.sla_compliance_pct < self.SLA_COMPLIANCE_THRESHOLD:
            risk_flags.append(RiskFlag.SLA_BREACH)

        # Storage growth anomaly
        if report.storage_growth_mb_per_day > self.STORAGE_GROWTH_THRESHOLD_MB:
            risk_flags.append(RiskFlag.STORAGE_GROWTH_ANOMALOUS)

        # Source health
        if not report.source_health_ok:
            risk_flags.append(RiskFlag.SOURCE_HEALTH_DEGRADED)

        # Support incidents
        if report.open_support_incidents > 0:
            risk_flags.append(RiskFlag.SUPPORT_INCIDENT_OPEN)

        # Quota checks
        if quota_snapshot:
            self._check_quota_risks(risk_flags, quota_snapshot)

        # Inactivity check
        last_activity = data.get("last_activity_at")
        if last_activity:
            try:
                last_dt = datetime.fromisoformat(last_activity)
                days_inactive = (datetime.now(timezone.utc) - last_dt).days
                if days_inactive > self.INACTIVE_DAYS_THRESHOLD:
                    risk_flags.append(RiskFlag.INACTIVE_TENANT)
            except (ValueError, TypeError):
                pass

        report.risk_flags = risk_flags

        # Compute health score
        report.health_score = self._compute_health_score(report)
        report.health_grade = self._grade_health(report.health_score)

        # Generate recommendations
        report.recommendations = self._generate_recommendations(report)

        return report

    def assess_all_tenants(self, quota_snapshots: dict[str, dict] | None = None) -> dict[str, TenantHealthReport]:
        """Generate health reports for all registered tenants."""
        return {
            tid: self.assess_health(tid, quota_snapshots.get(tid) if quota_snapshots else None)
            for tid in self._tenant_data
        }

    def generate_health_report_json(self, reports: dict[str, TenantHealthReport]) -> dict[str, Any]:
        """Generate the tenant_health_report.json deliverable."""
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_tenants": len(reports),
            "by_grade": {
                grade.value: sum(1 for r in reports.values() if r.health_grade == grade)
                for grade in HealthGrade
            },
            "tenants": {tid: r.to_dict() for tid, r in reports.items()},
            "risk_summary": {
                rf.value: sum(1 for r in reports.values() if rf in r.risk_flags)
                for rf in RiskFlag
            },
        }

    # ── Internal ──

    def _compute_health_score(self, report: TenantHealthReport) -> float:
        """Compute a 0-100 health score from metrics."""
        weights = {
            "success_rate": 0.30,
            "queue": 0.15,
            "sla": 0.15,
            "storage": 0.10,
            "source": 0.10,
            "incidents": 0.10,
            "activity": 0.10,
        }

        # Success rate score (0-100)
        success_score = min(100.0, report.workflow_success_rate)

        # Queue score: 100 if 0 backlog, linearly down to 0 at 2x threshold
        queue_score = max(0.0, 100.0 - (report.queue_backlog / self.QUEUE_BACKLOG_THRESHOLD * 100.0))

        # SLA score
        sla_score = min(100.0, max(0.0, report.sla_compliance_pct))

        # Storage growth score: 100 if no growth, 0 at 10x threshold
        storage_score = max(0.0, 100.0 - (report.storage_growth_mb_per_day / (self.STORAGE_GROWTH_THRESHOLD_MB * 10) * 100.0))

        # Source health: 100 if all sources OK, 25 if degraded
        source_score = 100.0 if report.source_health_ok else 25.0

        # Incidents score: 100 if 0, -20 per incident
        incidents_score = max(0.0, 100.0 - report.open_support_incidents * 20.0)

        # Activity score: determined by risk flags
        activity_score = 100.0
        if RiskFlag.INACTIVE_TENANT in report.risk_flags:
            activity_score = 10.0
        if RiskFlag.WORKFLOW_FAILURE_RATE_HIGH in report.risk_flags:
            activity_score = max(activity_score, 30.0)

        total = (
            success_score * weights["success_rate"]
            + queue_score * weights["queue"]
            + sla_score * weights["sla"]
            + storage_score * weights["storage"]
            + source_score * weights["source"]
            + incidents_score * weights["incidents"]
            + activity_score * weights["activity"]
        )

        # Penalize critically risky tenants
        critical_count = sum(1 for rf in report.risk_flags if rf in (
            RiskFlag.QUOTA_EXCEEDED, RiskFlag.SLA_BREACH, RiskFlag.QUEUE_BACKLOG,
            RiskFlag.WORKFLOW_FAILURE_RATE_HIGH,
        ))
        penalized = max(0.0, total - critical_count * 10.0)

        return round(min(100.0, penalized), 1)

    def _grade_health(self, score: float) -> HealthGrade:
        if score >= 85.0:
            return HealthGrade.HEALTHY
        elif score >= 60.0:
            return HealthGrade.AT_RISK
        elif score >= 30.0:
            return HealthGrade.DEGRADED
        else:
            return HealthGrade.CRITICAL

    def _check_quota_risks(self, risk_flags: list[RiskFlag], quota_snapshot: dict) -> None:
        """Check quota snapshot for usage risks."""
        for resource in ["storage", "api_calls", "workflows", "reports", "users", "upload"]:
            res = quota_snapshot.get(resource, {})
            pct = res.get("usage_pct", 0)
            if pct > self.QUOTA_CRITICAL_PCT:
                risk_flags.append(RiskFlag.QUOTA_EXCEEDED)
                return  # One critical is enough
            elif pct > self.QUOTA_WARNING_PCT:
                if RiskFlag.QUOTA_APPROACHING not in risk_flags:
                    risk_flags.append(RiskFlag.QUOTA_APPROACHING)

    def _generate_recommendations(self, report: TenantHealthReport) -> list[str]:
        """Generate actionable intervention recommendations."""
        recs: list[str] = []

        if RiskFlag.WORKFLOW_FAILURE_RATE_HIGH in report.risk_flags:
            recs.append(
                f"Workflow success rate is {report.workflow_success_rate:.1f}% — "
                "investigate failed workflows and review gate evaluation logs"
            )

        if RiskFlag.QUEUE_BACKLOG in report.risk_flags:
            recs.append(
                f"Queue backlog is {report.queue_backlog} (threshold: {self.QUEUE_BACKLOG_THRESHOLD}) — "
                "consider scaling processing capacity or reviewing stuck workflows"
            )

        if RiskFlag.SLA_BREACH in report.risk_flags:
            recs.append(
                f"SLA compliance is {report.sla_compliance_pct:.1f}% (threshold: {self.SLA_COMPLIANCE_THRESHOLD}%) — "
                "review review queue SLA engine and escalation policies"
            )

        if RiskFlag.QUOTA_EXCEEDED in report.risk_flags:
            recs.append(
                "One or more quotas are critically exceeded — "
                "upgrade tenant tier or adjust quota limits immediately"
            )
        elif RiskFlag.QUOTA_APPROACHING in report.risk_flags:
            recs.append(
                "One or more quotas are approaching their limits — "
                "proactively communicate with tenant about upgrade options"
            )

        if RiskFlag.STORAGE_GROWTH_ANOMALOUS in report.risk_flags:
            recs.append(
                f"Storage growth is {report.storage_growth_mb_per_day:.1f} MB/day — "
                "review upload patterns and consider archiving old data"
            )

        if RiskFlag.SOURCE_HEALTH_DEGRADED in report.risk_flags:
            recs.append(
                "External source health is degraded — "
                "check integration health monitor and verify failover sources"
            )

        if RiskFlag.INACTIVE_TENANT in report.risk_flags:
            recs.append(
                "Tenant has been inactive for over 30 days — "
                "consider engagement outreach or archival review"
            )

        if RiskFlag.SUPPORT_INCIDENT_OPEN in report.risk_flags:
            recs.append(
                f"{report.open_support_incidents} support incidents are open — "
                "prioritize resolution and review incident patterns"
            )

        if not recs:
            recs.append("All systems nominal. No intervention required.")

        return recs
