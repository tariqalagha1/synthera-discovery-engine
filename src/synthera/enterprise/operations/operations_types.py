"""Operations Types — alert levels, incident models, circuit states, resilience types.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from uuid import uuid4


# ── Alert Levels ──

class AlertSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    EMERGENCY = "EMERGENCY"


class AlertCategory(str, Enum):
    PLATFORM_HEALTH = "PLATFORM_HEALTH"
    DEPENDENCY_FAILURE = "DEPENDENCY_FAILURE"
    CIRCUIT_OPEN = "CIRCUIT_OPEN"
    RECOVERY_FAILED = "RECOVERY_FAILED"
    ANOMALY_DETECTED = "ANOMALY_DETECTED"
    CAPACITY_WARNING = "CAPACITY_WARNING"
    TENANT_DEGRADATION = "TENANT_DEGRADATION"


# ── Circuit Breaker ──

class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 5
    recovery_timeout_seconds: int = 30
    half_open_max_requests: int = 3
    name: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout_seconds": self.recovery_timeout_seconds,
            "half_open_max_requests": self.half_open_max_requests,
        }


# ── Recovery ──

class RecoveryStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    EXHAUSTED = "EXHAUSTED"


@dataclass
class RecoveryAttempt:
    attempt_id: str = field(default_factory=lambda: str(uuid4()))
    attempt_number: int = 1
    status: RecoveryStatus = RecoveryStatus.PENDING
    strategy: str = ""
    started_at: str = ""
    completed_at: str = ""
    error: str = ""
    detail: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "attempt_id": self.attempt_id,
            "attempt_number": self.attempt_number,
            "status": self.status.value,
            "strategy": self.strategy,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "error": self.error,
            "detail": self.detail,
        }


@dataclass
class RecoveryPlan:
    plan_id: str = field(default_factory=lambda: str(uuid4()))
    target: str = ""
    strategies: list[str] = field(default_factory=list)
    max_attempts: int = 3
    backoff_seconds: int = 5
    attempts: list[RecoveryAttempt] = field(default_factory=list)
    final_status: RecoveryStatus = RecoveryStatus.PENDING

    def exhausted(self) -> bool:
        return len(self.attempts) >= self.max_attempts

    def all_failed(self) -> bool:
        return all(a.status == RecoveryStatus.FAILED for a in self.attempts)

    def to_dict(self) -> dict:
        return {
            "plan_id": self.plan_id,
            "target": self.target,
            "strategies": self.strategies,
            "max_attempts": self.max_attempts,
            "backoff_seconds": self.backoff_seconds,
            "attempts": [a.to_dict() for a in self.attempts],
            "final_status": self.final_status.value,
        }


# ── Platform Alert ──

@dataclass
class PlatformAlert:
    alert_id: str = field(default_factory=lambda: str(uuid4()))
    severity: AlertSeverity = AlertSeverity.INFO
    category: AlertCategory = AlertCategory.PLATFORM_HEALTH
    title: str = ""
    detail: str = ""
    source: str = ""
    triggered_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    acknowledged: bool = False
    resolved_at: str = ""
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "alert_id": self.alert_id,
            "severity": self.severity.value,
            "category": self.category.value,
            "title": self.title,
            "detail": self.detail,
            "source": self.source,
            "triggered_at": self.triggered_at,
            "acknowledged": self.acknowledged,
            "resolved_at": self.resolved_at,
        }


# ── Anomaly ──

class AnomalyType(str, Enum):
    USAGE_SPIKE = "USAGE_SPIKE"
    USAGE_DROP = "USAGE_DROP"
    ERROR_RATE_SPIKE = "ERROR_RATE_SPIKE"
    LATENCY_SPIKE = "LATENCY_SPIKE"
    UNUSUAL_PATTERN = "UNUSUAL_PATTERN"


@dataclass
class AnomalyResult:
    anomaly_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    anomaly_type: AnomalyType = AnomalyType.USAGE_SPIKE
    severity: AlertSeverity = AlertSeverity.WARNING
    current_value: float = 0.0
    expected_range: tuple[float, float] = (0.0, 0.0)
    deviation_pct: float = 0.0
    detected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "anomaly_id": self.anomaly_id,
            "tenant_id": self.tenant_id,
            "anomaly_type": self.anomaly_type.value,
            "severity": self.severity.value,
            "current_value": self.current_value,
            "expected_range": list(self.expected_range),
            "deviation_pct": self.deviation_pct,
            "detected_at": self.detected_at,
            "detail": self.detail,
        }


# ── Dependency Status ──

class DependencyStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"
    UNKNOWN = "UNKNOWN"


@dataclass
class DependencyHealth:
    dependency_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    status: DependencyStatus = DependencyStatus.UNKNOWN
    last_check_at: str = ""
    response_time_ms: float = 0.0
    error_rate: float = 0.0
    consecutive_failures: int = 0
    is_critical: bool = False
    circuit_state: CircuitState = CircuitState.CLOSED

    def to_dict(self) -> dict:
        return {
            "dependency_id": self.dependency_id,
            "name": self.name,
            "status": self.status.value,
            "last_check_at": self.last_check_at,
            "response_time_ms": self.response_time_ms,
            "error_rate": self.error_rate,
            "consecutive_failures": self.consecutive_failures,
            "is_critical": self.is_critical,
            "circuit_state": self.circuit_state.value,
        }


# ── Platform Health ──

@dataclass
class PlatformHealthSnapshot:
    snapshot_id: str = field(default_factory=lambda: str(uuid4()))
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    overall_status: str = "HEALTHY"
    tenant_count: int = 0
    active_workflow_count: int = 0
    workflow_success_rate: float = 100.0
    avg_response_time_ms: float = 0.0
    error_rate: float = 0.0
    circuit_breakers_open: int = 0
    dependencies_healthy: int = 0
    dependencies_degraded: int = 0
    active_alerts: int = 0
    active_anomalies: int = 0
    recovery_in_progress: int = 0
    recovery_failed: int = 0

    def to_dict(self) -> dict:
        return {
            "snapshot_id": self.snapshot_id,
            "generated_at": self.generated_at,
            "overall_status": self.overall_status,
            "tenant_count": self.tenant_count,
            "active_workflow_count": self.active_workflow_count,
            "workflow_success_rate": self.workflow_success_rate,
            "avg_response_time_ms": self.avg_response_time_ms,
            "error_rate": self.error_rate,
            "circuit_breakers_open": self.circuit_breakers_open,
            "dependencies_healthy": self.dependencies_healthy,
            "dependencies_degraded": self.dependencies_degraded,
            "active_alerts": self.active_alerts,
            "active_anomalies": self.active_anomalies,
            "recovery_in_progress": self.recovery_in_progress,
            "recovery_failed": self.recovery_failed,
        }
