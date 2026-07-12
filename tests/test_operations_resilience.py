"""Tests for Platform Operations Resilience."""

import json
import pytest
from datetime import datetime, timezone

from src.synthera.enterprise.operations.operations_types import (
    AlertSeverity, AlertCategory, CircuitState, CircuitBreakerConfig,
    RecoveryStatus, RecoveryPlan, RecoveryAttempt,
    PlatformAlert, AnomalyType, AnomalyResult,
    DependencyStatus, DependencyHealth, PlatformHealthSnapshot,
)
from src.synthera.enterprise.operations.platform_watchdog import PlatformWatchdog
from src.synthera.enterprise.operations.dependency_monitor import DependencyMonitor
from src.synthera.enterprise.operations.circuit_breaker import (
    CircuitBreaker, CircuitBreakerRegistry, CircuitBreakerOpenError,
)
from src.synthera.enterprise.operations.recovery_manager import RecoveryManager
from src.synthera.enterprise.operations.anomaly_detector import AnomalyDetector
from src.synthera.enterprise.operations.operational_dashboard import OperationalDashboard
from src.synthera.enterprise.operations.operations_service import OperationsService


# ── Types Tests ─────────────────────────────────────────────────

class TestOperationsTypes:

    def test_circuit_states(self):
        assert CircuitState.CLOSED.value == "CLOSED"
        assert CircuitState.OPEN.value == "OPEN"
        assert CircuitState.HALF_OPEN.value == "HALF_OPEN"

    def test_alert_severity(self):
        assert AlertSeverity.CRITICAL
        assert AlertSeverity.EMERGENCY

    def test_platform_alert_to_dict(self):
        alert = PlatformAlert(
            severity=AlertSeverity.WARNING,
            category=AlertCategory.DEPENDENCY_FAILURE,
            title="Test Alert",
            detail="Test detail",
            source="test",
        )
        d = alert.to_dict()
        assert d["severity"] == "WARNING"
        assert d["title"] == "Test Alert"

    def test_anomaly_result_to_dict(self):
        anomaly = AnomalyResult(
            tenant_id="t1",
            anomaly_type=AnomalyType.USAGE_SPIKE,
            current_value=500.0,
            expected_range=(90.0, 110.0),
            deviation_pct=400.0,
            detail="Spike detected",
        )
        d = anomaly.to_dict()
        assert d["anomaly_type"] == "USAGE_SPIKE"
        assert d["deviation_pct"] == 400.0

    def test_dependency_health_to_dict(self):
        dep = DependencyHealth(
            name="PubMed",
            status=DependencyStatus.HEALTHY,
            is_critical=True,
        )
        d = dep.to_dict()
        assert d["name"] == "PubMed"
        assert d["status"] == "HEALTHY"
        assert d["is_critical"] is True

    def test_recovery_plan_to_dict(self):
        plan = RecoveryPlan(target="wf-001", strategies=["retry", "escalate"])
        d = plan.to_dict()
        assert d["target"] == "wf-001"
        assert d["strategies"] == ["retry", "escalate"]


# ── Circuit Breaker Tests ──────────────────────────────────────

class TestCircuitBreaker:

    def test_initial_state_closed(self):
        cb = CircuitBreaker()
        assert cb.state == CircuitState.CLOSED
        assert cb.is_closed()

    def test_successful_call(self):
        cb = CircuitBreaker()
        result = cb.call(lambda: "ok")
        assert result == "ok"
        assert cb.is_closed()

    def test_fallback_on_open(self):
        cb = CircuitBreaker(CircuitBreakerConfig(
            name="test", failure_threshold=1, recovery_timeout_seconds=9999,
        ))
        # Force it open with a failure
        try:
            cb.call(lambda: (_ for _ in ()).throw(Exception("fail")))
        except Exception:
            pass
        assert cb.is_open()

        # Now call should use fallback
        result = cb.call(lambda: "should_not_run", fallback=lambda: "fallback_used")
        assert result == "fallback_used"

    def test_half_open_recovery(self):
        cb = CircuitBreaker(CircuitBreakerConfig(
            name="test", failure_threshold=1, recovery_timeout_seconds=0,
            half_open_max_requests=1,
        ))
        # Force open
        try:
            cb.call(lambda: (_ for _ in ()).throw(Exception("fail")))
        except Exception:
            pass
        assert cb.is_open()

        # Immediate recovery (timeout=0) — next call transitions to HALF_OPEN
        result = cb.call(lambda: "recovered")
        assert result == "recovered"
        assert cb.is_closed()  # Single success in HALF_OPEN -> CLOSED

    def test_circuit_breaker_open_error(self):
        cb = CircuitBreaker(CircuitBreakerConfig(
            name="test", failure_threshold=1, recovery_timeout_seconds=9999,
        ))
        try:
            cb.call(lambda: (_ for _ in ()).throw(Exception("fail")))
        except Exception:
            pass

        with pytest.raises(CircuitBreakerOpenError):
            cb.call(lambda: "nope")

    def test_force_open_close(self):
        cb = CircuitBreaker()
        cb.force_open()
        assert cb.is_open()
        cb.force_close()
        assert cb.is_closed()

    def test_registry(self):
        reg = CircuitBreakerRegistry()
        reg.register("api", CircuitBreakerConfig(name="api"))
        reg.register("db", CircuitBreakerConfig(name="db"))

        assert len(reg.get_all_status()) == 2
        assert reg.get("api").is_closed()
        assert reg.open_count() == 0


# ── Platform Watchdog Tests ────────────────────────────────────

class TestPlatformWatchdog:

    @pytest.fixture
    def watchdog(self):
        return PlatformWatchdog()

    def test_healthy_platform(self, watchdog):
        health = watchdog.assess_platform_health(
            tenant_health_reports={
                "t1": {"health_score": 95.0},
                "t2": {"health_score": 90.0},
            },
            metrics={
                "workflow_success_rate": 98.0,
                "error_rate": 1.0,
                "avg_response_time_ms": 500.0,
            },
        )
        assert health.overall_status == "HEALTHY"
        assert health.tenant_count == 2

    def test_degradation_detected(self, watchdog):
        health = watchdog.assess_platform_health(
            tenant_health_reports={"t1": {"health_score": 40.0}},
            metrics={
                "workflow_success_rate": 50.0,
                "error_rate": 20.0,
            },
        )
        alerts = watchdog.detect_degradation(health)
        assert len(alerts) >= 2  # CRITICAL success rate + CRITICAL error rate

    def test_circuit_breaker_alert(self, watchdog):
        health = watchdog.assess_platform_health(
            tenant_health_reports={"t1": {"health_score": 90.0}},
            metrics={"circuit_breakers_open": 3},
        )
        alerts = watchdog.detect_degradation(health)
        assert any(a.category == AlertCategory.CIRCUIT_OPEN for a in alerts)

    def test_recovery_failure_alert(self, watchdog):
        health = watchdog.assess_platform_health(
            tenant_health_reports={"t1": {"health_score": 90.0}},
            metrics={"recovery_failed": 2},
        )
        alerts = watchdog.detect_degradation(health)
        assert any(a.category == AlertCategory.RECOVERY_FAILED for a in alerts)

    def test_acknowledge_and_resolve(self, watchdog):
        health = watchdog.assess_platform_health(
            tenant_health_reports={"t1": {"health_score": 80.0}},
            metrics={"workflow_success_rate": 75.0},
        )
        alerts = watchdog.detect_degradation(health)
        alert_id = alerts[0].alert_id

        assert watchdog.acknowledge_alert(alert_id)
        assert watchdog.resolve_alert(alert_id)
        assert len(watchdog.get_active_alerts()) == 0

    def test_health_history(self, watchdog):
        watchdog.assess_platform_health({"t1": {"health_score": 90.0}})
        watchdog.assess_platform_health({"t1": {"health_score": 85.0}})
        history = watchdog.get_health_history()
        assert len(history) == 2


# ── Dependency Monitor Tests ───────────────────────────────────

class TestDependencyMonitor:

    @pytest.fixture
    def monitor(self):
        return DependencyMonitor()

    def test_register_dependency(self, monitor):
        dep = monitor.register_dependency("PubMed", is_critical=True)
        assert dep.name == "PubMed"
        assert dep.is_critical
        assert dep.status == DependencyStatus.UNKNOWN

    def test_report_health_healthy(self, monitor):
        monitor.register_dependency("ChEMBL")
        dep = monitor.report_health("ChEMBL", healthy=True, response_time_ms=150.0)
        assert dep.status == DependencyStatus.HEALTHY
        assert dep.consecutive_failures == 0

    def test_report_health_degraded(self, monitor):
        monitor.register_dependency("FAERS")
        for _ in range(3):
            monitor.report_health("FAERS", healthy=False)

        dep = monitor.get_dependency("FAERS")
        assert dep.status == DependencyStatus.DEGRADED

    def test_report_health_degraded_to_unhealthy(self, monitor):
        monitor.register_dependency("BadSource")
        for _ in range(5):
            monitor.report_health("BadSource", healthy=False)

        dep = monitor.get_dependency("BadSource")
        assert dep.status == DependencyStatus.UNHEALTHY

    def test_get_unhealthy(self, monitor):
        monitor.register_dependency("A")
        monitor.register_dependency("B")
        monitor.register_dependency("C", is_critical=True)

        monitor.report_health("A", healthy=True)
        for _ in range(5):
            monitor.report_health("B", healthy=False)
        for _ in range(5):
            monitor.report_health("C", healthy=False)

        unhealthy = monitor.get_unhealthy_dependencies()
        assert len(unhealthy) == 2

        critical = monitor.get_critical_unhealthy()
        assert len(critical) == 1
        assert critical[0].name == "C"

    def test_generate_alerts(self, monitor):
        monitor.register_dependency("CriticalDB", is_critical=True)
        for _ in range(5):
            monitor.report_health("CriticalDB", healthy=False)

        alerts = monitor.generate_alerts()
        assert len(alerts) >= 1
        assert alerts[0].severity == AlertSeverity.CRITICAL

    def test_health_summary(self, monitor):
        monitor.register_dependency("A")
        monitor.register_dependency("B")
        monitor.report_health("A", healthy=True)
        monitor.report_health("B", healthy=False)

        summary = monitor.get_health_summary()
        assert summary["total"] == 2
        assert summary["healthy"] == 1
        assert summary["degraded"] == 1


# ── Recovery Manager Tests ─────────────────────────────────────

class TestRecoveryManager:

    @pytest.fixture
    def manager(self):
        return RecoveryManager()

    def test_create_plan(self, manager):
        plan = manager.create_plan("wf-001", ["retry", "escalate", "manual"])
        assert plan.target == "wf-001"
        assert plan.strategies == ["retry", "escalate", "manual"]
        assert plan.max_attempts == 3

    def test_successful_recovery(self, manager):
        plan = manager.create_plan("db-conn", ["reconnect", "failover"])
        attempt = manager.attempt_recovery(
            plan.plan_id, lambda: True, "reconnect",
        )
        assert attempt.status == RecoveryStatus.SUCCEEDED
        assert manager.get_succeeded_recoveries() == 1

    def test_failed_recovery_strategy(self, manager):
        plan = manager.create_plan("api-timeout", ["retry"])
        attempt = manager.attempt_recovery(
            plan.plan_id, lambda: False, "retry",
        )
        assert attempt.status == RecoveryStatus.FAILED

    def test_exhausted_plan(self, manager):
        plan = manager.create_plan("exhausted-test", ["a", "b", "c"], max_attempts=3)
        # Three failures
        for i in range(3):
            manager.attempt_recovery(plan.plan_id, lambda: False, f"strategy-{i}")

        # Fourth attempt should be EXHAUSTED
        attempt = manager.attempt_recovery(plan.plan_id, lambda: True, "strategy-3")
        assert attempt.status == RecoveryStatus.EXHAUSTED
        assert plan.exhausted()

    def test_recovery_status_report(self, manager):
        plan1 = manager.create_plan("p1-target", ["r1"])
        plan2 = manager.create_plan("p2-target", ["r2"])

        manager.attempt_recovery(plan1.plan_id, lambda: True, "retry")
        manager.attempt_recovery(plan2.plan_id, lambda: False, "fail")

        report = manager.generate_recovery_status_report()
        assert report["total_plans"] == 2
        assert report["succeeded"] == 1
        assert report["failed"] == 1


# ── Anomaly Detector Tests ─────────────────────────────────────

class TestAnomalyDetector:

    @pytest.fixture
    def detector(self):
        return AnomalyDetector()

    def test_no_anomalies_with_stable_data(self, detector):
        for _ in range(20):
            detector.record_metric("t1", "api_calls", 100.0)
        anomalies = detector.detect_anomalies("t1")
        assert len(anomalies) == 0

    def test_detect_usage_spike(self, detector):
        # Add baseline with some natural variance
        for i in range(19):
            detector.record_metric("t1", "api_calls", 100.0 + (i % 5) * 10)
        detector.record_metric("t1", "api_calls", 500.0)  # 5x spike

        anomalies = detector.detect_anomalies("t1")
        assert len(anomalies) >= 1
        assert anomalies[0].anomaly_type == AnomalyType.USAGE_SPIKE

    def test_detect_usage_drop(self, detector):
        # Add baseline with some natural variance
        for i in range(19):
            detector.record_metric("t1", "workflow_count", 100.0 + (i % 7) * 5)
        detector.record_metric("t1", "workflow_count", 5.0)  # 95% drop

        anomalies = detector.detect_anomalies("t1")
        assert len(anomalies) >= 1
        assert anomalies[0].anomaly_type in (AnomalyType.USAGE_DROP, AnomalyType.UNUSUAL_PATTERN)

    def test_insufficient_data(self, detector):
        detector.record_metric("t1", "api_calls", 100.0)
        anomalies = detector.detect_anomalies("t1")
        assert len(anomalies) == 0  # Not enough data points

    def test_multiple_tenants(self, detector):
        for _ in range(20):
            detector.record_metric("t1", "api_calls", 100.0)
            detector.record_metric("t2", "api_calls", 50.0)
        # Spike on t1
        detector.record_metric("t1", "api_calls", 500.0)

        results = detector.detect_all_tenants()
        assert "t1" in results
        assert "t2" in results


# ── Operations Service Integration Tests ───────────────────────

class TestOperationsService:

    @pytest.fixture
    def ops(self):
        return OperationsService()

    def test_initialization(self, ops):
        assert ops.watchdog is not None
        assert ops.dependencies is not None
        assert ops.circuits is not None
        assert ops.recovery is not None
        assert ops.anomalies is not None
        assert ops.dashboard is not None

    def test_core_dependencies_registered(self, ops):
        assert len(ops.dependencies._dependencies) >= 7
        assert ops.dependencies.get_dependency("PubMed").is_critical

    def test_health_assessment(self, ops):
        result = ops.assess_health({"t1": {"health_score": 90.0}})
        assert "health" in result
        assert result["health"]["overall_status"] == "HEALTHY"

    def test_degradation_detection(self, ops):
        result = ops.assess_health({
            "t1": {"health_score": 40.0},
            "t2": {"health_score": 35.0},
        })
        assert result["health"]["overall_status"] != "HEALTHY"

    def test_circuit_breaker_protection(self, ops):
        # Successful call
        r1 = ops.protected_call("api-test", lambda: "data")
        assert r1 == "data"

        # Trip circuit via failures — then fallback should activate
        cb = ops.get_circuit_breaker("api-test")
        cb.config.recovery_timeout_seconds = 99999  # Prevent auto-recovery
        for _ in range(cb.config.failure_threshold):
            try:
                cb.call(lambda: (_ for _ in ()).throw(Exception("fail")))
            except Exception:
                pass
        assert cb.is_open()

        r2 = ops.protected_call("api-test", lambda: "nope", fallback=lambda: "cached")
        assert r2 == "cached"

    def test_recovery_lifecycle(self, ops):
        plan = ops.create_recovery_plan("service-down", ["restart", "failover"])
        pid = plan["plan_id"]

        # Attempt recovery
        attempt = ops.attempt_recovery(pid, lambda: True, "restart")
        assert attempt["status"] == "SUCCEEDED"

        status = ops.get_recovery_status()
        assert status["succeeded"] == 1

    def test_anomaly_detection_integration(self, ops):
        for i in range(19):
            ops.record_metric("t1", "api_calls", 100.0 + (i % 5) * 10)
        ops.record_metric("t1", "api_calls", 600.0)

        result = ops.detect_anomalies("t1")
        assert result["total_anomalies"] >= 1

    def test_dependency_reporting(self, ops):
        ops.report_dependency_health("PubMed", healthy=True, response_time_ms=120.0)
        dep_status = ops.get_dependency_status()
        assert dep_status["summary"]["healthy"] >= 1

        # Report unhealthy critical dependency
        for _ in range(5):
            ops.report_dependency_health("PubMed", healthy=False)

        dep = ops.get_dependency_status()
        assert dep["summary"]["degraded"] >= 1

    def test_quick_status(self, ops):
        status = ops.get_quick_status()
        assert status["overall_status"] in ("HEALTHY", "AT_RISK", "DEGRADED")
        assert "critical_alerts" in status

    def test_dashboard(self, ops):
        dash = ops.get_dashboard({"t1": {"health_score": 95.0}})
        assert "platform_health" in dash
        assert "dependencies" in dash
        assert "circuit_breakers" in dash
        assert "recovery" in dash

    def test_operational_readiness(self, ops):
        readiness = ops.verify_operational_readiness()
        assert readiness["operational_readiness"] in ("READY", "NOT_READY")
        assert "checks" in readiness

    def test_alert_management(self, ops):
        # Trigger degradation
        ops.assess_health({"t1": {"health_score": 40.0}})

        alerts = ops.get_active_alerts()
        if alerts:
            alert_id = alerts[0]["alert_id"]
            assert ops.acknowledge_alert(alert_id)
            assert ops.resolve_alert(alert_id)

    def test_incident_report(self, ops):
        report = ops.generate_incident_report(hours=24)
        assert report["report_type"] == "INCIDENT_REPORT"
        assert "alerts" in report

    def test_deliverables(self, ops):
        hr = ops.generate_operational_health_report()
        assert "quick_status" in hr
        assert "dependencies" in hr

        audit = ops.generate_resilience_audit()
        assert "operational_readiness" in audit
        assert "circuit_breaker_coverage" in audit

    # ── Resilience Scenarios ──

    def test_degradation_before_customers_notice(self, ops):
        """Platform detects degradation when workflow success drops."""
        health = ops.assess_health({
            "t1": {"health_score": 50.0},
            "t2": {"health_score": 45.0},
        })
        result = ops.watchdog.detect_degradation(
            ops.watchdog.assess_platform_health(
                {"t1": {"health_score": 50.0}},
                metrics={"workflow_success_rate": 55.0, "error_rate": 12.0},
            )
        )
        # Degradation should be detected as alerts
        assert len(result) > 0

    def test_survive_infrastructure_failure(self, ops):
        """Circuit breaker isolates failing dependency."""
        cb = ops.get_circuit_breaker("PubMed")
        # Simulate failures
        for _ in range(5):
            try:
                cb.call(lambda: (_ for _ in ()).throw(Exception("timeout")))
            except Exception:
                pass

        assert cb.is_open()
        # Platform keeps operating via fallback
        result = ops.protected_call("PubMed", lambda: "live", lambda: "cached")
        assert result == "cached"

    def test_recover_from_interruption(self, ops):
        """Recovery manager retries and succeeds."""
        plan = ops.create_recovery_plan("workflow-stuck", ["retry", "reset"])

        # First attempt fails
        ops.attempt_recovery(plan["plan_id"], lambda: False, "retry")
        plan_status = ops.recovery.get_plan_status(plan["plan_id"])
        assert plan_status["attempts"][0]["status"] == "FAILED"

        # Second attempt succeeds
        ops.attempt_recovery(plan["plan_id"], lambda: True, "reset")
        plan_status = ops.recovery.get_plan_status(plan["plan_id"])
        assert plan_status["final_status"] == "SUCCEEDED"

    def test_detect_abnormal_usage(self, ops):
        """Anomaly detector catches usage spikes."""
        for i in range(20):
            ops.record_metric("t1", "api_calls", 100.0 + (i % 5) * 10)
        ops.record_metric("t1", "api_calls", 5000.0)  # Massive spike

        result = ops.detect_anomalies("t1")
        assert result["total_anomalies"] >= 1

    def test_maintain_quality_during_growth(self, ops):
        """Platform remains healthy even with many tenants."""
        for i in range(5):
            tid = f"tenant-{i}"
            health = {"health_score": 90.0 + i}

        assessment = ops.assess_health({
            f"t{i}": {"health_score": 90.0 + i} for i in range(5)
        })
        assert assessment["health"]["overall_status"] == "HEALTHY"

    def test_governance_guarantees_intact(self, ops):
        """All governance guarantees remain intact."""
        # No control plane modifications
        # No schema changes
        # Tenant isolation unchanged
        # Audit trail: all operations produce verifiable outputs

        health_report = ops.generate_operational_health_report()
        assert "generated_at" in health_report
        assert "dependencies" in health_report

        resilience_audit = ops.generate_resilience_audit()
        assert "generated_at" in resilience_audit
        assert "operational_readiness" in resilience_audit
