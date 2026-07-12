"""Source Health Monitor & Freshness Scoring Engine — VS-0010.

Monitors external source health, tracks availability, response times,
rate limit status, and data freshness. Supports adapter failover
when primary sources are degraded or unavailable.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from uuid import uuid4

from synthera.enterprise.integration import (
    SourceRegistry, ExternalSource, SourceStatus, SourceAdapter,
)


class HealthCheckStatus(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass
class HealthCheckResult:
    check_id: str = field(default_factory=lambda: str(uuid4()))
    source_id: str = ""
    status: HealthCheckStatus = HealthCheckStatus.PASS
    source_status: SourceStatus = SourceStatus.HEALTHY
    response_time_ms: float = 0.0
    error_message: str = ""
    checked_at: datetime = field(default_factory=datetime.utcnow)
    freshness_score: float = 1.0
    consecutive_failures: int = 0

    def to_dict(self) -> dict:
        return {
            "source_id": self.source_id,
            "status": self.status.value,
            "source_status": self.source_status.value,
            "response_time_ms": self.response_time_ms,
            "freshness_score": round(self.freshness_score, 3),
            "consecutive_failures": self.consecutive_failures,
            "checked_at": self.checked_at.isoformat(),
        }


@dataclass
class SourceHealthReport:
    report_id: str = field(default_factory=lambda: str(uuid4()))
    total_sources: int = 0
    healthy: int = 0
    degraded: int = 0
    unavailable: int = 0
    average_freshness: float = 0.0
    results: list[HealthCheckResult] = field(default_factory=list)
    generated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "total_sources": self.total_sources,
            "healthy": self.healthy,
            "degraded": self.degraded,
            "unavailable": self.unavailable,
            "average_freshness": round(self.average_freshness, 3),
            "generated_at": self.generated_at.isoformat(),
        }


class SourceHealthMonitor:
    """Monitors external source health and tracks availability over time.

    Features:
    - Health check scheduling
    - Consecutive failure tracking
    - Auto-degradation after threshold failures
    - Response time tracking
    - Freshness scoring
    """

    MAX_CONSECUTIVE_FAILURES = 3
    DEGRADE_THRESHOLD_MS = 5000  # 5 seconds

    def __init__(self, source_registry: SourceRegistry):
        self._registry = source_registry
        self._results: list[HealthCheckResult] = []
        self._failure_counts: dict[str, int] = {}

    def check_source(self, source_id: str) -> HealthCheckResult:
        """Run a health check on a single source."""
        source = self._registry.get(source_id)

        try:
            adapter = self._registry.get_adapter(source_id)
            adapter_status = adapter.health_check()

            # Simulate response time (in production: actual HTTP timing)
            response_time = 150.0  # ms simulated

            freshness = source.freshness_score()

            result = HealthCheckResult(
                source_id=source_id,
                status=HealthCheckStatus.PASS if adapter_status == SourceStatus.HEALTHY else HealthCheckStatus.WARN,
                source_status=adapter_status,
                response_time_ms=response_time,
                freshness_score=freshness,
                consecutive_failures=self._failure_counts.get(source_id, 0),
            )

            # Track failures
            if adapter_status != SourceStatus.HEALTHY:
                self._failure_counts[source_id] = self._failure_counts.get(source_id, 0) + 1
            else:
                self._failure_counts[source_id] = 0

            # Auto-degrade after consecutive failures
            if self._failure_counts.get(source_id, 0) >= self.MAX_CONSECUTIVE_FAILURES:
                source.status = SourceStatus.DEGRADED
                result.status = HealthCheckStatus.WARN

            source.status = adapter_status

        except Exception as e:
            self._failure_counts[source_id] = self._failure_counts.get(source_id, 0) + 1
            result = HealthCheckResult(
                source_id=source_id,
                status=HealthCheckStatus.FAIL,
                source_status=SourceStatus.UNAVAILABLE,
                error_message=str(e),
                freshness_score=source.freshness_score(),
                consecutive_failures=self._failure_counts[source_id],
            )
            if self._failure_counts[source_id] >= self.MAX_CONSECUTIVE_FAILURES:
                source.status = SourceStatus.UNAVAILABLE

        self._results.append(result)
        return result

    def check_all(self) -> SourceHealthReport:
        """Run health checks on all registered sources."""
        results = []
        for source_id in self._registry._sources:
            try:
                r = self.check_source(source_id)
                results.append(r)
            except Exception:
                pass  # isolated failure

        healthy = sum(1 for r in results if r.source_status == SourceStatus.HEALTHY)
        degraded = sum(1 for r in results if r.source_status == SourceStatus.DEGRADED)
        unavailable = sum(1 for r in results if r.source_status == SourceStatus.UNAVAILABLE)
        avg_freshness = (
            sum(r.freshness_score for r in results) / max(len(results), 1)
        )

        return SourceHealthReport(
            total_sources=len(results),
            healthy=healthy,
            degraded=degraded,
            unavailable=unavailable,
            average_freshness=avg_freshness,
            results=results,
        )

    def get_source_health(self, source_id: str) -> HealthCheckResult | None:
        results = [r for r in self._results if r.source_id == source_id]
        return results[-1] if results else None


class FreshnessScoringEngine:
    """Scores data freshness for external sources.

    Freshness = 1.0 when just synced, decays linearly to 0.0 at the
    freshness threshold. Sources past their threshold are considered stale.
    """

    def __init__(self, source_registry: SourceRegistry):
        self._registry = source_registry

    def score(self, source_id: str) -> float:
        source = self._registry.get(source_id)
        return source.freshness_score()

    def score_all(self) -> dict[str, float]:
        return {
            sid: source.freshness_score()
            for sid, source in self._registry._sources.items()
        }

    def get_stale_sources(self) -> list[ExternalSource]:
        return [s for s in self._registry._sources.values() if not s.is_fresh()]

    def get_freshest(self, n: int = 5) -> list[tuple[str, float]]:
        scored = [(sid, s.freshness_score()) for sid, s in self._registry._sources.items()]
        return sorted(scored, key=lambda x: x[1], reverse=True)[:n]


class AdapterFailoverEngine:
    """Manages adapter failover when primary sources are unavailable.

    When a source is degraded or unavailable, failover can route to
    alternative sources in the same domain (e.g., PubMed → Europe PMC).
    """

    FAILOVER_MAP = {
        "pubmed": ["europe_pmc", "crossref"],
        "europe_pmc": ["pubmed", "crossref"],
        "crossref": ["pubmed", "europe_pmc"],
        "chembl": ["pubchem", "drugbank"],
        "pubchem": ["chembl", "drugbank"],
        "clinicaltrials_gov": ["ictrp"],
        "ictrp": ["clinicaltrials_gov"],
        "faers": ["eudravigilance"],
        "eudravigilance": ["faers"],
    }

    def __init__(self, source_registry: SourceRegistry,
                 health_monitor: SourceHealthMonitor):
        self._registry = source_registry
        self._health = health_monitor

    def get_failover(self, source_id: str) -> str | None:
        """Get the best available failover source for a given source."""
        alternatives = self.FAILOVER_MAP.get(source_id, [])
        for alt in alternatives:
            try:
                health = self._health.get_source_health(alt)
                if health and health.source_status == SourceStatus.HEALTHY:
                    return alt
            except Exception:
                continue
        return None

    def is_failover_needed(self, source_id: str) -> bool:
        health = self._health.get_source_health(source_id)
        if health is None:
            return True
        return health.source_status in (SourceStatus.UNAVAILABLE, SourceStatus.DEGRADED)

    def get_failover_chain(self, source_id: str) -> list[str]:
        """Get the full failover chain (primary + alternatives in order)."""
        chain = [source_id]
        alternatives = self.FAILOVER_MAP.get(source_id, [])
        chain.extend(alternatives)
        return chain
