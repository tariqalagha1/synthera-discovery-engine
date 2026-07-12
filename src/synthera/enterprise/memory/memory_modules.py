"""Organizational Memory Modules — store, patterns, similarity, failure library, learning.

Institutional memory: captures mission experience, extracts reusable
patterns, finds similar prior missions, preserves failure knowledge,
and generates organizational learning insights.

Additive memory growth, immutable historical records,
pluggable retrieval, replaceable learning strategies.

Memory supports the organization by preserving experience.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from .memory_types import (
    MemoryCategory, MemoryStage,
    MemoryRecord, ExtractedPattern, DecisionPrecedent,
    FailureRecord, LearningInsight,
    RetrievalStrategy, KeywordRetrieval,
)


# ── Memory Store ──

class MemoryStore:
    """Immutable, additive organizational memory store.

    Captures, indexes, and retrieves mission experiences.
    Memory is append-only — records are never deleted, only added.
    """

    def __init__(self):
        self._records: dict[str, MemoryRecord] = {}
        self._by_mission: dict[str, list[str]] = {}
        self._by_class: dict[str, list[str]] = {}
        self._by_molecule: dict[str, list[str]] = {}
        self._by_tag: dict[str, list[str]] = {}
        self._by_category: dict[str, list[str]] = {}

    # ── Capture ──

    def capture(self, record: MemoryRecord) -> MemoryRecord:
        """Capture a mission experience into organizational memory.

        Memory is additive — records accumulate, never overwritten.
        """
        record.compute_provenance()
        record.advance_stage(MemoryStage.CAPTURED)
        self._records[record.record_id] = record

        # Index
        self._index(record.mission_id, self._by_mission, record.record_id)
        self._index(record.mission_class, self._by_class, record.record_id)
        self._index(record.target_molecule, self._by_molecule, record.record_id)
        for tag in record.tags:
            self._index(tag, self._by_tag, record.record_id)
        self._index(record.category.value, self._by_category, record.record_id)

        record.advance_stage(MemoryStage.INDEXED)
        return record

    def capture_mission(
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
        """Capture a complete mission into memory in one call."""
        record = MemoryRecord(
            category=MemoryCategory.MISSION,
            mission_id=mission_id,
            title=title,
            mission_class=mission_class,
            target_molecule=target_molecule,
            target_indication=target_indication,
            domains_used=domains_used or [],
            specialist_count=len(domains_used) if domains_used else 0,
            outcome=outcome,
            committee_decision=committee_decision,
            executive_decision=executive_decision,
            key_findings=key_findings or [],
            contradictions=contradictions or [],
            failures=failures or [],
            lessons_learned=lessons or [],
            tags=tags or [],
        )
        return self.capture(record)

    def capture_failure(
        self, mission_id: str, category: str, description: str,
        root_cause: str = "", prevention: str = "", domain: str = "",
    ) -> MemoryRecord:
        """Capture a failure into organizational memory."""
        record = MemoryRecord(
            category=MemoryCategory.FAILURE,
            mission_id=mission_id,
            title=f"Failure: {category}",
            summary=description,
            failures=[description],
            lessons_learned=[prevention] if prevention else [],
            tags=[category, "failure", domain] if domain else [category, "failure"],
        )
        return self.capture(record)

    def capture_decision(
        self, mission_id: str, decision_type: str, decision: str,
        rationale: str = "",
    ) -> MemoryRecord:
        """Capture a decision into organizational memory."""
        record = MemoryRecord(
            category=MemoryCategory.DECISION,
            mission_id=mission_id,
            title=f"{decision_type}: {decision}",
            summary=rationale,
            tags=[decision_type, decision],
        )
        return self.capture(record)

    # ── Retrieval ──

    def search(self, query: str,
               strategy: RetrievalStrategy | None = None,
               limit: int = 10) -> list[MemoryRecord]:
        """Search organizational memory.

        Args:
            query: Search query
            strategy: Retrieval strategy (default: keyword)
            limit: Max results

        Returns:
            Matching MemoryRecords
        """
        strat = strategy or KeywordRetrieval()
        results = strat.retrieve(query, list(self._records.values()), limit)
        for r in results:
            r.advance_stage(MemoryStage.RETRIEVED)
        return results

    def find_by_mission(self, mission_id: str) -> list[MemoryRecord]:
        ids = self._by_mission.get(mission_id, [])
        return [self._records[i] for i in ids if i in self._records]

    def find_by_class(self, mission_class: str) -> list[MemoryRecord]:
        ids = self._by_class.get(mission_class, [])
        return [self._records[i] for i in ids if i in self._records]

    def find_by_molecule(self, molecule: str) -> list[MemoryRecord]:
        ids = self._by_molecule.get(molecule, [])
        return [self._records[i] for i in ids if i in self._records]

    def find_by_tag(self, tag: str) -> list[MemoryRecord]:
        ids = self._by_tag.get(tag, [])
        return [self._records[i] for i in ids if i in self._records]

    def find_similar(self, mission_class: str, molecule: str = "",
                     tags: list[str] | None = None) -> list[MemoryRecord]:
        """Find missions similar to the given parameters."""
        candidates = set()

        # Same class
        for rid in self._by_class.get(mission_class, []):
            candidates.add(rid)

        # Same molecule
        if molecule:
            for rid in self._by_molecule.get(molecule, []):
                candidates.add(rid)

        # Same tags
        if tags:
            for tag in tags:
                for rid in self._by_tag.get(tag, []):
                    candidates.add(rid)

        return [self._records[rid] for rid in candidates if rid in self._records]

    def get_stats(self) -> dict:
        """Get memory store statistics."""
        return {
            "total_records": len(self._records),
            "by_category": {k: len(v) for k, v in self._by_category.items()},
            "by_class": {k: len(v) for k, v in self._by_class.items()},
            "unique_molecules": len(self._by_molecule),
            "unique_tags": len(self._by_tag),
        }

    # ── Internal ──

    def _index(self, key: str, index: dict[str, list[str]],
               record_id: str) -> None:
        if key:
            if key not in index:
                index[key] = []
            if record_id not in index[key]:
                index[key].append(record_id)


# ── Pattern Extractor ──

class PatternExtractor:
    """Extracts reusable patterns from organizational memory.

    Identifies recurring patterns across missions — successful workflows,
    common failure modes, effective intervention types, and domain combinations.
    """

    def extract_patterns(self, records: list[MemoryRecord]) -> list[ExtractedPattern]:
        """Extract patterns from a set of memory records."""
        patterns: list[ExtractedPattern] = []

        # Pattern: mission class frequency
        class_counts: dict[str, int] = {}
        for r in records:
            cls = r.mission_class
            if cls:
                class_counts[cls] = class_counts.get(cls, 0) + 1

        for cls, count in class_counts.items():
            if count >= 2:
                patterns.append(ExtractedPattern(
                    name=f"Recurring mission: {cls}",
                    description=f"Mission class '{cls}' has been executed {count} times",
                    category="mission_frequency",
                    source_mission_ids=[r.mission_id for r in records if r.mission_class == cls],
                    occurrence_count=count,
                    applicable_mission_classes=[cls],
                ))

        # Pattern: successful outcomes
        successes = [r for r in records if r.outcome == "COMPLETED"]
        if successes:
            success_rate = len(successes) / max(len(records), 1) * 100
            patterns.append(ExtractedPattern(
                name="Mission success pattern",
                description=f"Overall mission success rate: {success_rate:.0f}%",
                category="success",
                source_mission_ids=[r.mission_id for r in successes],
                occurrence_count=len(successes),
                success_rate=success_rate,
            ))

        # Pattern: common domains
        domain_counts: dict[str, int] = {}
        for r in records:
            for d in r.domains_used:
                domain_counts[d] = domain_counts.get(d, 0) + 1

        for domain, count in domain_counts.items():
            if count >= 2:
                patterns.append(ExtractedPattern(
                    name=f"Domain: {domain}",
                    description=f"Domain '{domain}' used in {count} missions",
                    category="domain_usage",
                    occurrence_count=count,
                    applicable_domains=[domain],
                ))

        return patterns

    def extract_failure_patterns(self,
                                 failures: list[FailureRecord]) -> list[ExtractedPattern]:
        """Extract patterns from failure records."""
        patterns: list[ExtractedPattern] = []
        cat_counts: dict[str, int] = {}
        for f in failures:
            cat_counts[f.category] = cat_counts.get(f.category, 0) + 1

        for cat, count in cat_counts.items():
            patterns.append(ExtractedPattern(
                name=f"Failure pattern: {cat}",
                description=f"Failure category '{cat}' occurred {count} times",
                category="failure",
                occurrence_count=count,
            ))
        return patterns


# ── Similarity Engine ──

class SimilarityEngine:
    """Finds similar prior missions and decision precedents.

    Enables the organization to learn from experience by finding
    relevant prior missions, decisions, and outcomes.
    """

    def __init__(self, store: MemoryStore):
        self.store = store

    def find_similar_missions(
        self, mission_class: str, molecule: str = "",
        tags: list[str] | None = None, limit: int = 5,
    ) -> list[dict]:
        records = self.store.find_similar(mission_class, molecule, tags)
        return [r.to_dict() for r in records[:limit]]

    def find_precedents(
        self, decision_type: str, context_keywords: list[str] | None = None,
    ) -> list[dict]:
        """Find relevant decision precedents."""
        # Search for decision records matching the type
        query = f"{decision_type} {' '.join(context_keywords or [])}"
        records = self.store.search(query)
        precedents = []
        for r in records:
            if r.category == MemoryCategory.DECISION:
                precedents.append(DecisionPrecedent(
                    mission_id=r.mission_id,
                    decision_type=decision_type,
                    decision=r.tags[-1] if len(r.tags) > 1 else "",
                    context=r.summary,
                    outcome=r.outcome,
                    similarity_keywords=context_keywords or [],
                ))
        return [p.to_dict() for p in precedents[:5]]

    def recommend_domains(
        self, mission_class: str, molecule: str = "",
    ) -> list[str]:
        """Recommend specialist domains based on similar prior missions."""
        records = self.store.find_similar(mission_class, molecule)
        domain_counts: dict[str, int] = {}
        for r in records:
            for d in r.domains_used:
                domain_counts[d] = domain_counts.get(d, 0) + 1
        return sorted(domain_counts, key=domain_counts.get, reverse=True)[:7]


# ── Failure Library ──

class FailureLibrary:
    """Catalogs and analyzes failures for prevention.

    Preserves failure knowledge so the organization never repeats
    the same mistakes. Every failure is a learning opportunity.
    """

    def __init__(self):
        self._failures: dict[str, FailureRecord] = {}

    def record(self, failure: FailureRecord) -> FailureRecord:
        self._failures[failure.failure_id] = failure
        return failure

    def record_failure(
        self, mission_id: str, category: str, description: str,
        root_cause: str = "", prevention: str = "", domain: str = "",
        severity: str = "MEDIUM",
    ) -> FailureRecord:
        fr = FailureRecord(
            mission_id=mission_id,
            category=category,
            description=description,
            root_cause=root_cause,
            prevention=prevention,
            domain=domain,
            severity=severity,
        )
        return self.record(fr)

    def find_by_category(self, category: str) -> list[dict]:
        return [f.to_dict() for f in self._failures.values()
                if f.category == category]

    def find_by_domain(self, domain: str) -> list[dict]:
        return [f.to_dict() for f in self._failures.values()
                if f.domain == domain]

    def get_prevention_for(self, domain: str) -> list[str]:
        """Get prevention guidance for a domain based on prior failures."""
        return [
            f.prevention for f in self._failures.values()
            if f.domain == domain and f.prevention
        ]

    def get_stats(self) -> dict:
        cats: dict[str, int] = {}
        sevs: dict[str, int] = {}
        for f in self._failures.values():
            cats[f.category] = cats.get(f.category, 0) + 1
            sevs[f.severity] = sevs.get(f.severity, 0) + 1
        return {
            "total_failures": len(self._failures),
            "by_category": cats,
            "by_severity": sevs,
        }


# ── Learning Engine ──

class LearningEngine:
    """Generates organizational learning insights from memory.

    Analyzes accumulated experience to produce actionable
    recommendations that improve future mission execution.
    """

    def __init__(self, store: MemoryStore, failures: FailureLibrary,
                 extractor: PatternExtractor):
        self.store = store
        self.failures = failures
        self.extractor = extractor

    def generate_insights(self) -> list[LearningInsight]:
        """Generate organizational learning insights."""
        insights: list[LearningInsight] = []
        records = list(self.store._records.values())

        if not records:
            return insights

        # Completion rate insight
        completed = sum(1 for r in records
                        if r.category == MemoryCategory.MISSION
                        and r.outcome == "COMPLETED")
        total_missions = sum(1 for r in records
                             if r.category == MemoryCategory.MISSION)
        if total_missions > 0:
            rate = completed / total_missions * 100
            insights.append(LearningInsight(
                category="performance",
                insight=f"Mission completion rate: {rate:.0f}% ({completed}/{total_missions})",
                evidence_count=total_missions,
                confidence=min(rate / 100, 0.95),
                actionable=rate < 80,
                recommendation="Review failure patterns to improve completion rate" if rate < 80
                else "Completion rate is healthy",
            ))

        # Failure prevention insight
        failure_count = len(self.failures._failures)
        if failure_count > 0:
            top_cat = max(
                self.failures.get_stats()["by_category"].items(),
                key=lambda x: x[1],
            )[0] if self.failures.get_stats()["by_category"] else ""
            insights.append(LearningInsight(
                category="failure_prevention",
                insight=f"Most common failure category: {top_cat} ({failure_count} total failures)",
                evidence_count=failure_count,
                confidence=0.85,
                actionable=True,
                recommendation=f"Prioritize prevention for '{top_cat}' failures",
            ))

        # Domain expertise insight
        domain_counts: dict[str, int] = {}
        for r in records:
            for d in r.domains_used:
                domain_counts[d] = domain_counts.get(d, 0) + 1

        if domain_counts:
            top_domain = max(domain_counts, key=domain_counts.get)
            insights.append(LearningInsight(
                category="expertise",
                insight=f"Most utilized domain: {top_domain} ({domain_counts[top_domain]} missions)",
                evidence_count=domain_counts[top_domain],
                confidence=0.9,
                actionable=False,
                recommendation=f"Continue investing in {top_domain} expertise",
            ))

        return insights

    def generate_failure_prevention_report(self) -> dict:
        """Generate a failure prevention report from organizational memory."""
        fstats = self.failures.get_stats()
        patterns = self.extractor.extract_failure_patterns(
            list(self.failures._failures.values()),
        )

        return {
            "report_type": "FAILURE_PREVENTION_REPORT",
            "failure_stats": fstats,
            "patterns": [p.to_dict() for p in patterns],
            "prevention_guidance": {
                d: self.failures.get_prevention_for(d)
                for d in set(f.domain for f in self.failures._failures.values())
            },
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
