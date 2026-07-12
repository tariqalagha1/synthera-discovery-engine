"""Operations Service — platform resilience orchestrator.

Ties together platform watchdog, dependency monitor, circuit breakers,
recovery manager, anomaly detector, and operational dashboard into
a single operational resilience service.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import json
from datetime import datetime, timezone
from typing import Any

from .operations_types import (
    CircuitBreakerConfig, PlatformHealthSnapshot,
)
from .platform_watchdog import PlatformWatchdog
from .dependency_monitor import DependencyMonitor
from .circuit_breaker import CircuitBreaker, CircuitBreakerRegistry, CircuitBreakerOpenError
from .recovery_manager import RecoveryManager
from .anomaly_detector import AnomalyDetector
from .operational_dashboard import OperationalDashboard


class OperationsService:
    """Platform resilience orchestrator.

    Provides: degradation detection, dependency health tracking,
    circuit breaker protection, automatic recovery, anomaly detection,
    and operational dashboards.
    """

    def __init__(self):
        self.watchdog = PlatformWatchdog()
        self.dependencies = DependencyMonitor()
        self.circuits = CircuitBreakerRegistry()
        self.recovery = RecoveryManager()
        self.anomalies = AnomalyDetector()
        self.dashboard = OperationalDashboard(
            self.watchdog, self.dependencies, self.circuits,
            self.recovery, self.anomalies,
        )

        # Register core platform dependencies
        self._register_core_dependencies()

    # ── Platform Health ──

    def assess_health(self, tenant_health: dict[str, dict] | None = None) -> dict[str, Any]:
        """Assess platform-wide health and detect degradation."""
        health = self.watchdog.assess_platform_health(tenant_health or {})
        alerts = self.watchdog.detect_degradation(health)
        return {
            "health": health.to_dict(),
            "degradation_alerts": [a.to_dict() for a in alerts],
            "alert_count": len(alerts),
        }

    def get_active_alerts(self) -> list[dict]:
        return self.watchdog.get_active_alerts()

    def acknowledge_alert(self, alert_id: str) -> bool:
        return self.watchdog.acknowledge_alert(alert_id)

    def resolve_alert(self, alert_id: str) -> bool:
        return self.watchdog.resolve_alert(alert_id)

    # ── Dependency Management ──

    def register_dependency(self, name: str, is_critical: bool = False) -> dict[str, Any]:
        dep = self.dependencies.register_dependency(name, is_critical)
        # Also create a circuit breaker for this dependency
        self.circuits.register(name, CircuitBreakerConfig(
            name=name,
            failure_threshold=5 if is_critical else 8,
            recovery_timeout_seconds=30 if is_critical else 60,
        ))
        return dep.to_dict()

    def report_dependency_health(
        self, name: str, healthy: bool,
        response_time_ms: float = 0.0,
        error_rate: float = 0.0,
    ) -> dict[str, Any]:
        dep = self.dependencies.report_health(name, healthy, response_time_ms, error_rate)
        return dep.to_dict()

    def get_dependency_status(self) -> dict[str, Any]:
        return {
            "summary": self.dependencies.get_health_summary(),
            "dependencies": self.dependencies.get_all_dependencies(),
        }

    # ── Circuit Breaker ──

    def get_circuit_breaker(self, name: str) -> CircuitBreaker:
        return self.circuits.get(name)

    def protected_call(
        self, name: str, fn, fallback=None,
    ) -> Any:
        """Execute a function through a named circuit breaker.

        Usage:
            result = ops.protected_call(
                "pubmed", lambda: fetch_pubmed(query),
                fallback=lambda: fetch_from_cache(query),
            )
        """
        breaker = self.circuits.get_or_create(name)
        return breaker.call(fn, fallback)

    def get_circuit_status(self) -> list[dict]:
        return self.circuits.get_all_status()

    def reset_circuit(self, name: str) -> None:
        self.circuits.get(name).force_close()

    # ── Recovery ──

    def create_recovery_plan(
        self, target: str, strategies: list[str],
        max_attempts: int = 3,
    ) -> dict[str, Any]:
        plan = self.recovery.create_plan(target, strategies, max_attempts)
        return plan.to_dict()

    def attempt_recovery(self, plan_id: str, strategy_fn, strategy_name: str = "") -> dict[str, Any]:
        attempt = self.recovery.attempt_recovery(plan_id, strategy_fn, strategy_name)
        return attempt.to_dict()

    def run_recovery(self, plan_id: str,
                     strategies: list[tuple[str, Any]]) -> dict[str, Any]:
        """Run a complete recovery plan with named strategies."""
        plan = self.recovery.run_recovery_plan(plan_id, strategies)
        return plan.to_dict()

    def get_recovery_status(self) -> dict[str, Any]:
        return self.recovery.generate_recovery_status_report()

    # ── Anomaly Detection ──

    def record_metric(self, tenant_id: str, metric_name: str, value: float) -> None:
        self.anomalies.record_metric(tenant_id, metric_name, value)

    def detect_anomalies(self, tenant_id: str | None = None) -> dict[str, Any]:
        if tenant_id:
            results = {tenant_id: self.anomalies.detect_anomalies(tenant_id)}
        else:
            results = self.anomalies.detect_all_tenants()

        total = sum(len(v) for v in results.values())
        return {
            "total_anomalies": total,
            "by_tenant": {
                tid: [a.to_dict() for a in anomalies]
                for tid, anomalies in results.items()
            },
        }

    def get_anomalies(self) -> list[dict]:
        return self.anomalies.get_active_anomalies()

    # ── Dashboard ──

    def get_dashboard(self, tenant_health: dict[str, dict] | None = None) -> dict[str, Any]:
        return self.dashboard.get_dashboard(tenant_health)

    def get_quick_status(self) -> dict[str, Any]:
        return self.dashboard.get_quick_status()

    def verify_operational_readiness(self) -> dict[str, Any]:
        return self.dashboard.verify_operational_readiness()

    # ── Incident Reports ──

    def generate_incident_report(self, hours: int = 24) -> dict[str, Any]:
        return self.dashboard.generate_incident_report(hours)

    def generate_operational_health_report(self) -> dict[str, Any]:
        """Generate the operational_health_report.json deliverable."""
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "quick_status": self.get_quick_status(),
            "dependencies": self.get_dependency_status(),
            "circuit_breakers": self.get_circuit_status(),
            "recovery": self.get_recovery_status(),
            "anomalies": self.get_anomalies(),
            "active_alerts": self.get_active_alerts(),
        }

    def generate_resilience_audit(self) -> dict[str, Any]:
        """Generate the resilience_audit.json deliverable."""
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "operational_readiness": self.verify_operational_readiness(),
            "circuit_breaker_coverage": {
                "total": len(self.circuits._breakers),
                "open": self.circuits.open_count(),
            },
            "recovery_statistics": {
                "total_plans": len(self.recovery._plans),
                "succeeded": self.recovery.get_succeeded_recoveries(),
                "failed": self.recovery.get_failed_recoveries(),
            },
            "dependency_coverage": {
                "total": len(self.dependencies._dependencies),
                "healthy": self.dependencies.healthy_count(),
                "degraded": self.dependencies.degraded_count(),
            },
            "alert_coverage": {
                "total_alerts": len(self.watchdog._alerts),
                "active": len(self.watchdog.get_active_alerts()),
            },
        }

    # ── Internal ──

    def _register_core_dependencies(self) -> None:
        """Register core platform dependencies for monitoring."""
        core_deps = [
            ("PubMed", True),
            ("ChEMBL", True),
            ("ClinicalTrials.gov", True),
            ("DrugBank", True),
            ("FAERS", False),
            ("UniProt", False),
            ("OpenTargets", False),
        ]
        for name, is_critical in core_deps:
            self.register_dependency(name, is_critical)
