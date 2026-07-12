"""Dependency Monitor — external dependency health tracking.

Identifies unhealthy dependencies before they impact customers.
Tracks response times, error rates, and circuit breaker states.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from .operations_types import (
    DependencyHealth, DependencyStatus, CircuitState,
    PlatformAlert, AlertSeverity, AlertCategory,
)


class DependencyMonitor:
    """Monitors external dependency health across the platform.

    Dependencies include: external data sources, API integrations,
    compute engines — anything the platform depends on.
    """

    def __init__(self):
        self._dependencies: dict[str, DependencyHealth] = {}

    # ── Registration ──

    def register_dependency(
        self, name: str, is_critical: bool = False,
    ) -> DependencyHealth:
        """Register an external dependency for monitoring."""
        dep = DependencyHealth(
            name=name,
            status=DependencyStatus.UNKNOWN,
            is_critical=is_critical,
        )
        self._dependencies[name] = dep
        return dep

    # ── Health Updates ──

    def report_health(
        self, name: str, healthy: bool,
        response_time_ms: float = 0.0,
        error_rate: float = 0.0,
    ) -> DependencyHealth:
        """Report a health check result for a dependency."""
        dep = self._dependencies.get(name)
        if dep is None:
            dep = self.register_dependency(name)

        dep.last_check_at = datetime.now(timezone.utc).isoformat()
        dep.response_time_ms = response_time_ms
        dep.error_rate = error_rate

        if healthy:
            dep.consecutive_failures = 0
            dep.status = DependencyStatus.HEALTHY
        else:
            dep.consecutive_failures += 1
            if dep.consecutive_failures >= 5:
                dep.status = DependencyStatus.UNHEALTHY
            else:
                dep.status = DependencyStatus.DEGRADED

        return dep

    # ── Circuit Breaker Integration ──

    def update_circuit_state(self, name: str, state: CircuitState) -> None:
        """Update the circuit breaker state for a dependency."""
        dep = self._dependencies.get(name)
        if dep:
            dep.circuit_state = state

    # ── Status Checks ──

    def get_dependency(self, name: str) -> DependencyHealth:
        dep = self._dependencies.get(name)
        if dep is None:
            raise KeyError(f"Dependency '{name}' not registered")
        return dep

    def get_all_dependencies(self) -> list[dict]:
        return [d.to_dict() for d in self._dependencies.values()]

    def get_unhealthy_dependencies(self) -> list[DependencyHealth]:
        return [d for d in self._dependencies.values()
                if d.status in (DependencyStatus.DEGRADED, DependencyStatus.UNHEALTHY)]

    def get_critical_unhealthy(self) -> list[DependencyHealth]:
        return [d for d in self.get_unhealthy_dependencies() if d.is_critical]

    def healthy_count(self) -> int:
        return sum(1 for d in self._dependencies.values()
                   if d.status == DependencyStatus.HEALTHY)

    def degraded_count(self) -> int:
        return sum(1 for d in self._dependencies.values()
                   if d.status in (DependencyStatus.DEGRADED, DependencyStatus.UNHEALTHY))

    # ── Alert Generation ──

    def generate_alerts(self) -> list[PlatformAlert]:
        """Generate alerts for unhealthy dependencies."""
        alerts: list[PlatformAlert] = []
        now = datetime.now(timezone.utc).isoformat()

        for dep in self._dependencies.values():
            if dep.status == DependencyStatus.UNHEALTHY:
                severity = AlertSeverity.CRITICAL if dep.is_critical else AlertSeverity.WARNING
                alerts.append(PlatformAlert(
                    severity=severity,
                    category=AlertCategory.DEPENDENCY_FAILURE,
                    title=f"Dependency '{dep.name}' is UNHEALTHY",
                    detail=f"Consecutive failures: {dep.consecutive_failures}. "
                           f"Circuit state: {dep.circuit_state.value}.",
                    source="dependency_monitor",
                    triggered_at=now,
                ))
            elif dep.status == DependencyStatus.DEGRADED:
                alerts.append(PlatformAlert(
                    severity=AlertSeverity.WARNING,
                    category=AlertCategory.DEPENDENCY_FAILURE,
                    title=f"Dependency '{dep.name}' is DEGRADED",
                    detail=f"Consecutive failures: {dep.consecutive_failures}. "
                           f"Error rate: {dep.error_rate:.1%}.",
                    source="dependency_monitor",
                    triggered_at=now,
                ))

        return alerts

    def get_health_summary(self) -> dict[str, Any]:
        return {
            "total": len(self._dependencies),
            "healthy": self.healthy_count(),
            "degraded": self.degraded_count(),
            "critical_unhealthy": len(self.get_critical_unhealthy()),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
