"""Synthera Organizational Memory and Learning Layer — MISSION-M10.

Institutional memory: preserves, indexes, retrieves, and applies prior
organizational experience across missions. Transforms individual mission
experience into reusable organizational knowledge.

Principle: Organizations become intelligent when experience survives
          the people who created it.
"""

from .memory_types import (
    MemoryCategory, MemoryStage,
    MemoryRecord, ExtractedPattern, DecisionPrecedent,
    FailureRecord, LearningInsight,
    RetrievalStrategy, KeywordRetrieval,
)
from .memory_modules import (
    MemoryStore, PatternExtractor, SimilarityEngine,
    FailureLibrary, LearningEngine,
)
from .memory_service import MemoryService

__all__ = [
    "MemoryCategory", "MemoryStage",
    "MemoryRecord", "ExtractedPattern", "DecisionPrecedent",
    "FailureRecord", "LearningInsight",
    "RetrievalStrategy", "KeywordRetrieval",
    "MemoryStore", "PatternExtractor", "SimilarityEngine",
    "FailureLibrary", "LearningEngine",
    "MemoryService",
]
