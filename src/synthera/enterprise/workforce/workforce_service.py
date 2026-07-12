"""Workforce Service — specialist workforce orchestrator (Pattern I).

Orchestrates the complete specialist workforce lifecycle:
1. Capability Registry — discovers and catalogs specialists
2. Lifecycle Manager — manages DISCOVER→REGISTER→CERTIFY→DEPLOY→UPGRADE→DEPRECATE→RETIRE
3. Workforce Catalog — skill inventory and compatibility matrix

Plugin architecture, contract-first integration, versioned interfaces,
additive capability evolution, backward compatibility.

Organizations scale by adding specialists — without reorganizing.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .workforce_types import (
    LifecycleStage, SkillCategory, Skill, SpecialistDefinition,
    WorkforceCatalog, LifecycleRecord,
)
from .workforce_modules import (
    CapabilityRegistry, LifecycleManager, WorkforceCatalogManager,
)


class WorkforceService:
    """Specialist Workforce Layer — governed organizational members.

    Manages the complete workforce:
    - Specialist discovery and registration
    - Full lifecycle management
    - Capability and skill catalogs
    - Compatibility validation
    - Version management and upgrades

    Organizations scale by adding specialists — not by reorganizing.

    Principle: Organizations scale by adding people.
              Software organizations scale by adding specialists.
    """

    def __init__(self):
        self.registry = CapabilityRegistry()
        self.lifecycle = LifecycleManager(self.registry)
        self.catalog_mgr = WorkforceCatalogManager(self.registry)
        self._audit_log: list[dict] = []

    # ── Specialist Onboarding ──

    def onboard_specialist(
        self,
        name: str,
        domain: str,
        description: str = "",
        version: str = "1.0.0",
        skills: list[Skill] | None = None,
        input_contracts: list[str] | None = None,
        output_contracts: list[str] | None = None,
        supported_missions: list[str] | None = None,
        resources: dict[str, float] | None = None,
    ) -> SpecialistDefinition:
        """Onboard a new specialist — DISCOVER → REGISTER → CERTIFY → DEPLOY.

        Full lifecycle in one call. The specialist is production-ready
        at the end of onboarding.

        Args:
            name: Specialist name
            domain: Specialist domain (e.g., 'LITERATURE')
            description: What the specialist does
            version: Version string
            skills: Declared skills
            input_contracts: Required input artifacts
            output_contracts: Produced output artifacts
            supported_missions: Mission classes this specialist supports
            resources: Resource requirements

        Returns:
            Deployed SpecialistDefinition
        """
        spec = SpecialistDefinition(
            name=name,
            domain=domain,
            description=description,
            version=version,
            skills=skills or [],
            input_contracts=input_contracts or [],
            output_contracts=output_contracts or [],
            supported_mission_classes=supported_missions or [],
            resource_requirements=resources or {},
        )

        # Full lifecycle
        self.lifecycle.discover(spec)
        self.lifecycle.register_specialist(spec)
        self.lifecycle.certify(domain, version)
        self.lifecycle.deploy(domain, version)

        self._audit("specialist_onboarded", {
            "domain": domain,
            "version": version,
            "name": name,
        })
        return spec

    # ── Specialist Operations ──

    def get_specialist(self, domain: str,
                       version: str = "1.0.0") -> SpecialistDefinition:
        return self.registry.get(domain, version)

    def get_latest(self, domain: str) -> SpecialistDefinition | None:
        return self.registry.get_latest(domain)

    def list_active(self) -> list[dict]:
        return [s.to_dict() for s in self.registry.list_active()]

    def list_domains(self) -> list[str]:
        return self.registry.list_domains()

    def find_by_skill(self, skill_name: str) -> list[dict]:
        return [s.to_dict() for s in self.registry.find_by_skill(skill_name)]

    def find_by_mission(self, mission_class: str) -> list[dict]:
        return [s.to_dict() for s in self.registry.find_by_mission_class(mission_class)]

    # ── Lifecycle Operations ──

    def upgrade_specialist(self, domain: str, new_version: str,
                           old_version: str = "1.0.0") -> SpecialistDefinition:
        """Upgrade a specialist to a new version. Old version is preserved."""
        record, new_spec = self.lifecycle.upgrade(domain, new_version, old_version)
        self._audit("specialist_upgraded", {
            "domain": domain,
            "from_version": old_version,
            "to_version": new_version,
        })
        return new_spec

    def deprecate_specialist(self, domain: str, version: str = "1.0.0",
                             reason: str = "") -> LifecycleRecord:
        return self.lifecycle.deprecate(domain, version, reason)

    def retire_specialist(self, domain: str,
                          version: str = "1.0.0") -> LifecycleRecord:
        record = self.lifecycle.retire(domain, version)
        self._audit("specialist_retired", {"domain": domain, "version": version})
        return record

    def get_lifecycle_history(self,
                              specialist_id: str | None = None) -> list[dict]:
        return self.lifecycle.get_lifecycle_history(specialist_id)

    # ── Catalog ──

    def get_catalog(self) -> dict:
        return self.catalog_mgr.generate_catalog().to_dict()

    def get_skill_inventory(self) -> dict:
        return self.catalog_mgr.skill_inventory()

    def get_compatibility_matrix(self) -> list[dict]:
        return self.catalog_mgr.compatibility_matrix()

    # ── Certification ──

    def generate_certification(self) -> dict:
        content = (
            f"WORKFORCE"
            f"{datetime.now(timezone.utc).isoformat()}"
            f"{len(self.registry.list_domains())}"
            f"{len(self.registry.list_active())}"
        )
        return {
            "component": "WORKFORCE_LAYER",
            "status": "CERTIFIED",
            "domains": len(self.registry.list_domains()),
            "active_specialists": len(self.registry.list_active()),
            "lifecycle_stages": len(LifecycleStage),
            "cataloged_specialists": len(self.registry.list_all()),
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "Organizations scale by adding specialists.",
        }

    # ── Internal ──

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
