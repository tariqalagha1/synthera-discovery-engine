"""Platform Operations — operational resilience at production scale.

Degradation detection, dependency health, circuit breakers,
recovery management, anomaly detection, operational dashboards.

Modules:
- operations_types: Alert levels, incident models, circuit states
- platform_watchdog: Degradation detection, platform-wide health
- dependency_monitor: External dependency health tracking
- circuit_breaker: Failure isolation, cascading failure prevention
- recovery_manager: Interruption recovery, retry policies
- anomaly_detector: Usage pattern anomaly detection
- operational_dashboard: Unified platform ops view
- operations_service: Orchestrator tying all ops together
"""

from .operations_types import (
    AlertSeverity, AlertCategory, CircuitState, CircuitBreakerConfig,
    RecoveryStatus, RecoveryAttempt, RecoveryPlan,
    PlatformAlert, AnomalyType, AnomalyResult,
    DependencyStatus, DependencyHealth, PlatformHealthSnapshot,
)
from .platform_watchdog import PlatformWatchdog
from .dependency_monitor import DependencyMonitor
from .circuit_breaker import (
    CircuitBreaker, CircuitBreakerRegistry, CircuitBreakerOpenError,
)
from .recovery_manager import RecoveryManager
from .anomaly_detector import AnomalyDetector
from .operational_dashboard import OperationalDashboard
from .operations_service import OperationsService

__all__ = [
    "AlertSeverity", "AlertCategory", "CircuitState", "CircuitBreakerConfig",
    "RecoveryStatus", "RecoveryAttempt", "RecoveryPlan",
    "PlatformAlert", "AnomalyType", "AnomalyResult",
    "DependencyStatus", "DependencyHealth", "PlatformHealthSnapshot",
    "PlatformWatchdog", "DependencyMonitor",
    "CircuitBreaker", "CircuitBreakerRegistry", "CircuitBreakerOpenError",
    "RecoveryManager", "AnomalyDetector",
    "OperationalDashboard", "OperationsService",
]
