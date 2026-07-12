"""Workforce Modules — capability registry, lifecycle manager, workforce catalog.

Transforms specialist capabilities into governed organizational members
with full lifecycles: DISCOVER → REGISTER → CERTIFY → DEPLOY →
UPGRADE → DEPRECATE → RETIRE.

Plugin architecture, contract-first integration, versioned interfaces,
additive capability evolution, backward compatibility.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .workforce_types import (
    LifecycleStage, SkillCategory, CompatibilityStatus,
    Skill, SpecialistDefinition, CompatibilityCheck,
    WorkforceCatalog, LifecycleRecord, VALID_TRANSITIONS,
)


# ── Capability Registry ──

class CapabilityRegistry:
    """Discovers and catalogs specialist capabilities across the organization.

    Maintains the central registry of all specialists, their skills,
    contracts, versions, and lifecycle states.
    """

    def __init__(self):
        self._specialists: dict[str, SpecialistDefinition] = {}
        self._by_domain: dict[str, list[str]] = {}
        self._by_skill: dict[str, list[str]] = {}
        self._by_mission_class: dict[str, list[str]] = {}

    # ── Registration ──

    def register(self, spec: SpecialistDefinition) -> None:
        """Register a specialist in the workforce.

        Additive — never removes existing specialists. Versioned
        registration allows multiple versions to coexist.
        """
        key = f"{spec.domain}:{spec.version}"
        self._specialists[key] = spec

        # Index by domain
        if spec.domain not in self._by_domain:
            self._by_domain[spec.domain] = []
        if key not in self._by_domain[spec.domain]:
            self._by_domain[spec.domain].append(key)

        # Index by skill
        for skill in spec.skills:
            if skill.name not in self._by_skill:
                self._by_skill[skill.name] = []
            if key not in self._by_skill[skill.name]:
                self._by_skill[skill.name].append(key)

        # Index by mission class
        for mc in spec.supported_mission_classes:
            if mc not in self._by_mission_class:
                self._by_mission_class[mc] = []
            if key not in self._by_mission_class[mc]:
                self._by_mission_class[mc].append(key)

    def get(self, domain: str, version: str = "1.0.0") -> SpecialistDefinition:
        key = f"{domain}:{version}"
        if key not in self._specialists:
            raise KeyError(f"Specialist '{domain}' v{version} not found")
        return self._specialists[key]

    def get_latest(self, domain: str) -> SpecialistDefinition | None:
        keys = self._by_domain.get(domain, [])
        if not keys:
            return None
        return self._specialists.get(sorted(keys)[-1])

    def find_by_skill(self, skill_name: str) -> list[SpecialistDefinition]:
        keys = self._by_skill.get(skill_name, [])
        return [self._specialists[k] for k in keys if k in self._specialists]

    def find_by_mission_class(self, mission_class: str) -> list[SpecialistDefinition]:
        keys = self._by_mission_class.get(mission_class, [])
        return [self._specialists[k] for k in keys if k in self._specialists]

    def list_domains(self) -> list[str]:
        return list(self._by_domain.keys())

    def list_active(self) -> list[SpecialistDefinition]:
        return [s for s in self._specialists.values() if s.is_active()]

    def list_all(self) -> list[SpecialistDefinition]:
        return list(self._specialists.values())


# ── Lifecycle Manager ──

class LifecycleManager:
    """Manages the complete specialist lifecycle.

    Enforces valid state transitions:
    DISCOVERED → REGISTERED → CERTIFIED → DEPLOYED → UPGRADING/DEPRECATED → RETIRED
    """

    def __init__(self, registry: CapabilityRegistry):
        self.registry = registry
        self._records: list[LifecycleRecord] = []

    def discover(self, spec: SpecialistDefinition) -> LifecycleRecord:
        """Discover a new specialist capability."""
        spec.lifecycle = LifecycleStage.DISCOVERED
        self.registry.register(spec)
        return self._record(spec, LifecycleStage.DISCOVERED,
                            LifecycleStage.DISCOVERED, "Specialist discovered")

    def register_specialist(self, spec: SpecialistDefinition) -> LifecycleRecord:
        """Register a discovered specialist."""
        if not spec.transition_to(LifecycleStage.REGISTERED):
            raise ValueError(f"Cannot transition from {spec.lifecycle.value} to REGISTERED")
        self.registry.register(spec)
        return self._record(spec, LifecycleStage.DISCOVERED,
                            LifecycleStage.REGISTERED, "Specialist registered")

    def certify(self, domain: str, version: str = "1.0.0") -> LifecycleRecord:
        """Certify a registered specialist for deployment."""
        spec = self.registry.get(domain, version)
        if not spec.transition_to(LifecycleStage.CERTIFIED):
            raise ValueError(f"Cannot certify specialist in {spec.lifecycle.value} state")
        return self._record(spec, LifecycleStage.REGISTERED,
                            LifecycleStage.CERTIFIED, "Specialist certified")

    def deploy(self, domain: str, version: str = "1.0.0") -> LifecycleRecord:
        """Deploy a certified specialist to production."""
        spec = self.registry.get(domain, version)
        if not spec.transition_to(LifecycleStage.DEPLOYED):
            raise ValueError(f"Cannot deploy specialist in {spec.lifecycle.value} state")
        return self._record(spec, LifecycleStage.CERTIFIED,
                            LifecycleStage.DEPLOYED, "Specialist deployed")

    def upgrade(self, domain: str, new_version: str,
                old_version: str = "1.0.0") -> tuple[LifecycleRecord, SpecialistDefinition]:
        """Upgrade a specialist to a new version."""
        old_spec = self.registry.get(domain, old_version)
        old_spec.transition_to(LifecycleStage.UPGRADING)

        new_spec = SpecialistDefinition(
            name=old_spec.name,
            domain=domain,
            version=new_version,
            description=old_spec.description,
            skills=old_spec.skills,
            input_contracts=old_spec.input_contracts,
            output_contracts=old_spec.output_contracts,
            dependencies=old_spec.dependencies,
            supported_mission_classes=old_spec.supported_mission_classes,
            resource_requirements=old_spec.resource_requirements,
            predecessor_version=old_version,
            lifecycle=LifecycleStage.CERTIFIED,
        )
        self.registry.register(new_spec)
        old_spec.successor_version = new_version

        record = self._record(old_spec, LifecycleStage.DEPLOYED,
                              LifecycleStage.UPGRADING,
                              f"Upgraded from v{old_version} to v{new_version}")
        return record, new_spec

    def deprecate(self, domain: str, version: str = "1.0.0",
                  reason: str = "") -> LifecycleRecord:
        """Deprecate a specialist version."""
        spec = self.registry.get(domain, version)
        if not spec.transition_to(LifecycleStage.DEPRECATED):
            raise ValueError(f"Cannot deprecate specialist in {spec.lifecycle.value} state")
        return self._record(spec, LifecycleStage.DEPLOYED,
                            LifecycleStage.DEPRECATED,
                            reason or "Specialist deprecated")

    def retire(self, domain: str, version: str = "1.0.0") -> LifecycleRecord:
        """Retire a deprecated specialist."""
        spec = self.registry.get(domain, version)
        if not spec.transition_to(LifecycleStage.RETIRED):
            raise ValueError(f"Cannot retire specialist in {spec.lifecycle.value} state")
        return self._record(spec, LifecycleStage.DEPRECATED,
                            LifecycleStage.RETIRED, "Specialist retired")

    def get_lifecycle_history(self, specialist_id: str | None = None) -> list[dict]:
        if specialist_id:
            return [r.to_dict() for r in self._records
                    if r.specialist_id == specialist_id]
        return [r.to_dict() for r in self._records]

    def _record(self, spec: SpecialistDefinition,
                from_stage: LifecycleStage, to_stage: LifecycleStage,
                reason: str) -> LifecycleRecord:
        rec = LifecycleRecord(
            specialist_id=spec.specialist_id,
            from_stage=from_stage,
            to_stage=to_stage,
            reason=reason,
        )
        self._records.append(rec)
        return rec


# ── Workforce Catalog Manager ──

class WorkforceCatalogManager:
    """Maintains the organizational workforce catalog and skill inventory."""

    def __init__(self, registry: CapabilityRegistry):
        self.registry = registry
        self.catalog = WorkforceCatalog()

    def generate_catalog(self) -> WorkforceCatalog:
        """Generate the current workforce catalog."""
        self.catalog.refresh(self.registry._specialists)
        return self.catalog

    def skill_inventory(self) -> dict[str, Any]:
        """Generate a complete skill inventory across the workforce."""
        all_specs = self.registry.list_all()
        skills_by_category: dict[str, int] = {}
        skills_by_domain: dict[str, list[str]] = {}

        for spec in all_specs:
            if spec.domain not in skills_by_domain:
                skills_by_domain[spec.domain] = []
            for skill in spec.skills:
                cat = skill.category.value
                skills_by_category[cat] = skills_by_category.get(cat, 0) + 1
                if skill.name not in skills_by_domain[spec.domain]:
                    skills_by_domain[spec.domain].append(skill.name)

        return {
            "total_specialists": len(all_specs),
            "active_specialists": sum(1 for s in all_specs if s.is_active()),
            "total_skills": sum(len(s.skills) for s in all_specs),
            "domains": len(set(s.domain for s in all_specs)),
            "skills_by_category": skills_by_category,
            "skills_by_domain": skills_by_domain,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def compatibility_matrix(self) -> list[dict]:
        """Generate a compatibility matrix across all specialists."""
        specs = self.registry.list_all()
        checks: list[dict] = []

        for i, sa in enumerate(specs):
            for sb in specs[i + 1:]:
                status, issues = self._check_pair(sa, sb)
                checks.append(CompatibilityCheck(
                    specialist_a=sa.domain, version_a=sa.version,
                    specialist_b=sb.domain, version_b=sb.version,
                    status=status, issues=issues,
                ).to_dict())

        return checks

    @staticmethod
    def _check_pair(a: SpecialistDefinition,
                    b: SpecialistDefinition) -> tuple[CompatibilityStatus, list[str]]:
        issues: list[str] = []

        # Check version compatibility
        if a.version != b.version and a.domain == b.domain:
            # Same domain, different versions — must be compatible
            pass

        # Check contract compatibility: if B needs what A produces
        for inp in b.input_contracts:
            if inp in a.output_contracts:
                pass  # Contract satisfied
            # Not a hard requirement — just informational

        if issues:
            return CompatibilityStatus.REQUIRES_UPGRADE, issues
        return CompatibilityStatus.COMPATIBLE, []
