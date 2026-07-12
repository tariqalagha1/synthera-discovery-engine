"""Organizational Memory Types — memory records, patterns, precedents, learning.

Institutional memory of Synthera: preserves, indexes, retrieves, and
applies prior organizational experience across missions.

Additive memory growth, versioned memory schemas, pluggable retrieval
engines, replaceable learning strategies, immutable historical records.

Memory supports the organization by preserving experience.
It does NOT create work, execute work, or make decisions.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


# ── Memory Types ──

class MemoryCategory(str, Enum):
    MISSION = "MISSION"
    DECISION = "DECISION"
    ARTIFACT = "ARTIFACT"
    FAILURE = "FAILURE"
    INTERVENTION = "INTERVENTION"
    PATTERN = "PATTERN"
    LESSON = "LESSON"


class MemoryStage(str, Enum):
    CAPTURED = "CAPTURED"
    NORMALIZED = "NORMALIZED"
    INDEXED = "INDEXED"
    LINKED = "LINKED"
    RETRIEVED = "RETRIEVED"


# ── Memory Record ──

@dataclass
class MemoryRecord:
    """A single immutable record in organizational memory."""
    record_id: str = field(default_factory=lambda: str(uuid4()))
    category: MemoryCategory = MemoryCategory.MISSION
    stage: MemoryStage = MemoryStage.CAPTURED
    mission_id: str = ""
    title: str = ""
    summary: str = ""
    mission_class: str = ""
    target_molecule: str = ""
    target_indication: str = ""
    domains_used: list[str] = field(default_factory=list)
    specialist_count: int = 0
    outcome: str = ""
    committee_decision: str = ""
    executive_decision: str = ""
    key_findings: list[str] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    lessons_learned: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    captured_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    provenance_hash: str = ""

    def compute_provenance(self) -> str:
        content = f"{self.record_id}{self.mission_id}{self.title}{self.captured_at}"
        self.provenance_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.provenance_hash

    def advance_stage(self, stage: MemoryStage) -> None:
        self.stage = stage

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "category": self.category.value,
            "stage": self.stage.value,
            "mission_id": self.mission_id,
            "title": self.title,
            "summary": self.summary,
            "mission_class": self.mission_class,
            "target_molecule": self.target_molecule,
            "target_indication": self.target_indication,
            "domains_used": self.domains_used,
            "specialist_count": self.specialist_count,
            "outcome": self.outcome,
            "committee_decision": self.committee_decision,
            "executive_decision": self.executive_decision,
            "key_findings": self.key_findings,
            "contradictions": self.contradictions,
            "failures": self.failures,
            "lessons_learned": self.lessons_learned,
            "tags": self.tags,
            "captured_at": self.captured_at,
            "provenance_hash": self.provenance_hash,
        }


# ── Pattern ──

@dataclass
class ExtractedPattern:
    """A reusable pattern extracted from organizational memory."""
    pattern_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    category: str = ""  # e.g., "workflow", "failure", "success"
    source_mission_ids: list[str] = field(default_factory=list)
    occurrence_count: int = 0
    applicable_mission_classes: list[str] = field(default_factory=list)
    applicable_domains: list[str] = field(default_factory=list)
    success_rate: float = 0.0
    extracted_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "pattern_id": self.pattern_id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "source_mission_ids": self.source_mission_ids,
            "occurrence_count": self.occurrence_count,
            "applicable_mission_classes": self.applicable_mission_classes,
            "applicable_domains": self.applicable_domains,
            "success_rate": self.success_rate,
            "extracted_at": self.extracted_at,
        }


# ── Decision Precedent ──

@dataclass
class DecisionPrecedent:
    """A prior decision that can inform future decisions."""
    precedent_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    decision_type: str = ""  # committee, executive, supervisor
    decision: str = ""
    context: str = ""
    rationale: str = ""
    outcome: str = ""
    similarity_keywords: list[str] = field(default_factory=list)
    recorded_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "precedent_id": self.precedent_id,
            "mission_id": self.mission_id,
            "decision_type": self.decision_type,
            "decision": self.decision,
            "context": self.context,
            "rationale": self.rationale,
            "outcome": self.outcome,
            "similarity_keywords": self.similarity_keywords,
            "recorded_at": self.recorded_at,
        }


# ── Failure Record ──

@dataclass
class FailureRecord:
    """A recorded failure with analysis and prevention guidance."""
    failure_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    category: str = ""
    description: str = ""
    root_cause: str = ""
    impact: str = ""
    prevention: str = ""
    domain: str = ""
    severity: str = "MEDIUM"
    occurred_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "failure_id": self.failure_id,
            "mission_id": self.mission_id,
            "category": self.category,
            "description": self.description,
            "root_cause": self.root_cause,
            "impact": self.impact,
            "prevention": self.prevention,
            "domain": self.domain,
            "severity": self.severity,
            "occurred_at": self.occurred_at,
        }


# ── Learning Insight ──

@dataclass
class LearningInsight:
    """An organizational learning insight derived from memory."""
    insight_id: str = field(default_factory=lambda: str(uuid4()))
    category: str = ""
    insight: str = ""
    evidence_count: int = 0
    confidence: float = 0.0
    actionable: bool = False
    recommendation: str = ""
    derived_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "insight_id": self.insight_id,
            "category": self.category,
            "insight": self.insight,
            "evidence_count": self.evidence_count,
            "confidence": self.confidence,
            "actionable": self.actionable,
            "recommendation": self.recommendation,
            "derived_at": self.derived_at,
        }


# ── Retrieval Strategy (pluggable) ──

class RetrievalStrategy(ABC):
    """Abstract retrieval strategy — pluggable search algorithm."""

    @abstractmethod
    def retrieve(self, query: str, records: list[MemoryRecord],
                 limit: int = 10) -> list[MemoryRecord]:
        """Retrieve relevant memory records for a query."""
        ...


class KeywordRetrieval(RetrievalStrategy):
    """Keyword-based retrieval — matches query terms against record content."""

    def retrieve(self, query: str, records: list[MemoryRecord],
                 limit: int = 10) -> list[MemoryRecord]:
        terms = query.lower().split()
        scored = []
        for r in records:
            text = f"{r.title} {r.summary} {r.mission_class} "
            text += " ".join(r.tags) + " " + " ".join(r.key_findings)
            text = text.lower()
            score = sum(1 for t in terms if t in text)
            if score > 0:
                scored.append((score, r))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [r for _, r in scored[:limit]]
