"""Synthera Specialist Workforce Layer — MISSION-M9.

Workforce model: transforms specialist capabilities into governed
organizational members that can be added, upgraded, replaced,
retired, or evolved independently of the rest of the organization.

Principle: Organizations scale by adding specialists.
"""

from .workforce_types import (
    LifecycleStage, SkillCategory, CompatibilityStatus,
    Skill, SpecialistDefinition, CompatibilityCheck,
    WorkforceCatalog, LifecycleRecord, VALID_TRANSITIONS,
)
from .workforce_modules import (
    CapabilityRegistry, LifecycleManager, WorkforceCatalogManager,
)
from .workforce_service import WorkforceService

__all__ = [
    "LifecycleStage", "SkillCategory", "CompatibilityStatus",
    "Skill", "SpecialistDefinition", "CompatibilityCheck",
    "WorkforceCatalog", "LifecycleRecord", "VALID_TRANSITIONS",
    "CapabilityRegistry", "LifecycleManager", "WorkforceCatalogManager",
    "WorkforceService",
]
