"""Hardening Types — stress, chaos, security, resilience result models.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


# ── Severity & Status ──

class FindingSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class TestOutcome(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    DEGRADED = "DEGRADED"
    SKIPPED = "SKIPPED"


class ResilienceGrade(str, Enum):
    CERTIFIED = "CERTIFIED"
    RESILIENT = "RESILIENT"
    DEGRADED = "DEGRADED"
    VULNERABLE = "VULNERABLE"
    UNTESTED = "UNTESTED"


# ── Stress / Load ──

@dataclass
class LoadProfile:
    """Defines a load test profile."""
    name: str = ""
    concurrent_users: int = 1
    requests_per_user: int = 100
    ramp_up_seconds: int = 5
    steady_state_seconds: int = 30
    target_rps: int = 10


@dataclass
class StressTestResult:
    """Result of a single stress test run."""
    run_id: str = field(default_factory=lambda: str(uuid4()))
    profile: LoadProfile = field(default_factory=LoadProfile)
    outcome: TestOutcome = TestOutcome.PASS
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    min_latency_ms: float = 0.0
    max_latency_ms: float = 0.0
    avg_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    error_rate_pct: float = 0.0
    throughput_rps: float = 0.0
    degradation_observed: bool = False
    tenant_isolation_breaches: int = 0
    governance_violations: int = 0
    circuit_breakers_tripped: int = 0
    recovery_attempts: int = 0
    recovery_successes: int = 0
    memory_peak_mb: float = 0.0
    cpu_peak_pct: float = 0.0
    started_at: str = ""
    completed_at: str = ""
    detail: str = ""

    def success_rate(self) -> float:
        if self.total_requests == 0:
            return 100.0
        return (self.successful_requests / self.total_requests) * 100

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "profile_name": self.profile.name,
            "outcome": self.outcome.value,
            "total_requests": self.total_requests,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "success_rate_pct": round(self.success_rate(), 2),
            "error_rate_pct": self.error_rate_pct,
            "throughput_rps": round(self.throughput_rps, 2),
            "latency": {
                "min_ms": self.min_latency_ms,
                "max_ms": self.max_latency_ms,
                "avg_ms": round(self.avg_latency_ms, 2),
                "p95_ms": round(self.p95_latency_ms, 2),
                "p99_ms": round(self.p99_latency_ms, 2),
            },
            "degradation_observed": self.degradation_observed,
            "tenant_isolation_breaches": self.tenant_isolation_breaches,
            "governance_violations": self.governance_violations,
            "circuit_breakers_tripped": self.circuit_breakers_tripped,
            "recovery": {
                "attempts": self.recovery_attempts,
                "successes": self.recovery_successes,
            },
            "resources": {
                "memory_peak_mb": self.memory_peak_mb,
                "cpu_peak_pct": self.cpu_peak_pct,
            },
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "detail": self.detail,
        }


# ── Security ──

@dataclass
class SecurityFinding:
    """A single security finding."""
    finding_id: str = field(default_factory=lambda: str(uuid4()))
    severity: FindingSeverity = FindingSeverity.INFO
    category: str = ""
    title: str = ""
    description: str = ""
    affected_component: str = ""
    recommendation: str = ""
    cwe_id: str = ""
    tenant_impact: str = "NONE"
    governance_impact: str = "NONE"

    def to_dict(self) -> dict:
        return {
            "finding_id": self.finding_id,
            "severity": self.severity.value,
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "affected_component": self.affected_component,
            "recommendation": self.recommendation,
            "cwe_id": self.cwe_id,
            "tenant_impact": self.tenant_impact,
            "governance_impact": self.governance_impact,
        }


@dataclass
class SecurityAssessmentResult:
    """Complete security assessment result."""
    assessment_id: str = field(default_factory=lambda: str(uuid4()))
    outcome: TestOutcome = TestOutcome.PASS
    findings: list[SecurityFinding] = field(default_factory=list)
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    info_count: int = 0
    tenant_isolation_verified: bool = False
    input_validation_verified: bool = False
    auth_mechanisms_verified: bool = False
    audit_trail_verified: bool = False
    data_protection_verified: bool = False
    api_security_verified: bool = False
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def severity_counts(self) -> dict[str, int]:
        counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "INFO": 0}
        for f in self.findings:
            counts[f.severity.value] = counts.get(f.severity.value, 0) + 1
        self.critical_count = counts["CRITICAL"]
        self.high_count = counts["HIGH"]
        self.medium_count = counts["MEDIUM"]
        self.low_count = counts["LOW"]
        self.info_count = counts["INFO"]
        return counts

    def to_dict(self) -> dict:
        return {
            "assessment_id": self.assessment_id,
            "outcome": self.outcome.value,
            "findings": [f.to_dict() for f in self.findings],
            "summary": {
                "total": len(self.findings),
                "critical": self.critical_count,
                "high": self.high_count,
                "medium": self.medium_count,
                "low": self.low_count,
                "info": self.info_count,
            },
            "checks": {
                "tenant_isolation": self.tenant_isolation_verified,
                "input_validation": self.input_validation_verified,
                "auth_mechanisms": self.auth_mechanisms_verified,
                "audit_trail": self.audit_trail_verified,
                "data_protection": self.data_protection_verified,
                "api_security": self.api_security_verified,
            },
            "generated_at": self.generated_at,
        }


# ── Chaos ──

class FailureType(str, Enum):
    DEPENDENCY_OUTAGE = "DEPENDENCY_OUTAGE"
    DATABASE_INTERRUPTION = "DATABASE_INTERRUPTION"
    QUEUE_BACKLOG = "QUEUE_BACKLOG"
    RESOURCE_EXHAUSTION = "RESOURCE_EXHAUSTION"
    NETWORK_PARTITION = "NETWORK_PARTITION"
    SLOW_DEPENDENCY = "SLOW_DEPENDENCY"
    CONCURRENT_MODIFICATION = "CONCURRENT_MODIFICATION"
    INVALID_INPUT = "INVALID_INPUT"
    TIMEOUT_CASCADE = "TIMEOUT_CASCADE"
    PARTIAL_FAILURE = "PARTIAL_FAILURE"


@dataclass
class ChaosScenario:
    """A single chaos engineering scenario."""
    scenario_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    failure_type: FailureType = FailureType.DEPENDENCY_OUTAGE
    description: str = ""
    target: str = ""
    duration_seconds: int = 30
    expected_behavior: str = "GRACEFUL_DEGRADATION"
    blast_radius: str = "SINGLE_TENANT"


@dataclass
class ChaosResult:
    """Result of a chaos engineering experiment."""
    scenario: ChaosScenario = field(default_factory=ChaosScenario)
    outcome: TestOutcome = TestOutcome.PASS
    graceful_degradation: bool = False
    auto_recovery: bool = False
    manual_intervention_required: bool = False
    data_integrity_preserved: bool = False
    tenant_isolation_preserved: bool = False
    audit_chain_preserved: bool = False
    governance_preserved: bool = False
    evidence_integrity_preserved: bool = False
    recovery_time_seconds: float = 0.0
    blast_radius_observed: str = ""
    unexpected_side_effects: list[str] = field(default_factory=list)
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "scenario": self.scenario.name,
            "failure_type": self.scenario.failure_type.value,
            "outcome": self.outcome.value,
            "graceful_degradation": self.graceful_degradation,
            "auto_recovery": self.auto_recovery,
            "manual_intervention_required": self.manual_intervention_required,
            "data_integrity_preserved": self.data_integrity_preserved,
            "tenant_isolation_preserved": self.tenant_isolation_preserved,
            "audit_chain_preserved": self.audit_chain_preserved,
            "governance_preserved": self.governance_preserved,
            "evidence_integrity_preserved": self.evidence_integrity_preserved,
            "recovery_time_seconds": self.recovery_time_seconds,
            "blast_radius_observed": self.blast_radius_observed,
            "unexpected_side_effects": self.unexpected_side_effects,
            "detail": self.detail,
        }


# ── Resilience ──

@dataclass
class SLAValidation:
    """SLA validation against defined thresholds."""
    metric: str = ""
    target: float = 0.0
    actual: float = 0.0
    unit: str = ""
    passed: bool = False
    margin: float = 0.0

    def to_dict(self) -> dict:
        return {
            "metric": self.metric,
            "target": self.target,
            "actual": self.actual,
            "unit": self.unit,
            "passed": self.passed,
            "margin": round(self.margin, 2),
        }


@dataclass
class RecoveryValidation:
    """Recovery validation result."""
    validation_id: str = field(default_factory=lambda: str(uuid4()))
    scenario: str = ""
    recovery_successful: bool = False
    recovery_time_seconds: float = 0.0
    data_loss: bool = False
    state_consistency: bool = False
    audit_continuity: bool = False
    tenant_isolation_maintained: bool = False
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "validation_id": self.validation_id,
            "scenario": self.scenario,
            "recovery_successful": self.recovery_successful,
            "recovery_time_seconds": self.recovery_time_seconds,
            "data_loss": self.data_loss,
            "state_consistency": self.state_consistency,
            "audit_continuity": self.audit_continuity,
            "tenant_isolation_maintained": self.tenant_isolation_maintained,
            "detail": self.detail,
        }


@dataclass
class MultiTenantValidation:
    """Multi-tenant isolation validation under load."""
    validation_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_count: int = 0
    concurrent_load: bool = False
    isolation_breaches: int = 0
    data_leakage_detected: bool = False
    cross_tenant_interference: bool = False
    resource_contention_detected: bool = False
    governance_per_tenant: dict[str, bool] = field(default_factory=dict)
    detail: str = ""

    def isolated(self) -> bool:
        return (self.isolation_breaches == 0
                and not self.data_leakage_detected
                and not self.cross_tenant_interference)

    def to_dict(self) -> dict:
        return {
            "validation_id": self.validation_id,
            "tenant_count": self.tenant_count,
            "concurrent_load": self.concurrent_load,
            "isolation_breaches": self.isolation_breaches,
            "data_leakage_detected": self.data_leakage_detected,
            "cross_tenant_interference": self.cross_tenant_interference,
            "resource_contention_detected": self.resource_contention_detected,
            "governance_per_tenant": self.governance_per_tenant,
            "isolated": self.isolated(),
            "detail": self.detail,
        }


@dataclass
class CapacityAssessment:
    """Capacity planning assessment."""
    assessment_id: str = field(default_factory=lambda: str(uuid4()))
    max_concurrent_tenants: int = 0
    max_concurrent_workflows: int = 0
    max_requests_per_second: float = 0.0
    sustained_throughput_rps: float = 0.0
    burst_capacity_rps: float = 0.0
    degradation_threshold_rps: float = 0.0
    recovery_buffer_pct: float = 20.0
    recommended_headroom_pct: float = 30.0
    memory_per_tenant_mb: float = 0.0
    cpu_per_workflow_pct: float = 0.0
    bottlenecks: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "assessment_id": self.assessment_id,
            "max_concurrent_tenants": self.max_concurrent_tenants,
            "max_concurrent_workflows": self.max_concurrent_workflows,
            "max_requests_per_second": self.max_requests_per_second,
            "sustained_throughput_rps": self.sustained_throughput_rps,
            "burst_capacity_rps": self.burst_capacity_rps,
            "degradation_threshold_rps": self.degradation_threshold_rps,
            "recovery_buffer_pct": self.recovery_buffer_pct,
            "recommended_headroom_pct": self.recommended_headroom_pct,
            "memory_per_tenant_mb": self.memory_per_tenant_mb,
            "cpu_per_workflow_pct": self.cpu_per_workflow_pct,
            "bottlenecks": self.bottlenecks,
            "generated_at": self.generated_at,
        }


# ── Production Readiness ──

@dataclass
class ProductionReadinessAssessment:
    """Complete production readiness assessment."""
    assessment_id: str = field(default_factory=lambda: str(uuid4()))
    overall_grade: ResilienceGrade = ResilienceGrade.UNTESTED
    stress_test_passed: bool = False
    security_assessment_passed: bool = False
    chaos_engineering_passed: bool = False
    recovery_validated: bool = False
    sla_compliant: bool = False
    tenant_isolation_verified: bool = False
    audit_trail_verified: bool = False
    governance_preserved: bool = False
    evidence_integrity_verified: bool = False
    recommendations: list[str] = field(default_factory=list)
    blocking_issues: list[str] = field(default_factory=list)
    certified_by: str = "Synthera Hardening Service"
    certified_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def ready(self) -> bool:
        return (self.overall_grade in (ResilienceGrade.CERTIFIED, ResilienceGrade.RESILIENT)
                and len(self.blocking_issues) == 0)

    def compute_certification_hash(self) -> str:
        """SHA-256 hash of the assessment for provenance."""
        content = (
            f"{self.assessment_id}"
            f"{self.overall_grade.value}"
            f"{self.stress_test_passed}"
            f"{self.security_assessment_passed}"
            f"{self.chaos_engineering_passed}"
            f"{self.recovery_validated}"
            f"{self.sla_compliant}"
            f"{self.tenant_isolation_verified}"
            f"{self.certified_at}"
        )
        return hashlib.sha256(content.encode()).hexdigest()

    def to_dict(self) -> dict:
        return {
            "assessment_id": self.assessment_id,
            "overall_grade": self.overall_grade.value,
            "production_ready": self.ready(),
            "checks": {
                "stress_test": self.stress_test_passed,
                "security_assessment": self.security_assessment_passed,
                "chaos_engineering": self.chaos_engineering_passed,
                "recovery_validated": self.recovery_validated,
                "sla_compliant": self.sla_compliant,
                "tenant_isolation_verified": self.tenant_isolation_verified,
                "audit_trail_verified": self.audit_trail_verified,
                "governance_preserved": self.governance_preserved,
                "evidence_integrity_verified": self.evidence_integrity_verified,
            },
            "recommendations": self.recommendations,
            "blocking_issues": self.blocking_issues,
            "certification_hash": self.compute_certification_hash(),
            "certified_by": self.certified_by,
            "certified_at": self.certified_at,
        }
