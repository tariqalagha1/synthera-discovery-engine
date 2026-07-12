"""Operational Dashboard — unified platform operations view.

Aggregates platform health, dependency status, anomaly detection,
circuit breaker states, and recovery status into a single dashboard.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone, timedelta
from typing import Any

from .platform_watchdog import PlatformWatchdog
from .dependency_monitor import DependencyMonitor
from .circuit_breaker import CircuitBreakerRegistry
from .recovery_manager import RecoveryManager
from .anomaly_detector import AnomalyDetector


class OperationalDashboard:
    """Unified operational dashboard aggregating all ops subsystems.

    Provides a single view of platform health, degradation alerts,
    dependency status, anomalies, circuit breakers, and recovery status.
    """

    def __init__(
        self,
        watchdog: PlatformWatchdog,
        dependencies: DependencyMonitor,
        circuits: CircuitBreakerRegistry,
        recovery: RecoveryManager,
        anomalies: AnomalyDetector,
    ):
        self.watchdog = watchdog
        self.dependencies = dependencies
        self.circuits = circuits
        self.recovery = recovery
        self.anomalies = anomalies

    # ── Unified Dashboard ──

    def get_dashboard(self, tenant_health_reports: dict[str, dict] | None = None) -> dict[str, Any]:
        """Generate the complete operational dashboard."""
        now = datetime.now(timezone.utc).isoformat()

        # Platform health
        metrics = {
            "active_workflows": 0,
            "workflow_success_rate": 100.0,
            "avg_response_time_ms": 0.0,
            "error_rate": 0.0,
            "circuit_breakers_open": self.circuits.open_count(),
            "dependencies_healthy": self.dependencies.healthy_count(),
            "dependencies_degraded": self.dependencies.degraded_count(),
            "active_alerts": len(self.watchdog.get_active_alerts()),
            "active_anomalies": len(self.anomalies.get_active_anomalies()),
            "recovery_in_progress": self.recovery.get_active_recoveries(),
            "recovery_failed": self.recovery.get_failed_recoveries(),
        }

        health = self.watchdog.assess_platform_health(
            tenant_health_reports or {}, metrics,
        )

        return {
            "generated_at": now,
            "platform_health": health.to_dict(),
            "active_alerts": self.watchdog.get_active_alerts()[-20:],
            "dependencies": {
                "summary": self.dependencies.get_health_summary(),
                "details": self.dependencies.get_all_dependencies(),
            },
            "circuit_breakers": self.circuits.get_all_status(),
            "recovery": self.recovery.generate_recovery_status_report(),
            "anomalies": self.anomalies.get_active_anomalies()[-20:],
        }

    # ── Quick Status ──

    def get_quick_status(self) -> dict[str, Any]:
        """Get a quick operational status summary."""
        active_alerts = self.watchdog.get_active_alerts()
        critical_alerts = [a for a in active_alerts if a.get("severity") == "CRITICAL"]
        unhealthy_deps = self.dependencies.get_unhealthy_dependencies()
        open_circuits = self.circuits.open_count()
        active_anomalies = len(self.anomalies.get_active_anomalies())
        failed_recoveries = self.recovery.get_failed_recoveries()

        # Derive overall status
        if critical_alerts or failed_recoveries > 0:
            overall = "DEGRADED"
        elif open_circuits > 0 or unhealthy_deps or active_anomalies > 0:
            overall = "AT_RISK"
        else:
            overall = "HEALTHY"

        return {
            "overall_status": overall,
            "critical_alerts": len(critical_alerts),
            "warning_alerts": len(active_alerts) - len(critical_alerts),
            "unhealthy_dependencies": len(unhealthy_deps),
            "open_circuit_breakers": open_circuits,
            "active_anomalies": active_anomalies,
            "failed_recoveries": failed_recoveries,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── Operational Readiness ──

    def verify_operational_readiness(self) -> dict[str, Any]:
        """Verify the platform is operationally ready for production scale.

        Checks: monitoring coverage, recovery capability, circuit protection,
        dependency tracking, anomaly detection coverage.
        """
        total_deps = len(self.dependencies.get_all_dependencies())
        critical_deps_healthy = sum(
            1 for d in self.dependencies._dependencies.values()
            if d.is_critical and d.status.value == "HEALTHY"
        )

        checks = {
            "monitoring_active": len(self.watchdog.get_health_history()) > 0,
            "dependencies_tracked": total_deps > 0,
            "circuit_breakers_configured": len(self.circuits._breakers) > 0,
            "recovery_plans_available": len(self.recovery._plans) > 0,
            "anomaly_detection_configured": len(self.anomalies._history) > 0,
            "no_critical_alerts_unacknowledged": not any(
                a.get("severity") == "CRITICAL" and not a.get("acknowledged")
                for a in self.watchdog.get_active_alerts()
            ),
        }

        all_ready = all(checks.values())

        return {
            "operational_readiness": "READY" if all_ready else "NOT_READY",
            "checks": checks,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── Health Report Generation ──

    def generate_incident_report(self, hours: int = 24) -> dict[str, Any]:
        """Generate an incident report for the last N hours."""
        now = datetime.now(timezone.utc)
        cutoff = (now - timedelta(hours=hours)).isoformat()

        recent_alerts = [
            a for a in self.watchdog.get_alert_history()
            if a.get("triggered_at", "") >= cutoff
        ]

        return {
            "report_type": "INCIDENT_REPORT",
            "period_hours": hours,
            "generated_at": now.isoformat(),
            "total_alerts": len(recent_alerts),
            "by_severity": {
                "CRITICAL": sum(1 for a in recent_alerts if a.get("severity") == "CRITICAL"),
                "WARNING": sum(1 for a in recent_alerts if a.get("severity") == "WARNING"),
                "INFO": sum(1 for a in recent_alerts if a.get("severity") == "INFO"),
            },
            "alerts": recent_alerts,
            "health_history": self.watchdog.get_health_history()[-10:],
        }
