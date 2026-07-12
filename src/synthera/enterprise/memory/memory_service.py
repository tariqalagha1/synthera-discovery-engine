"""Memory Service — organizational memory orchestrator (Pattern I).

Orchestrates the complete organizational memory layer:
1. Memory Store — captures, indexes, retrieves mission experience
2. Pattern Extractor — extracts reusable patterns from memory
3. Similarity Engine — finds similar prior missions and precedents
4. Failure Library — catalogs failures for prevention
5. Learning Engine — generates actionable organizational insights

Additive memory growth, immutable historical records,
pluggable retrieval engines.

Memory supports the organization by preserving experience.

Principle: Organizations become intelligent when experience survives
          the people who created it.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .memory_types import (
    MemoryCategory, MemoryRecord, ExtractedPattern,
    FailureRecord, LearningInsight, RetrievalStrategy,
)
from .memory_modules import (
    MemoryStore, PatternExtractor, SimilarityEngine,
    FailureLibrary, LearningEngine,
)


class MemoryService:
    """Organizational Memory and Learning Layer.

    Preserves, indexes, retrieves, and applies prior organizational
    experience across missions. Transforms individual mission experience
    into reusable organizational knowledge.

    The organization improves because it remembers.

    Principle: Organizations become intelligent when experience survives
              the people who created it.
    """

    def __init__(self, retrieval: RetrievalStrategy | None = None):
        self.store = MemoryStore()
        self.extractor = PatternExtractor()
        self.similarity = SimilarityEngine(self.store)
        self.failures = FailureLibrary()
        self.learning = LearningEngine(self.store, self.failures, self.extractor)
        self.retrieval = retrieval
        self._audit_log: list[dict] = []

    # ── Memory Capture ──

    def remember_mission(
        self,
        mission_id: str,
        title: str,
        mission_class: str,
        target_molecule: str = "",
        target_indication: str = "",
        domains_used: list[str] | None = None,
        outcome: str = "COMPLETED",
        committee_decision: str = "",
        executive_decision: str = "",
        key_findings: list[str] | None = None,
        contradictions: list[str] | None = None,
        failures: list[str] | None = None,
        lessons: list[str] | None = None,
        tags: list[str] | None = None,
    ) -> MemoryRecord:
        """Remember a completed mission — capture into organizational memory."""
        record = self.store.capture_mission(
            mission_id=mission_id,
            title=title,
            mission_class=mission_class,
            target_molecule=target_molecule,
            target_indication=target_indication,
            domains_used=domains_used,
            outcome=outcome,
            committee_decision=committee_decision,
            executive_decision=executive_decision,
            key_findings=key_findings,
            contradictions=contradictions,
            failures=failures,
            lessons=lessons,
            tags=tags,
        )
        self._audit("mission_remembered", {
            "mission_id": mission_id,
            "mission_class": mission_class,
        })
        return record

    def remember_failure(
        self, mission_id: str, category: str, description: str,
        root_cause: str = "", prevention: str = "", domain: str = "",
    ) -> MemoryRecord:
        """Remember a failure — so it's never repeated."""
        record = self.store.capture_failure(
            mission_id, category, description, root_cause, prevention, domain,
        )
        self.failures.record_failure(
            mission_id, category, description, root_cause, prevention, domain,
        )
        self._audit("failure_remembered", {
            "mission_id": mission_id,
            "category": category,
        })
        return record

    def remember_decision(
        self, mission_id: str, decision_type: str, decision: str,
        rationale: str = "",
    ) -> MemoryRecord:
        """Remember a decision — for future precedent."""
        record = self.store.capture_decision(
            mission_id, decision_type, decision, rationale,
        )
        self._audit("decision_remembered", {
            "mission_id": mission_id,
            "decision_type": decision_type,
        })
        return record

    # ── Memory Retrieval ──

    def recall(self, query: str, limit: int = 10) -> list[dict]:
        """Search organizational memory."""
        records = self.store.search(query, self.retrieval, limit)
        return [r.to_dict() for r in records]

    def find_similar_missions(
        self, mission_class: str, molecule: str = "",
        tags: list[str] | None = None,
    ) -> list[dict]:
        """Find similar prior missions."""
        return self.similarity.find_similar_missions(
            mission_class, molecule, tags,
        )

    def find_precedents(
        self, decision_type: str, keywords: list[str] | None = None,
    ) -> list[dict]:
        """Find relevant decision precedents."""
        return self.similarity.find_precedents(decision_type, keywords)

    def recommend_domains(
        self, mission_class: str, molecule: str = "",
    ) -> list[str]:
        """Recommend specialist domains based on prior experience."""
        return self.similarity.recommend_domains(mission_class, molecule)

    # ── Patterns & Learning ──

    def extract_patterns(self) -> list[dict]:
        """Extract reusable patterns from organizational memory."""
        records = list(self.store._records.values())
        patterns = self.extractor.extract_patterns(records)
        return [p.to_dict() for p in patterns]

    def generate_insights(self) -> list[dict]:
        """Generate organizational learning insights."""
        insights = self.learning.generate_insights()
        return [i.to_dict() for i in insights]

    def get_failure_prevention_report(self) -> dict:
        """Generate a failure prevention report."""
        return self.learning.generate_failure_prevention_report()

    def get_memory_stats(self) -> dict:
        return self.store.get_stats()

    def get_failure_stats(self) -> dict:
        return self.failures.get_stats()

    # ── Certification ──

    def generate_certification(self) -> dict:
        content = (
            f"MEMORY"
            f"{datetime.now(timezone.utc).isoformat()}"
            f"{self.store.get_stats()['total_records']}"
        )
        return {
            "component": "MEMORY_LAYER",
            "status": "CERTIFIED",
            "total_records": self.store.get_stats()["total_records"],
            "failures_cataloged": self.failures.get_stats()["total_failures"],
            "retrieval_strategy": "KeywordRetrieval",
            "memory_categories": len(MemoryCategory),
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "Organizations become intelligent when experience survives the people who created it.",
        }

    # ── Internal ──

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
