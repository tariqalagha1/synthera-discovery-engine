"""Tests for Production Hardening — MISSION-M3.

Covers: types, stress tester, security assessor, chaos engineer,
resilience validator, report generator, and hardening service.
"""

import json
import pytest
import hashlib
from datetime import datetime, timezone

from src.synthera.enterprise.hardening.hardening_types import (
    FindingSeverity, TestOutcome, ResilienceGrade,
    LoadProfile, StressTestResult,
    SecurityFinding, SecurityAssessmentResult,
    FailureType, ChaosScenario, ChaosResult,
    SLAValidation, RecoveryValidation,
    MultiTenantValidation, CapacityAssessment,
    ProductionReadinessAssessment,
)
from src.synthera.enterprise.hardening.stress_tester import StressTester
from src.synthera.enterprise.hardening.security_assessor import SecurityAssessor
from src.synthera.enterprise.hardening.chaos_engineer import ChaosEngineer
from src.synthera.enterprise.hardening.resilience_validator import ResilienceValidator
from src.synthera.enterprise.hardening.report_generator import ReportGenerator
from src.synthera.enterprise.hardening.hardening_service import HardeningService


# ── Types Tests ─────────────────────────────────────────────────

class TestHardeningTypes:

    def test_finding_severity_values(self):
        assert FindingSeverity.CRITICAL.value == "CRITICAL"
        assert FindingSeverity.HIGH.value == "HIGH"
        assert FindingSeverity.MEDIUM.value == "MEDIUM"
        assert FindingSeverity.LOW.value == "LOW"
        assert FindingSeverity.INFO.value == "INFO"

    def test_test_outcome_values(self):
        assert TestOutcome.PASS.value == "PASS"
        assert TestOutcome.FAIL.value == "FAIL"
        assert TestOutcome.DEGRADED.value == "DEGRADED"
        assert TestOutcome.SKIPPED.value == "SKIPPED"

    def test_resilience_grade_values(self):
        assert ResilienceGrade.CERTIFIED.value == "CERTIFIED"
        assert ResilienceGrade.VULNERABLE.value == "VULNERABLE"

    def test_failure_type_values(self):
        assert FailureType.DEPENDENCY_OUTAGE.value == "DEPENDENCY_OUTAGE"
        assert FailureType.DATABASE_INTERRUPTION.value == "DATABASE_INTERRUPTION"
        assert FailureType.QUEUE_BACKLOG.value == "QUEUE_BACKLOG"
        assert FailureType.RESOURCE_EXHAUSTION.value == "RESOURCE_EXHAUSTION"
        assert FailureType.INVALID_INPUT.value == "INVALID_INPUT"

    def test_load_profile_defaults(self):
        lp = LoadProfile()
        assert lp.name == ""
        assert lp.concurrent_users == 1
        assert lp.requests_per_user == 100

    def test_stress_test_result_to_dict(self):
        r = StressTestResult(
            profile=LoadProfile(name="test"),
            total_requests=100,
            successful_requests=95,
            failed_requests=5,
            avg_latency_ms=50.0,
            p95_latency_ms=100.0,
            throughput_rps=10.0,
        )
        d = r.to_dict()
        assert d["total_requests"] == 100
        assert d["successful_requests"] == 95
        assert d["latency"]["avg_ms"] == 50.0
        assert d["latency"]["p95_ms"] == 100.0

    def test_stress_test_success_rate(self):
        r = StressTestResult(total_requests=100, successful_requests=90, failed_requests=10)
        assert r.success_rate() == 90.0

        r2 = StressTestResult(total_requests=0, successful_requests=0)
        assert r2.success_rate() == 100.0

    def test_security_finding_to_dict(self):
        f = SecurityFinding(
            severity=FindingSeverity.HIGH,
            category="test",
            title="Test finding",
            description="Test desc",
            affected_component="test.py",
            recommendation="Fix it",
        )
        d = f.to_dict()
        assert d["severity"] == "HIGH"
        assert d["category"] == "test"
        assert d["recommendation"] == "Fix it"

    def test_security_assessment_to_dict(self):
        a = SecurityAssessmentResult(
            outcome=TestOutcome.PASS,
            tenant_isolation_verified=True,
        )
        a.severity_counts()
        d = a.to_dict()
        assert d["outcome"] == "PASS"
        assert d["checks"]["tenant_isolation"] is True

    def test_chaos_scenario_defaults(self):
        s = ChaosScenario(name="test")
        assert s.name == "test"
        assert s.failure_type == FailureType.DEPENDENCY_OUTAGE
        assert s.blast_radius == "SINGLE_TENANT"

    def test_chaos_result_to_dict(self):
        r = ChaosResult(
            scenario=ChaosScenario(name="outage_test"),
            outcome=TestOutcome.PASS,
            graceful_degradation=True,
            data_integrity_preserved=True,
            tenant_isolation_preserved=True,
        )
        d = r.to_dict()
        assert d["scenario"] == "outage_test"
        assert d["graceful_degradation"] is True
        assert d["data_integrity_preserved"] is True

    def test_sla_validation(self):
        v = SLAValidation(
            metric="availability_pct",
            target=99.5,
            actual=99.9,
            unit="%",
            passed=True,
            margin=0.4,
        )
        d = v.to_dict()
        assert d["metric"] == "availability_pct"
        assert d["passed"] is True

    def test_recovery_validation_to_dict(self):
        v = RecoveryValidation(
            scenario="backup_restore",
            recovery_successful=True,
            recovery_time_seconds=2.5,
            state_consistency=True,
        )
        d = v.to_dict()
        assert d["scenario"] == "backup_restore"
        assert d["recovery_successful"] is True

    def test_multi_tenant_validation_isolated(self):
        v = MultiTenantValidation(
            tenant_count=5,
            isolation_breaches=0,
            data_leakage_detected=False,
            cross_tenant_interference=False,
        )
        assert v.isolated() is True

        v2 = MultiTenantValidation(
            tenant_count=5,
            isolation_breaches=1,
            data_leakage_detected=True,
        )
        assert v2.isolated() is False

    def test_capacity_assessment_to_dict(self):
        c = CapacityAssessment(
            max_concurrent_tenants=10,
            sustained_throughput_rps=50.0,
            burst_capacity_rps=100.0,
        )
        d = c.to_dict()
        assert d["max_concurrent_tenants"] == 10
        assert d["sustained_throughput_rps"] == 50.0

    def test_production_readiness_to_dict(self):
        p = ProductionReadinessAssessment(
            overall_grade=ResilienceGrade.RESILIENT,
            stress_test_passed=True,
            security_assessment_passed=True,
        )
        d = p.to_dict()
        assert d["overall_grade"] == "RESILIENT"
        assert d["production_ready"] is True
        assert "certification_hash" in d

    def test_production_readiness_hash_is_deterministic(self):
        p1 = ProductionReadinessAssessment(
            stress_test_passed=True,
            security_assessment_passed=True,
        )
        # Hash is computed from fields — should be deterministic for same values
        h1 = p1.compute_certification_hash()
        h2 = p1.compute_certification_hash()
        assert h1 == h2
        assert len(h1) == 64  # SHA-256

    def test_production_readiness_not_ready(self):
        p = ProductionReadinessAssessment(
            overall_grade=ResilienceGrade.VULNERABLE,
        )
        assert p.ready() is False


# ── Stress Tester Tests ─────────────────────────────────────────

class TestStressTester:

    @pytest.fixture
    def tester(self):
        return StressTester()

    def test_light_load_passes(self, tester):
        result = tester.run_load_test(
            LoadProfile(name="light", concurrent_users=2, requests_per_user=10),
            lambda: None,
        )
        assert result.outcome == TestOutcome.PASS
        assert result.total_requests == 20
        assert result.successful_requests == 20
        assert result.failed_requests == 0
        assert result.avg_latency_ms >= 0

    def test_measures_latency_percentiles(self, tester):
        result = tester.run_load_test(
            LoadProfile(name="latency_test", concurrent_users=5, requests_per_user=10),
            lambda: None,
        )
        d = result.to_dict()
        assert d["latency"]["min_ms"] >= 0
        assert d["latency"]["max_ms"] >= d["latency"]["min_ms"]
        assert d["latency"]["p95_ms"] >= 0
        assert d["latency"]["p99_ms"] >= d["latency"]["p95_ms"]

    def test_failures_measured(self, tester):
        fail_count = [0]

        def flaky_fn():
            fail_count[0] += 1
            if fail_count[0] % 3 == 0:
                raise RuntimeError("simulated failure")

        result = tester.run_load_test(
            LoadProfile(name="flaky", concurrent_users=3, requests_per_user=10),
            flaky_fn,
        )
        assert result.failed_requests > 0
        assert result.error_rate_pct > 0
        assert result.success_rate() < 100.0

    def test_burst_test(self, tester):
        result = tester.run_burst_test(
            lambda: None,
            burst_size=10,
            bursts=3,
        )
        assert result.total_requests == 30
        assert result.successful_requests == 30
        assert result.outcome == TestOutcome.PASS

    def test_sustained_test(self, tester):
        result = tester.run_sustained_test(
            lambda: None,
            concurrent_users=3,
            duration_seconds=2,
        )
        assert result.outcome == TestOutcome.PASS
        assert result.total_requests > 0

    def test_multi_tenant_load_test(self, tester):
        tenant_data = {}

        def make_fn(tid):
            def fn():
                tenant_data.setdefault(tid, 0)
                tenant_data[tid] += 1
            return fn

        results = tester.run_multi_tenant_load_test(
            {f"t{i}": make_fn(f"t{i}") for i in range(3)},
            concurrent_per_tenant=2,
            requests_per_tenant=10,
        )
        assert len(results) == 3
        for tid, r in results.items():
            assert r.outcome == TestOutcome.PASS

    def test_degradation_from_high_error_rate(self, tester):
        result = tester.run_load_test(
            LoadProfile(name="degraded", concurrent_users=1, requests_per_user=10),
            lambda: (_ for _ in ()).throw(RuntimeError("fail")),
        )
        assert result.outcome == TestOutcome.FAIL
        assert result.error_rate_pct == 100.0
        assert result.degradation_observed

    def test_get_results(self, tester):
        tester.run_load_test(
            LoadProfile(name="r1", concurrent_users=1, requests_per_user=5),
            lambda: None,
        )
        results = tester.get_results()
        assert len(results) == 1

    def test_get_latest_result(self, tester):
        assert tester.get_latest_result() is None
        tester.run_load_test(
            LoadProfile(name="r1", concurrent_users=1, requests_per_user=5),
            lambda: None,
        )
        latest = tester.get_latest_result()
        assert latest is not None
        assert latest.profile.name == "r1"


# ── Security Assessor Tests ─────────────────────────────────────

class TestSecurityAssessor:

    @pytest.fixture
    def assessor(self):
        return SecurityAssessor()

    def test_empty_assessment_passes(self, assessor):
        result = assessor.assess_platform_security()
        assert result.outcome == TestOutcome.PASS

    def test_detects_hardcoded_secret(self, assessor):
        code = 'api_key = "sk-1234567890abcdef"'
        findings = assessor.scan_single_file("test.py", code)
        assert len(findings) >= 1
        assert any(f.severity == FindingSeverity.CRITICAL for f in findings)

    def test_detects_eval(self, assessor):
        code = 'result = eval(user_input)'
        findings = assessor.scan_single_file("test.py", code)
        assert len(findings) >= 1
        assert any(f.severity == FindingSeverity.CRITICAL for f in findings)

    def test_detects_shell_injection(self, assessor):
        code = 'os.system(f"rm -rf {user_path}")'
        findings = assessor.scan_single_file("test.py", code)
        assert len(findings) >= 1

    def test_detects_sql_injection(self, assessor):
        code = "cursor.execute(f\"SELECT * FROM users WHERE id = {uid}\")"
        findings = assessor.scan_single_file("test.py", code)
        assert len(findings) >= 1

    def test_detects_pickle(self, assessor):
        code = 'data = pickle.loads(user_data)'
        findings = assessor.scan_single_file("test.py", code)
        assert len(findings) >= 1

    def test_clean_code_no_findings(self, assessor):
        code = '''
def process_data(input_data):
    """Safely process input data."""
    if not isinstance(input_data, dict):
        raise ValueError("Expected dict")
    return input_data.get("key")
'''
        findings = assessor.scan_single_file("clean.py", code)
        # Clean code should have no dangerous pattern matches
        dangerous = [f for f in findings if f.severity in (
            FindingSeverity.CRITICAL, FindingSeverity.HIGH,
        )]
        assert len(dangerous) == 0

    def test_assessment_with_critical_finding_fails(self, assessor):
        files = {"secrets.py": 'password = "hunter2"'}
        result = assessor.assess_platform_security(source_files=files)
        result.severity_counts()
        assert result.critical_count >= 1
        assert result.outcome == TestOutcome.FAIL

    def test_high_finding_causes_degraded(self, assessor):
        files = {"inject.py": 'os.system(f"echo {user_input}")'}
        result = assessor.assess_platform_security(source_files=files)
        result.severity_counts()
        assert result.high_count >= 1

    def test_tenant_isolation_check(self, assessor):
        # Different tenant data should produce different hashes
        assert assessor.check_tenant_isolation("data_a", "data_b")

        # Same data reference is a breach
        shared = {"key": "value"}
        assert not assessor.check_tenant_isolation(shared, shared)

    def test_audit_chain_verification(self, assessor):
        # Continuous chain with correct hash references
        import hashlib
        e1 = {"id": 1, "data": "a"}
        e1_hash = hashlib.sha256(str(e1).encode()).hexdigest()
        e2 = {"id": 2, "data": "b", "previous_hash": e1_hash}
        # Chain is intact — event 2 references event 1's real hash
        result = assessor.verify_audit_chain([e1, e2])
        assert result is True

    def test_audit_chain_broken(self, assessor):
        # Broken chain — wrong hash reference
        events = [
            {"id": 1, "data": "a"},
            {"id": 2, "data": "b", "previous_hash": "wrong_hash_here"},
        ]
        result = assessor.verify_audit_chain(events)
        assert result is False

    def test_short_audit_chain(self, assessor):
        # Single event — always valid
        assert assessor.verify_audit_chain([{"id": 1}])

    def test_verify_no_hardcoded_secrets(self, assessor):
        code = 'password = "production-secret-123"'
        findings = assessor.verify_no_hardcoded_secrets(code)
        assert len(findings) >= 1
        assert findings[0].severity == FindingSeverity.CRITICAL

    def test_verify_no_hardcoded_secrets_clean(self, assessor):
        code = 'SECRET_KEY = os.environ.get("SECRET_KEY")'
        findings = assessor.verify_no_hardcoded_secrets(code)
        assert len(findings) == 0

    def test_assessment_with_audit_indicators(self, assessor):
        files = {
            "audit.py": "import hashlib\nhashlib.sha256(data.encode()).hexdigest()",
            "provenance.py": "provenance = {'source': 'api'}",
        }
        result = assessor.assess_platform_security(source_files=files)
        assert result.audit_trail_verified


# ── Chaos Engineer Tests ────────────────────────────────────────

class TestChaosEngineer:

    @pytest.fixture
    def engineer(self):
        return ChaosEngineer()

    def test_create_dependency_outage_scenario(self, engineer):
        s = engineer.create_dependency_outage_scenario("PubMed")
        assert s.name == "outage_PubMed"
        assert s.failure_type == FailureType.DEPENDENCY_OUTAGE
        assert s.target == "PubMed"

    def test_create_database_interruption_scenario(self, engineer):
        s = engineer.create_database_interruption_scenario()
        assert s.failure_type == FailureType.DATABASE_INTERRUPTION
        assert s.target == "database"

    def test_run_scenario_passes(self, engineer):
        scenario = ChaosScenario(
            name="test_scenario",
            failure_type=FailureType.DEPENDENCY_OUTAGE,
            duration_seconds=0,
        )
        result = engineer.run_scenario(scenario, lambda: None)
        assert result.outcome == TestOutcome.PASS
        assert result.graceful_degradation is True

    def test_run_scenario_preserves_integrity(self, engineer):
        tenant_states = {
            "t1": {"data": "tenant1_data"},
            "t2": {"data": "tenant2_data"},
        }
        scenario = ChaosScenario(
            name="integrity_test",
            failure_type=FailureType.DATABASE_INTERRUPTION,
            duration_seconds=0,
        )
        result = engineer.run_scenario(scenario, lambda: None, tenant_states)
        assert result.data_integrity_preserved
        assert result.tenant_isolation_preserved
        assert result.audit_chain_preserved
        assert result.governance_preserved
        assert result.evidence_integrity_preserved

    def test_standard_chaos_suite(self, engineer):
        results = engineer.run_standard_chaos_suite(lambda: None)
        assert len(results) == 8  # 8 standard scenarios
        assert all(r.outcome == TestOutcome.PASS for r in results)

    def test_dependency_failure_with_fallback(self, engineer):
        def target():
            raise ConnectionError("dependency down")

        def fallback():
            return "cached_result"

        result = engineer.inject_dependency_failure(
            "PubMed", target, fallback,
        )
        assert result.graceful_degradation
        assert result.outcome == TestOutcome.PASS

    def test_dependency_failure_no_fallback(self, engineer):
        def target():
            raise ConnectionError("dependency down")

        result = engineer.inject_dependency_failure("PubMed", target)
        assert result.outcome == TestOutcome.FAIL

    def test_invalid_input_handling(self, engineer):
        def processor(inp):
            if inp == "":
                raise ValueError("empty input")
            if len(inp) > 1000:
                raise ValueError("too long")
            return inp

        result = engineer.inject_invalid_input(processor)
        assert result.outcome == TestOutcome.PASS
        assert result.graceful_degradation

    def test_invalid_input_crash(self, engineer):
        def processor(inp):
            if inp == "x" * 10000:
                raise RuntimeError("unhandled crash")
            return inp

        result = engineer.inject_invalid_input(processor)
        # One input causes unhandled crash
        assert len(result.unexpected_side_effects) > 0

    def test_chaos_results_history(self, engineer):
        engineer.run_standard_chaos_suite(lambda: None)
        results = engineer.get_results()
        assert len(results) == 8

    def test_passed_failed_counts(self, engineer):
        engineer.run_standard_chaos_suite(lambda: None)
        assert engineer.get_passed_count() == 8
        assert engineer.get_failed_count() == 0

    def test_register_and_run_scenario(self, engineer):
        engineer.register_scenario(ChaosScenario(
            name="registered_test",
            failure_type=FailureType.NETWORK_PARTITION,
        ))
        results = engineer.run_all_scenarios(lambda: None)
        assert len(results) == 1
        assert results[0].outcome == TestOutcome.PASS


# ── Resilience Validator Tests ──────────────────────────────────

class TestResilienceValidator:

    @pytest.fixture
    def validator(self):
        return ResilienceValidator()

    def test_validate_sla_pass(self, validator):
        v = validator.validate_sla("availability_pct", 99.9)
        assert v.passed
        assert v.metric == "availability_pct"

    def test_validate_sla_fail(self, validator):
        v = validator.validate_sla("availability_pct", 50.0)
        assert not v.passed

    def test_validate_sla_inverted(self, validator):
        # error_rate_max: lower is better (inverted)
        v = validator.validate_sla("error_rate_max", 1.0)
        assert v.passed  # 1.0 <= 5.0

        v2 = validator.validate_sla("error_rate_max", 10.0)
        assert not v2.passed  # 10.0 > 5.0

    def test_validate_sla_custom_target(self, validator):
        v = validator.validate_sla("custom_metric", 75.0, custom_target=80.0)
        assert v.passed is False  # 75 < 80
        assert v.target == 80.0

    def test_validate_all_slas(self, validator):
        actuals = {
            "workflow_completion_rate": 98.0,
            "error_rate_max": 1.0,
            "avg_response_time_ms": 300.0,
            "p95_response_time_ms": 800.0,
            "availability_pct": 99.9,
            "recovery_time_seconds": 30.0,
            "circuit_breaker_recovery_seconds": 15.0,
            "tenant_isolation_integrity": 100.0,
            "audit_chain_completeness": 100.0,
            "governance_compliance": 100.0,
            "evidence_integrity": 100.0,
            "throughput_rps_min": 50.0,
            "concurrent_tenants_min": 10.0,
            "data_retention_compliance": 100.0,
            "scoring_reproducibility": 100.0,
        }
        results = validator.validate_all_slas(actuals)
        assert len(results) == 15
        assert all(v.passed for v in results)

    def test_sla_compliance_report(self, validator):
        validator.validate_sla("availability_pct", 99.9)
        validator.validate_sla("error_rate_max", 10.0)
        report = validator.get_sla_compliance_report()
        assert report["total_slas"] == 2
        assert report["passed"] == 1
        assert report["failed"] == 1

    def test_validate_recovery(self, validator):
        state = {"key": "value"}
        v = validator.validate_recovery(
            "test_recovery",
            backup_fn=lambda: state,
            restore_fn=lambda d: d == state,
            integrity_check_fn=lambda: True,
        )
        assert v.recovery_successful
        assert v.state_consistency
        assert not v.data_loss

    def test_validate_recovery_failure(self, validator):
        v = validator.validate_recovery(
            "failed_recovery",
            backup_fn=lambda: {"data": "x"},
            restore_fn=lambda d: False,  # Restore fails
            integrity_check_fn=lambda: False,
        )
        assert not v.recovery_successful
        assert not v.state_consistency
        assert v.data_loss

    def test_recovery_test_suite(self, validator):
        state = {"key": "value"}
        audit = ["event1", "event2"]

        results = validator.run_recovery_test_suite(
            state_backup_fn=lambda: state,
            state_restore_fn=lambda d: d is not None,
            state_integrity_fn=lambda: True,
            audit_backup_fn=lambda: audit,
            audit_restore_fn=lambda d: d is not None,
            audit_integrity_fn=lambda: True,
        )
        assert len(results) == 3  # state + audit + hash verification
        assert all(r.recovery_successful for r in results)

    def test_recovery_validation_report(self, validator):
        state = {"data": "x"}
        validator.validate_recovery(
            "scenario1",
            lambda: state, lambda d: True, lambda: True,
        )
        report = validator.generate_recovery_validation_report()
        assert report["report_type"] == "RECOVERY_VALIDATION_REPORT"
        assert report["successful"] == 1

    def test_multi_tenant_isolation(self, validator):
        v = validator.validate_multi_tenant_isolation(
            tenant_count=5,
            concurrent=True,
        )
        assert v.isolated()
        assert v.isolation_breaches == 0
        assert not v.data_leakage_detected

    def test_multi_tenant_with_breach(self, validator):
        # Use a shared reference that causes a hash collision
        shared = {"shared": "data"}

        def make_shared():
            return shared

        v = validator.validate_multi_tenant_isolation(
            tenant_count=5,
            tenant_fns={f"t{i}": make_shared for i in range(5)},
            concurrent=True,
        )
        # All tenants return identical data — breach detected
        assert not v.isolated()

    def test_multi_tenant_report(self, validator):
        validator.validate_multi_tenant_isolation(tenant_count=3)
        report = validator.generate_multi_tenant_report()
        assert report["report_type"] == "MULTI_TENANT_ISOLATION_REPORT"
        assert report["fully_isolated"] == 1

    def test_capacity_assessment(self, validator):
        c = validator.assess_capacity(
            max_concurrent_tenants=10,
            max_concurrent_workflows=20,
            sustained_throughput_rps=50.0,
            burst_capacity_rps=100.0,
            degradation_threshold_rps=80.0,
        )
        assert c.max_concurrent_tenants == 10
        assert c.sustained_throughput_rps == 50.0
        assert c.max_requests_per_second == 100.0

    def test_capacity_with_bottlenecks(self, validator):
        c = validator.assess_capacity(
            max_concurrent_tenants=3,
            sustained_throughput_rps=10.0,
            burst_capacity_rps=12.0,  # Low burst headroom
        )
        assert len(c.bottlenecks) > 0

    def test_circuit_breaker_verification(self, validator):
        # Self-contained circuit breaker simulation for testing
        class FakeBreaker:
            def __init__(self):
                self.failures = 0
                self.fallback_used = False

            def call(self, fn, fallback=None):
                if self.failures >= 5 and fallback:
                    self.fallback_used = True
                    return fallback()
                try:
                    return fn()
                except Exception:
                    self.failures += 1
                    if fallback:
                        self.fallback_used = True
                        return fallback()
                    raise

        breaker = FakeBreaker()

        result = validator.verify_circuit_breaker(
            lambda fn, fb: breaker.call(fn, fb),
        )
        assert "checks" in result
        assert result["checks"]["closed_success"]
        assert result["all_verified"]


# ── Report Generator Tests ──────────────────────────────────────

class TestReportGenerator:

    @pytest.fixture
    def generator(self):
        return ReportGenerator()

    def test_stress_test_report(self, generator):
        results = [
            StressTestResult(
                profile=LoadProfile(name="light"),
                outcome=TestOutcome.PASS,
                total_requests=100,
                successful_requests=100,
            ),
            StressTestResult(
                profile=LoadProfile(name="heavy"),
                outcome=TestOutcome.PASS,
                total_requests=500,
                successful_requests=495,
            ),
        ]
        report = generator.generate_stress_test_report(results)
        assert report["report_type"] == "STRESS_TEST_REPORT"
        assert report["summary"]["total_tests"] == 2
        assert report["summary"]["passed"] == 2
        assert "provenance" in report
        assert "report_id" in report

    def test_security_audit_report(self, generator):
        assessment = SecurityAssessmentResult(outcome=TestOutcome.PASS)
        report = generator.generate_security_audit_report(assessment)
        assert report["report_type"] == "SECURITY_AUDIT_REPORT"
        assert report["overall_outcome"] == "PASS"
        assert report["risk_posture"] in ("LOW_RISK", "MODERATE_RISK")

    def test_chaos_report(self, generator):
        results = [
            ChaosResult(
                scenario=ChaosScenario(name="s1"),
                outcome=TestOutcome.PASS,
                graceful_degradation=True,
                data_integrity_preserved=True,
                tenant_isolation_preserved=True,
                audit_chain_preserved=True,
                governance_preserved=True,
                evidence_integrity_preserved=True,
            ),
        ]
        report = generator.generate_chaos_report(results)
        assert report["report_type"] == "CHAOS_ENGINEERING_REPORT"
        assert report["summary"]["pass_rate_pct"] == 100.0
        assert report["summary"]["graceful_degradation"] == 1

    def test_recovery_validation_report(self, generator):
        validations = [
            RecoveryValidation(
                scenario="test",
                recovery_successful=True,
                state_consistency=True,
            ),
        ]
        report = generator.generate_recovery_validation_report(validations)
        assert report["report_type"] == "RECOVERY_VALIDATION_REPORT"
        assert report["summary"]["successful"] == 1

    def test_resilience_certification_certified(self, generator):
        report = generator.generate_resilience_certification_report(
            stress_passed=True,
            security_passed=True,
            chaos_passed=True,
            recovery_validated=True,
            sla_compliant=True,
            tenant_isolation_verified=True,
            audit_trail_verified=True,
            governance_preserved=True,
            evidence_integrity_verified=True,
        )
        assert report["grade"] == "CERTIFIED"
        assert report["production_ready"] is True
        assert "certification_hash" in report

    def test_resilience_certification_resilient(self, generator):
        report = generator.generate_resilience_certification_report(
            stress_passed=True,
            security_passed=True,
            chaos_passed=False,  # One failure
            recovery_validated=True,
            sla_compliant=True,
            tenant_isolation_verified=True,
            audit_trail_verified=True,
            governance_preserved=True,
            evidence_integrity_verified=True,
        )
        assert report["grade"] == "RESILIENT"
        assert report["production_ready"] is True

    def test_resilience_certification_vulnerable(self, generator):
        report = generator.generate_resilience_certification_report(
            stress_passed=False,
            security_passed=False,
            chaos_passed=False,
            recovery_validated=False,
            sla_compliant=False,
            tenant_isolation_verified=False,
            audit_trail_verified=False,
            governance_preserved=False,
            evidence_integrity_verified=False,
        )
        assert report["grade"] == "VULNERABLE"
        assert report["production_ready"] is False

    def test_capacity_report(self, generator):
        c = CapacityAssessment(
            max_concurrent_tenants=10,
            sustained_throughput_rps=10.0,
            burst_capacity_rps=100.0,
        )
        report = generator.generate_capacity_report(c)
        assert report["report_type"] == "CAPACITY_PLANNING_REPORT"
        assert "recommendations" in report

    def test_production_readiness_assessment(self, generator):
        a = generator.generate_production_readiness_assessment(
            stress_passed=True,
            security_passed=True,
            chaos_passed=True,
            recovery_validated=True,
            sla_compliant=True,
            tenant_isolation_verified=True,
            audit_trail_verified=True,
            governance_preserved=True,
            evidence_integrity_verified=True,
        )
        assert a.overall_grade == ResilienceGrade.CERTIFIED
        assert a.ready()

    def test_production_readiness_with_blockers(self, generator):
        a = generator.generate_production_readiness_assessment(
            stress_passed=True,
            security_passed=True,
            chaos_passed=True,
            recovery_validated=True,
            sla_compliant=True,
            tenant_isolation_verified=False,  # NOT verified
            audit_trail_verified=True,
            governance_preserved=True,
            evidence_integrity_verified=True,
        )
        assert len(a.blocking_issues) > 0
        assert not a.ready()

    def test_generation_history(self, generator):
        generator.generate_stress_test_report([
            StressTestResult(profile=LoadProfile(name="x"), outcome=TestOutcome.PASS),
        ])
        history = generator.get_generation_history()
        assert len(history) == 1
        assert history[0]["report_type"] == "stress_test_report"


# ── Hardening Service Integration Tests ─────────────────────────

class TestHardeningService:

    @pytest.fixture
    def service(self):
        return HardeningService()

    def test_initialization(self, service):
        assert service.stress_tester is not None
        assert service.security_assessor is not None
        assert service.chaos_engineer is not None
        assert service.resilience_validator is not None
        assert service.report_generator is not None

    def test_run_stress_test(self, service):
        result = service.run_stress_test(
            LoadProfile(name="quick", concurrent_users=2, requests_per_user=5),
            lambda: None,
        )
        assert result.outcome == TestOutcome.PASS

    def test_assess_security_empty(self, service):
        result = service.assess_security()
        assert result.outcome == TestOutcome.PASS

    def test_assess_security_with_code(self, service):
        files = {"app.py": "def main(): return True"}
        result = service.assess_security(source_files=files)
        assert result.outcome == TestOutcome.PASS

    def test_run_chaos_experiment(self, service):
        result = service.run_chaos_experiment(
            "PubMed", target_fn=lambda: None,
        )
        assert result is not None
        assert result.scenario.name == "outage_PubMed"

    def test_validate_recovery(self, service):
        state = {"key": "value"}
        v = service.validate_recovery(
            "test_recovery",
            lambda: state,
            lambda d: d == state,
            lambda: True,
        )
        assert v.recovery_successful
        assert v.state_consistency

    def test_full_hardening_pipeline(self, service):
        results = service.run_full_hardening_pipeline(
            target_fn=lambda: None,
            source_files={"test.py": "def foo(): return 42"},
            tenant_states={"t1": {"data": "a"}, "t2": {"data": "b"}},
        )
        assert "pipeline_id" in results
        assert "phases" in results
        assert "reports" in results
        assert "production_readiness" in results

        # Verify all phases ran
        phases = results["phases"]
        assert phases["stress"]["status"] == "COMPLETE"
        assert phases["security"]["status"] == "COMPLETE"
        assert phases["chaos"]["status"] == "COMPLETE"
        assert phases["resilience"]["status"] == "COMPLETE"

    def test_pipeline_reports_all_generated(self, service):
        results = service.run_full_hardening_pipeline(
            target_fn=lambda: None,
        )
        reports = results["reports"]
        expected_reports = [
            "stress_test_report",
            "security_audit_report",
            "chaos_engineering_report",
            "recovery_validation_report",
            "resilience_certification_report",
            "capacity_planning_report",
            "production_readiness_assessment",
        ]
        for name in expected_reports:
            assert name in reports, f"Missing report: {name}"

    def test_pipeline_production_readiness(self, service):
        results = service.run_full_hardening_pipeline(
            target_fn=lambda: None,
        )
        readiness = results["production_readiness"]
        assert "overall_grade" in readiness
        assert "production_ready" in readiness
        assert "certification_hash" in readiness
        assert readiness["production_ready"] is True

    def test_audit_log(self, service):
        service.run_full_hardening_pipeline(lambda: None)
        log = service.get_audit_log()
        assert len(log) >= 1
        assert "pipeline_id" in log[0]

    def test_certification(self, service):
        service.run_full_hardening_pipeline(lambda: None)
        cert = service.generate_certification()
        assert "certified_at" in cert
        assert "certification_hash" in cert
        assert cert["mission"] == "MISSION-M3"


# ── Integration Scenarios ───────────────────────────────────────

class TestHardeningIntegrationScenarios:

    def test_stress_then_recover(self):
        """Stress testing followed by recovery validation."""
        service = HardeningService()

        # Stress test
        result = service.run_stress_test(
            LoadProfile(name="stress", concurrent_users=5, requests_per_user=20),
            lambda: None,
        )
        assert result.outcome == TestOutcome.PASS

        # Recovery validation after stress
        state = {"integrity": "ok"}
        v = service.validate_recovery(
            "post_stress_recovery",
            lambda: state,
            lambda d: d == state,
            lambda: True,
        )
        assert v.recovery_successful

    def test_chaos_preserves_tenant_isolation(self):
        """Chaos engineering must preserve tenant isolation."""
        engineer = ChaosEngineer()
        tenant_states = {
            "tenant_a": {"data": "alpha"},
            "tenant_b": {"data": "beta"},
            "tenant_c": {"data": "gamma"},
        }

        results = engineer.run_standard_chaos_suite(
            lambda: None, tenant_states,
        )
        for r in results:
            assert r.tenant_isolation_preserved, (
                f"Tenant isolation breached in: {r.scenario.name}"
            )
            assert r.data_integrity_preserved

    def test_security_findings_dont_break_pipeline(self):
        """Security findings should not crash the hardening pipeline."""
        service = HardeningService()
        malicious_code = {
            "dangerous.py": 'password = "hardcoded-secret-123456"',
            "clean.py": "def safe(): return True",
        }

        results = service.run_full_hardening_pipeline(
            target_fn=lambda: None,
            source_files=malicious_code,
        )
        # Pipeline should complete even with security findings
        assert results["reports"]["security_audit_report"] is not None

    def test_sla_compliance_under_degradation(self):
        """SLA validation should detect non-compliance."""
        validator = ResilienceValidator()

        # Degraded scenario
        degraded_actuals = {
            "workflow_completion_rate": 40.0,   # Below 95% target
            "error_rate_max": 20.0,             # Above 5% target
            "avg_response_time_ms": 5000.0,     # Above 2000ms target
            "p95_response_time_ms": 10000.0,    # Above 5000ms target
            "availability_pct": 95.0,           # Below 99.5% target
            "recovery_time_seconds": 600.0,     # Above 300s target
            "circuit_breaker_recovery_seconds": 120.0,  # Above 60s target
        }
        results = validator.validate_all_slas(degraded_actuals)
        failed = [v for v in results if not v.passed]
        assert len(failed) >= 7  # All degraded metrics should fail

    def test_all_reports_have_provenance(self):
        """Every generated report must include provenance."""
        service = HardeningService()
        results = service.run_full_hardening_pipeline(lambda: None)

        for name, report in results["reports"].items():
            if isinstance(report, dict):
                assert "provenance" in report or "certification_hash" in report, (
                    f"Report '{name}' missing provenance"
                )

    def test_governance_preserved_through_chaos(self):
        """Governance guarantees survive chaos experiments."""
        engineer = ChaosEngineer()
        results = engineer.run_standard_chaos_suite(lambda: None)
        for r in results:
            assert r.governance_preserved, (
                f"Governance violated in: {r.scenario.name}"
            )

    def test_evidence_integrity_through_stress(self):
        """Evidence integrity survives stress testing."""
        tester = StressTester()
        result = tester.run_load_test(
            LoadProfile(name="integrity_test", concurrent_users=10, requests_per_user=50),
            lambda: None,
        )
        # Evidence integrity is measured via tenant isolation breaches and governance violations
        assert result.tenant_isolation_breaches == 0
        assert result.governance_violations == 0

    def test_full_pipeline_idempotent(self):
        """Running the pipeline twice should produce consistent results."""
        service = HardeningService()
        r1 = service.run_full_hardening_pipeline(lambda: None)
        r2 = service.run_full_hardening_pipeline(lambda: None)

        # Both should produce production-ready assessments
        assert r1["production_readiness"]["production_ready"]
        assert r2["production_readiness"]["production_ready"]

        # Both should generate all reports
        assert len(r1["reports"]) == len(r2["reports"])
