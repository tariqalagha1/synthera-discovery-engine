"""Workforce Types — specialist lifecycle, skills, compatibility, catalog.

Workforce layer of Synthera: transforms specialist capabilities into
governed organizational members with full lifecycles. Specialists
can be added, upgraded, replaced, retired, or evolved independently.

Plugin architecture, contract-first integration, versioned interfaces,
additive capability evolution, backward compatibility.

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


# ── Lifecycle Stages ──

class LifecycleStage(str, Enum):
    DISCOVERED = "DISCOVERED"
    REGISTERED = "REGISTERED"
    CERTIFIED = "CERTIFIED"
    DEPLOYED = "DEPLOYED"
    UPGRADING = "UPGRADING"
    DEPRECATED = "DEPRECATED"
    RETIRED = "RETIRED"
    FAILED = "FAILED"


VALID_TRANSITIONS: dict[LifecycleStage, set[LifecycleStage]] = {
    LifecycleStage.DISCOVERED: {LifecycleStage.REGISTERED, LifecycleStage.FAILED},
    LifecycleStage.REGISTERED: {LifecycleStage.CERTIFIED, LifecycleStage.FAILED},
    LifecycleStage.CERTIFIED: {LifecycleStage.DEPLOYED, LifecycleStage.FAILED},
    LifecycleStage.DEPLOYED: {LifecycleStage.UPGRADING, LifecycleStage.DEPRECATED, LifecycleStage.FAILED},
    LifecycleStage.UPGRADING: {LifecycleStage.DEPLOYED, LifecycleStage.DEPRECATED, LifecycleStage.FAILED},
    LifecycleStage.DEPRECATED: {LifecycleStage.RETIRED},
    LifecycleStage.RETIRED: set(),
    LifecycleStage.FAILED: {LifecycleStage.REGISTERED},
}


class SkillCategory(str, Enum):
    SCIENTIFIC = "SCIENTIFIC"
    COMPUTATIONAL = "COMPUTATIONAL"
    ANALYTICAL = "ANALYTICAL"
    REGULATORY = "REGULATORY"
    GOVERNANCE = "GOVERNANCE"


class CompatibilityStatus(str, Enum):
    COMPATIBLE = "COMPATIBLE"
    INCOMPATIBLE = "INCOMPATIBLE"
    REQUIRES_UPGRADE = "REQUIRES_UPGRADE"
    UNKNOWN = "UNKNOWN"


# ── Skill Declaration ──

@dataclass
class Skill:
    """A declared skill/capability of a specialist."""
    skill_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    description: str = ""
    category: SkillCategory = SkillCategory.SCIENTIFIC
    version: str = "1.0.0"
    proficiency: float = 1.0  # 0-1 proficiency level
    input_artifacts: list[str] = field(default_factory=list)
    output_artifacts: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "skill_id": self.skill_id,
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "version": self.version,
            "proficiency": self.proficiency,
            "input_artifacts": self.input_artifacts,
            "output_artifacts": self.output_artifacts,
        }


# ── Specialist Definition ──

@dataclass
class SpecialistDefinition:
    """Complete definition of a workforce specialist with lifecycle."""
    specialist_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    domain: str = ""
    description: str = ""
    version: str = "1.0.0"
    lifecycle: LifecycleStage = LifecycleStage.DISCOVERED
    skills: list[Skill] = field(default_factory=list)
    input_contracts: list[str] = field(default_factory=list)
    output_contracts: list[str] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)
    supported_mission_classes: list[str] = field(default_factory=list)
    resource_requirements: dict[str, float] = field(default_factory=dict)
    governance_requirements: list[str] = field(default_factory=list)
    predecessor_version: str = ""
    successor_version: str = ""
    compatibility_range: str = ">=1.0.0"  # semver range for compatibility
    registered_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    retired_at: str = ""

    def transition_to(self, stage: LifecycleStage) -> bool:
        allowed = VALID_TRANSITIONS.get(self.lifecycle, set())
        if stage in allowed:
            self.lifecycle = stage
            self.updated_at = datetime.now(timezone.utc).isoformat()
            if stage == LifecycleStage.RETIRED:
                self.retired_at = datetime.now(timezone.utc).isoformat()
            return True
        return False

    def is_active(self) -> bool:
        return self.lifecycle in (
            LifecycleStage.CERTIFIED, LifecycleStage.DEPLOYED,
        )

    def to_dict(self) -> dict:
        return {
            "specialist_id": self.specialist_id,
            "name": self.name,
            "domain": self.domain,
            "description": self.description,
            "version": self.version,
            "lifecycle": self.lifecycle.value,
            "skills": [s.to_dict() for s in self.skills],
            "input_contracts": self.input_contracts,
            "output_contracts": self.output_contracts,
            "dependencies": self.dependencies,
            "supported_mission_classes": self.supported_mission_classes,
            "resource_requirements": self.resource_requirements,
            "governance_requirements": self.governance_requirements,
            "predecessor_version": self.predecessor_version,
            "successor_version": self.successor_version,
            "registered_at": self.registered_at,
            "updated_at": self.updated_at,
            "retired_at": self.retired_at,
        }


# ── Compatibility ──

@dataclass
class CompatibilityCheck:
    """Result of a compatibility check between specialists."""
    check_id: str = field(default_factory=lambda: str(uuid4()))
    specialist_a: str = ""
    version_a: str = ""
    specialist_b: str = ""
    version_b: str = ""
    status: CompatibilityStatus = CompatibilityStatus.UNKNOWN
    issues: list[str] = field(default_factory=list)
    checked_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "check_id": self.check_id,
            "specialist_a": self.specialist_a,
            "version_a": self.version_a,
            "specialist_b": self.specialist_b,
            "version_b": self.version_b,
            "status": self.status.value,
            "issues": self.issues,
            "checked_at": self.checked_at,
        }


# ── Workforce Catalog ──

@dataclass
class WorkforceCatalog:
    """Complete organizational workforce catalog."""
    catalog_id: str = field(default_factory=lambda: str(uuid4()))
    specialists: dict[str, SpecialistDefinition] = field(default_factory=dict)
    total_specialists: int = 0
    active_specialists: int = 0
    total_skills: int = 0
    domains_covered: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def refresh(self, specialists: dict[str, SpecialistDefinition]) -> None:
        self.specialists = specialists
        self.total_specialists = len(specialists)
        self.active_specialists = sum(1 for s in specialists.values() if s.is_active())
        self.total_skills = sum(len(s.skills) for s in specialists.values())
        self.domains_covered = list(set(s.domain for s in specialists.values()))
        self.generated_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict:
        return {
            "catalog_id": self.catalog_id,
            "total_specialists": self.total_specialists,
            "active_specialists": self.active_specialists,
            "total_skills": self.total_skills,
            "domains_covered": self.domains_covered,
            "specialists": [s.to_dict() for s in self.specialists.values()],
            "generated_at": self.generated_at,
        }


# ── Lifecycle Record ──

@dataclass
class LifecycleRecord:
    """Record of a specialist lifecycle event."""
    record_id: str = field(default_factory=lambda: str(uuid4()))
    specialist_id: str = ""
    from_stage: LifecycleStage = LifecycleStage.DISCOVERED
    to_stage: LifecycleStage = LifecycleStage.REGISTERED
    reason: str = ""
    operator: str = "system"
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "specialist_id": self.specialist_id,
            "from_stage": self.from_stage.value,
            "to_stage": self.to_stage.value,
            "reason": self.reason,
            "operator": self.operator,
            "timestamp": self.timestamp,
        }
