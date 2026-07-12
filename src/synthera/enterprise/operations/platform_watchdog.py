"""Platform Watchdog — degradation detection before customers notice.

Monitors tenant health, workflow success rates, error patterns,
and response times across the platform. Generates alerts when
degradation thresholds are crossed.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta
from typing import Any

from .operations_types import (
    PlatformAlert, AlertSeverity, AlertCategory, PlatformHealthSnapshot,
)


class PlatformWatchdog:
    """Detects platform degradation before customers notice.

    Tracks: tenant health trends, workflow success rates, error rates,
    response times, and circuit breaker status.
    """

    DEGRADATION_THRESHOLDS = {
        "workflow_success_rate": 85.0,      # Below 85% = WARNING
        "workflow_success_rate_critical": 60.0,  # Below 60% = CRITICAL
        "error_rate_warning": 5.0,          # Above 5% = WARNING
        "error_rate_critical": 15.0,        # Above 15% = CRITICAL
        "response_time_warning_ms": 2000,   # Above 2s = WARNING
        "response_time_critical_ms": 5000,  # Above 5s = CRITICAL
        "trend_window_hours": 1,            # Look at last hour for trends
        "max_healthy_check_age_minutes": 5, # Stale health data = WARNING
    }

    def __init__(self):
        self._alerts: list[PlatformAlert] = []
        self._health_history: list[PlatformHealthSnapshot] = []
        self._metrics: dict[str, list[dict]] = {}

    # ── Health Assessment ──

    def assess_platform_health(
        self,
        tenant_health_reports: dict[str, dict],
        metrics: dict[str, Any] | None = None,
    ) -> PlatformHealthSnapshot:
        """Generate a platform-wide health snapshot."""
        snapshot = PlatformHealthSnapshot()

        tenant_scores = [
            r.get("health_score", 100.0)
            for r in tenant_health_reports.values()
        ]
        if tenant_scores:
            snapshot.overall_status = self._overall_status(tenant_scores)

        snapshot.tenant_count = len(tenant_health_reports)

        if metrics:
            snapshot.active_workflow_count = metrics.get("active_workflows", 0)
            snapshot.workflow_success_rate = metrics.get("workflow_success_rate", 100.0)
            snapshot.avg_response_time_ms = metrics.get("avg_response_time_ms", 0.0)
            snapshot.error_rate = metrics.get("error_rate", 0.0)
            snapshot.circuit_breakers_open = metrics.get("circuit_breakers_open", 0)
            snapshot.dependencies_healthy = metrics.get("dependencies_healthy", 0)
            snapshot.dependencies_degraded = metrics.get("dependencies_degraded", 0)
            snapshot.active_alerts = metrics.get("active_alerts", 0)
            snapshot.active_anomalies = metrics.get("active_anomalies", 0)
            snapshot.recovery_in_progress = metrics.get("recovery_in_progress", 0)
            snapshot.recovery_failed = metrics.get("recovery_failed", 0)

        self._health_history.append(snapshot)
        return snapshot

    # ── Degradation Detection ──

    def detect_degradation(
        self,
        current: PlatformHealthSnapshot,
        trend_data: dict[str, Any] | None = None,
    ) -> list[PlatformAlert]:
        """Detect degradation by comparing current health against thresholds."""
        alerts: list[PlatformAlert] = []
        now = datetime.now(timezone.utc).isoformat()

        # Workflow success rate
        if current.workflow_success_rate < self.DEGRADATION_THRESHOLDS["workflow_success_rate_critical"]:
            alerts.append(PlatformAlert(
                severity=AlertSeverity.CRITICAL,
                category=AlertCategory.PLATFORM_HEALTH,
                title="Workflow success rate critical",
                detail=f"Success rate is {current.workflow_success_rate:.1f}% (critical threshold: 60%)",
                source="platform_watchdog",
                triggered_at=now,
            ))
        elif current.workflow_success_rate < self.DEGRADATION_THRESHOLDS["workflow_success_rate"]:
            alerts.append(PlatformAlert(
                severity=AlertSeverity.WARNING,
                category=AlertCategory.PLATFORM_HEALTH,
                title="Workflow success rate degraded",
                detail=f"Success rate is {current.workflow_success_rate:.1f}% (threshold: 85%)",
                source="platform_watchdog",
                triggered_at=now,
            ))

        # Error rate
        if current.error_rate > self.DEGRADATION_THRESHOLDS["error_rate_critical"]:
            alerts.append(PlatformAlert(
                severity=AlertSeverity.CRITICAL,
                category=AlertCategory.PLATFORM_HEALTH,
                title=f"Error rate is {current.error_rate:.1f}% — critical",
                detail=f"Error rate exceeds {self.DEGRADATION_THRESHOLDS['error_rate_critical']}% threshold",
                source="platform_watchdog",
                triggered_at=now,
            ))
        elif current.error_rate > self.DEGRADATION_THRESHOLDS["error_rate_warning"]:
            alerts.append(PlatformAlert(
                severity=AlertSeverity.WARNING,
                category=AlertCategory.PLATFORM_HEALTH,
                title=f"Error rate is {current.error_rate:.1f}% — elevated",
                detail=f"Error rate exceeds {self.DEGRADATION_THRESHOLDS['error_rate_warning']}% threshold",
                source="platform_watchdog",
                triggered_at=now,
            ))

        # Response time
        if current.avg_response_time_ms > self.DEGRADATION_THRESHOLDS["response_time_critical_ms"]:
            alerts.append(PlatformAlert(
                severity=AlertSeverity.WARNING,
                category=AlertCategory.PLATFORM_HEALTH,
                title=f"Response time is {current.avg_response_time_ms:.0f}ms — slow",
                detail="Average response time exceeds critical threshold",
                source="platform_watchdog",
                triggered_at=now,
            ))

        # Circuit breakers
        if current.circuit_breakers_open > 0:
            alerts.append(PlatformAlert(
                severity=AlertSeverity.WARNING,
                category=AlertCategory.CIRCUIT_OPEN,
                title=f"{current.circuit_breakers_open} circuit breaker(s) open",
                detail="One or more circuit breakers are open — dependent services may be unavailable",
                source="platform_watchdog",
                triggered_at=now,
            ))

        # Dependency degradation
        if current.dependencies_degraded > 0:
            alerts.append(PlatformAlert(
                severity=AlertSeverity.WARNING,
                category=AlertCategory.DEPENDENCY_FAILURE,
                title=f"{current.dependencies_degraded} dependencies degraded",
                detail="External dependencies are degraded — service quality may be affected",
                source="platform_watchdog",
                triggered_at=now,
            ))

        # Recovery failures
        if current.recovery_failed > 0:
            alerts.append(PlatformAlert(
                severity=AlertSeverity.CRITICAL,
                category=AlertCategory.RECOVERY_FAILED,
                title=f"{current.recovery_failed} recovery plan(s) failed",
                detail="Automatic recovery attempts have been exhausted — manual intervention required",
                source="platform_watchdog",
                triggered_at=now,
            ))

        self._alerts.extend(alerts)
        return alerts

    # ── Alert Management ──

    def get_active_alerts(self) -> list[dict]:
        """Get all unresolved alerts."""
        return [a.to_dict() for a in self._alerts if not a.resolved_at]

    def acknowledge_alert(self, alert_id: str) -> bool:
        """Acknowledge an alert."""
        for a in self._alerts:
            if a.alert_id == alert_id:
                a.acknowledged = True
                return True
        return False

    def resolve_alert(self, alert_id: str) -> bool:
        """Resolve an alert."""
        for a in self._alerts:
            if a.alert_id == alert_id:
                a.resolved_at = datetime.now(timezone.utc).isoformat()
                return True
        return False

    def get_alert_history(self) -> list[dict]:
        return [a.to_dict() for a in self._alerts]

    def get_health_history(self) -> list[dict]:
        return [h.to_dict() for h in self._health_history[-50:]]

    # ── Internal ──

    def _overall_status(self, tenant_scores: list[float]) -> str:
        avg = sum(tenant_scores) / len(tenant_scores)
        degraded = sum(1 for s in tenant_scores if s < 60.0)
        if degraded > 0:
            return "DEGRADED"
        if avg < 70.0:
            return "AT_RISK"
        return "HEALTHY"
