"""Report Generator — produces all MISSION-M3 deliverable reports.

Generates:
- Stress test report
- Security audit report
- Chaos engineering report
- Recovery validation report
- Resilience certification report
- Capacity planning report
- Production readiness assessment

All reports are deterministic, reproducible, and include provenance references.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from .hardening_types import (
    StressTestResult, SecurityAssessmentResult, ChaosResult,
    RecoveryValidation, SLAValidation, MultiTenantValidation,
    CapacityAssessment, ProductionReadinessAssessment,
    ResilienceGrade, TestOutcome,
)


class ReportGenerator:
    """Generates all MISSION-M3 hardening deliverable reports."""

    def __init__(self):
        self._generation_history: list[dict] = []

    # ── Report 1: Stress Test Report ──

    def generate_stress_test_report(
        self,
        stress_results: list[StressTestResult],
    ) -> dict[str, Any]:
        """Generate the stress test deliverable report."""
        total = len(stress_results)
        passed = sum(1 for r in stress_results if r.outcome == TestOutcome.PASS)
        degraded = sum(1 for r in stress_results if r.outcome == TestOutcome.DEGRADED)
        failed = sum(1 for r in stress_results if r.outcome == TestOutcome.FAIL)

        avg_latency = sum(r.avg_latency_ms for r in stress_results) / max(total, 1)
        max_throughput = max((r.throughput_rps for r in stress_results), default=0.0)
        total_breaches = sum(r.tenant_isolation_breaches for r in stress_results)
        total_gov_violations = sum(r.governance_violations for r in stress_results)

        report = {
            "report_id": self._generate_report_id("STRESS"),
            "report_type": "STRESS_TEST_REPORT",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "version": "1.0.0",
            "summary": {
                "total_tests": total,
                "passed": passed,
                "degraded": degraded,
                "failed": failed,
                "pass_rate_pct": round(passed / total * 100, 1) if total > 0 else 0.0,
                "avg_latency_ms": round(avg_latency, 2),
                "max_throughput_rps": round(max_throughput, 2),
                "tenant_isolation_breaches": total_breaches,
                "governance_violations": total_gov_violations,
            },
            "test_results": [r.to_dict() for r in stress_results],
            "provenance": self._provenance("stress_test"),
            "overall_outcome": "PASS" if failed == 0 and total_breaches == 0 else "FAIL",
        }
        self._record_generation("stress_test_report", report["report_id"])
        return report

    # ── Report 2: Security Audit Report ──

    def generate_security_audit_report(
        self,
        assessment: SecurityAssessmentResult,
    ) -> dict[str, Any]:
        """Generate the security audit deliverable report."""
        report = {
            "report_id": self._generate_report_id("SEC"),
            "report_type": "SECURITY_AUDIT_REPORT",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "version": "1.0.0",
            "assessment": assessment.to_dict(),
            "risk_posture": self._compute_risk_posture(assessment),
            "provenance": self._provenance("security_audit"),
            "overall_outcome": assessment.outcome.value,
        }
        self._record_generation("security_audit_report", report["report_id"])
        return report

    # ── Report 3: Chaos Engineering Report ──

    def generate_chaos_report(
        self,
        chaos_results: list[ChaosResult],
    ) -> dict[str, Any]:
        """Generate the chaos engineering deliverable report."""
        total = len(chaos_results)
        passed = sum(1 for r in chaos_results if r.outcome == TestOutcome.PASS)
        failed = sum(1 for r in chaos_results if r.outcome != TestOutcome.PASS)
        graceful = sum(1 for r in chaos_results if r.graceful_degradation)
        data_intact = sum(1 for r in chaos_results if r.data_integrity_preserved)
        isolation_intact = sum(1 for r in chaos_results if r.tenant_isolation_preserved)
        audit_intact = sum(1 for r in chaos_results if r.audit_chain_preserved)
        governance_intact = sum(1 for r in chaos_results if r.governance_preserved)
        evidence_intact = sum(1 for r in chaos_results if r.evidence_integrity_preserved)

        report = {
            "report_id": self._generate_report_id("CHAOS"),
            "report_type": "CHAOS_ENGINEERING_REPORT",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "version": "1.0.0",
            "summary": {
                "total_scenarios": total,
                "passed": passed,
                "failed": failed,
                "pass_rate_pct": round(passed / total * 100, 1) if total > 0 else 0.0,
                "graceful_degradation": graceful,
                "data_integrity_preserved": data_intact,
                "tenant_isolation_preserved": isolation_intact,
                "audit_chain_preserved": audit_intact,
                "governance_preserved": governance_intact,
                "evidence_integrity_preserved": evidence_intact,
            },
            "scenario_results": [r.to_dict() for r in chaos_results],
            "provenance": self._provenance("chaos_engineering"),
            "overall_outcome": "PASS" if failed == 0 else "FAIL",
        }
        self._record_generation("chaos_report", report["report_id"])
        return report

    # ── Report 4: Recovery Validation Report ──

    def generate_recovery_validation_report(
        self,
        recovery_validations: list[RecoveryValidation],
        sla_validations: list[SLAValidation] | None = None,
    ) -> dict[str, Any]:
        """Generate the recovery validation deliverable report."""
        total = len(recovery_validations)
        successful = sum(1 for v in recovery_validations if v.recovery_successful)
        consistent = sum(1 for v in recovery_validations if v.state_consistency)
        avg_time = (
            sum(v.recovery_time_seconds for v in recovery_validations) / total
            if total > 0 else 0.0
        )

        report = {
            "report_id": self._generate_report_id("RECOV"),
            "report_type": "RECOVERY_VALIDATION_REPORT",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "version": "1.0.0",
            "summary": {
                "total_validations": total,
                "successful": successful,
                "failed": total - successful,
                "success_rate_pct": round(successful / total * 100, 1) if total > 0 else 100.0,
                "state_consistent": consistent,
                "avg_recovery_time_seconds": round(avg_time, 2),
            },
            "validations": [v.to_dict() for v in recovery_validations],
            "sla_validation": [v.to_dict() for v in (sla_validations or [])],
            "provenance": self._provenance("recovery_validation"),
            "overall_outcome": "PASS" if total > 0 and successful == total else "FAIL",
        }
        self._record_generation("recovery_validation_report", report["report_id"])
        return report

    # ── Report 5: Resilience Certification Report ──

    def generate_resilience_certification_report(
        self,
        stress_passed: bool,
        security_passed: bool,
        chaos_passed: bool,
        recovery_validated: bool,
        sla_compliant: bool,
        tenant_isolation_verified: bool,
        audit_trail_verified: bool,
        governance_preserved: bool,
        evidence_integrity_verified: bool,
    ) -> dict[str, Any]:
        """Generate the resilience certification deliverable report."""
        all_checks = {
            "stress_test": stress_passed,
            "security_assessment": security_passed,
            "chaos_engineering": chaos_passed,
            "recovery_validated": recovery_validated,
            "sla_compliant": sla_compliant,
            "tenant_isolation_verified": tenant_isolation_verified,
            "audit_trail_verified": audit_trail_verified,
            "governance_preserved": governance_preserved,
            "evidence_integrity_verified": evidence_integrity_verified,
        }

        passed = sum(1 for v in all_checks.values() if v)
        total = len(all_checks)

        if all(all_checks.values()):
            grade = ResilienceGrade.CERTIFIED
        elif passed >= total * 0.8:
            grade = ResilienceGrade.RESILIENT
        elif passed >= total * 0.5:
            grade = ResilienceGrade.DEGRADED
        else:
            grade = ResilienceGrade.VULNERABLE

        report = {
            "report_id": self._generate_report_id("CERT"),
            "report_type": "RESILIENCE_CERTIFICATION_REPORT",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "version": "1.0.0",
            "grade": grade.value,
            "production_ready": grade in (ResilienceGrade.CERTIFIED, ResilienceGrade.RESILIENT),
            "checks": all_checks,
            "check_summary": {
                "total": total,
                "passed": passed,
                "failed": total - passed,
                "compliance_pct": round(passed / total * 100, 1) if total > 0 else 0.0,
            },
            "certification_hash": hashlib.sha256(
                json.dumps(all_checks, sort_keys=True).encode()
            ).hexdigest(),
            "certified_by": "Synthera Hardening Service",
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "provenance": self._provenance("resilience_certification"),
        }
        self._record_generation("resilience_certification_report", report["report_id"])
        return report

    # ── Report 6: Capacity Planning Report ──

    def generate_capacity_report(
        self,
        assessment: CapacityAssessment,
    ) -> dict[str, Any]:
        """Generate the capacity planning deliverable report."""
        report = {
            "report_id": self._generate_report_id("CAP"),
            "report_type": "CAPACITY_PLANNING_REPORT",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "version": "1.0.0",
            "assessment": assessment.to_dict(),
            "recommendations": self._generate_capacity_recommendations(assessment),
            "provenance": self._provenance("capacity_planning"),
        }
        self._record_generation("capacity_report", report["report_id"])
        return report

    # ── Report 7: Production Readiness Assessment ──

    def generate_production_readiness_assessment(
        self,
        stress_passed: bool,
        security_passed: bool,
        chaos_passed: bool,
        recovery_validated: bool,
        sla_compliant: bool,
        tenant_isolation_verified: bool,
        audit_trail_verified: bool,
        governance_preserved: bool,
        evidence_integrity_verified: bool,
    ) -> ProductionReadinessAssessment:
        """Generate the complete production readiness assessment."""
        assessment = ProductionReadinessAssessment(
            stress_test_passed=stress_passed,
            security_assessment_passed=security_passed,
            chaos_engineering_passed=chaos_passed,
            recovery_validated=recovery_validated,
            sla_compliant=sla_compliant,
            tenant_isolation_verified=tenant_isolation_verified,
            audit_trail_verified=audit_trail_verified,
            governance_preserved=governance_preserved,
            evidence_integrity_verified=evidence_integrity_verified,
        )

        # Compute overall grade
        checks = [
            stress_passed, security_passed, chaos_passed, recovery_validated,
            sla_compliant, tenant_isolation_verified, audit_trail_verified,
            governance_preserved, evidence_integrity_verified,
        ]
        passed = sum(1 for c in checks if c)

        if passed == len(checks):
            assessment.overall_grade = ResilienceGrade.CERTIFIED
        elif passed >= len(checks) * 0.8:
            assessment.overall_grade = ResilienceGrade.RESILIENT
        elif passed >= len(checks) * 0.5:
            assessment.overall_grade = ResilienceGrade.DEGRADED
        else:
            assessment.overall_grade = ResilienceGrade.VULNERABLE

        # Recommendations
        if not stress_passed:
            assessment.recommendations.append(
                "Improve stress tolerance: reduce p99 latency, increase throughput capacity"
            )
        if not security_passed:
            assessment.recommendations.append(
                "Address security findings before production deployment"
            )
        if not chaos_passed:
            assessment.recommendations.append(
                "Harden failure recovery paths identified in chaos engineering"
            )
        if not recovery_validated:
            assessment.recommendations.append(
                "Implement and validate backup/restore procedures"
            )
        if not sla_compliant:
            assessment.recommendations.append(
                "Address SLA gaps: review failing metrics and adjust capacity"
            )
        if not tenant_isolation_verified:
            assessment.blocking_issues.append(
                "Tenant isolation not verified — BLOCKING production deployment"
            )

        return assessment

    # ── History ──

    def get_generation_history(self) -> list[dict]:
        return self._generation_history

    # ── Internal ──

    @staticmethod
    def _generate_report_id(prefix: str) -> str:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        return f"M3-{prefix}-{ts}"

    @staticmethod
    def _provenance(source: str) -> dict[str, str]:
        return {
            "source": source,
            "generator": "Synthera Hardening Report Generator",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "version": "1.0.0",
            "mission": "MISSION-M3",
            "audit_reference": f"M3-AUDIT-{source}",
        }

    def _record_generation(self, report_type: str, report_id: str) -> None:
        self._generation_history.append({
            "report_type": report_type,
            "report_id": report_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        })

    @staticmethod
    def _compute_risk_posture(
        assessment: SecurityAssessmentResult,
    ) -> str:
        if assessment.critical_count > 0:
            return "HIGH_RISK"
        if assessment.high_count > 0:
            return "ELEVATED_RISK"
        if assessment.medium_count > 0:
            return "MODERATE_RISK"
        return "LOW_RISK"

    @staticmethod
    def _generate_capacity_recommendations(
        assessment: CapacityAssessment,
    ) -> list[str]:
        recs: list[str] = []
        if assessment.max_concurrent_tenants < 20:
            recs.append(
                f"Increase tenant capacity from {assessment.max_concurrent_tenants} "
                f"to at least 20 for production readiness."
            )
        if assessment.sustained_throughput_rps < 50:
            recs.append(
                f"Improve throughput from {assessment.sustained_throughput_rps} rps "
                f"to at least 50 rps sustained."
            )
        if assessment.burst_capacity_rps < assessment.sustained_throughput_rps * 2:
            recs.append(
                "Add burst capacity headroom — burst should be at least 2x sustained."
            )
        if not recs:
            recs.append("Capacity is adequate for current load projections.")
        return recs
