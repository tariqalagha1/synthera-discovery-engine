"""Constitutional Modules — validator, DNA inheritance, constitutional service.

Permanent organizational DNA: validates that every layer complies with
constitutional principles, ensures new components inherit organizational
behavior automatically, and audits constitutional compliance.

The constitution defines how the organization behaves.
It does NOT execute work, supervise work, or make decisions.

Constitution before implementation, inheritance over duplication,
additive evolution, immutable historical principles.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .constitution_types import (
    ConstitutionalPrinciple, OrganizationalLayer,
    MissionDNA, ComplianceCheck, ComplianceReport,
    ConstitutionalAudit, SyntheraConstitution,
    PRINCIPLE_STATEMENTS, LAYER_PRINCIPLES,
)


# ── Constitutional Validator ──

class ConstitutionalValidator:
    """Validates organizational layers against constitutional principles.

    Each layer is checked against its assigned principles.
    Compliance is binary — either the layer upholds the principle or it doesn't.
    """

    def __init__(self, constitution: SyntheraConstitution | None = None):
        self.constitution = constitution or SyntheraConstitution()

    def validate_layer(
        self,
        layer: OrganizationalLayer,
        evidence: dict[str, bool] | None = None,
    ) -> ComplianceReport:
        """Validate an organizational layer against its constitutional principles.

        Args:
            layer: The organizational layer to validate
            evidence: Dict of principle → evidence_present (bool)

        Returns:
            ComplianceReport with all checks
        """
        principles = LAYER_PRINCIPLES.get(layer, [])
        evidence = evidence or {}
        report = ComplianceReport(layer=layer)

        for principle in principles:
            passed = evidence.get(principle.value, True)
            report.checks.append(ComplianceCheck(
                layer=layer,
                principle=principle,
                passed=passed,
                evidence=f"Evidence for {principle.value}: {'present' if passed else 'missing'}",
            ))

        report.compute()
        return report

    def validate_all_layers(
        self,
        layer_evidence: dict[str, dict[str, bool]] | None = None,
    ) -> ConstitutionalAudit:
        """Validate all organizational layers against the constitution.

        Args:
            layer_evidence: Dict of layer → {principle: evidence_present}

        Returns:
            ConstitutionalAudit with complete compliance picture
        """
        audit = ConstitutionalAudit()
        evidence = layer_evidence or {}

        for layer in OrganizationalLayer:
            layer_ev = evidence.get(layer.value, {})
            report = self.validate_layer(layer, layer_ev)
            audit.layer_reports[layer.value] = report

        audit.compute()
        return audit

    def check_upgrade_compatibility(
        self,
        new_component_evidence: dict[str, bool],
    ) -> bool:
        """Check if a new component is compatible with the constitution.

        New components must not violate any constitutional principle.
        Returns True if the upgrade is constitutionally safe.
        """
        for principle in ConstitutionalPrinciple:
            if not new_component_evidence.get(principle.value, True):
                return False
        return True

    def detect_conflict(
        self,
        component_a: dict[str, bool],
        component_b: dict[str, bool],
    ) -> list[str]:
        """Detect constitutional conflicts between two components.

        If both components claim to uphold a principle but their
        evidence contradicts, a conflict exists.
        """
        conflicts: list[str] = []
        for principle in ConstitutionalPrinciple:
            a_ok = component_a.get(principle.value, True)
            b_ok = component_b.get(principle.value, True)
            if a_ok != b_ok:
                conflicts.append(principle.value)
        return conflicts


# ── DNA Inheritance Engine ──

class DNAInheritance:
    """Ensures new components inherit organizational DNA automatically.

    Every new specialist, committee, policy, or external connector
    inherits the constitutional principles of its parent layer.
    Inheritance is automatic — no manual configuration required.
    """

    def __init__(self, constitution: SyntheraConstitution | None = None):
        self.constitution = constitution or SyntheraConstitution()
        self._dna_profiles: dict[str, MissionDNA] = {}

    def encode_dna(
        self,
        mission_id: str,
        layer: OrganizationalLayer,
    ) -> MissionDNA:
        """Encode constitutional DNA into a mission or component.

        Every component receives its DNA from the constitution.
        The DNA determines which principles the component must uphold.
        """
        dna = self.constitution.get_dna(layer)
        dna.mission_id = mission_id
        dna.compute_provenance()
        self._dna_profiles[mission_id] = dna
        return dna

    def get_dna(self, mission_id: str) -> MissionDNA | None:
        return self._dna_profiles.get(mission_id)

    def verify_inheritance(
        self,
        mission_id: str,
        claimed_principles: list[ConstitutionalPrinciple],
    ) -> bool:
        """Verify that a component correctly inherits its layer's DNA.

        Returns True if the component upholds all principles required
        by its assigned layer.
        """
        dna = self._dna_profiles.get(mission_id)
        if dna is None:
            return False

        required = set(p.value for p in dna.principles)
        claimed = set(p.value for p in claimed_principles)
        return required.issubset(claimed)

    def list_dna_profiles(self) -> list[dict]:
        return [d.to_dict() for d in self._dna_profiles.values()]


# ── Constitutional Service ──

class ConstitutionalService:
    """Constitutional authority of Synthera.

    The single source of organizational truth. Manages:
    - Constitutional principles and their enforcement
    - Mission DNA encoding and inheritance
    - Compliance validation across all layers
    - Constitutional auditing and certification

    The constitution does not execute work, supervise work, or
    make scientific decisions. It defines how the organization behaves.

    Principle: Capabilities define what an organization can do.
              Constitutions define what an organization remains.
    """

    def __init__(self):
        self.constitution = SyntheraConstitution()
        self.constitution.compute_provenance()
        self.validator = ConstitutionalValidator(self.constitution)
        self.inheritance = DNAInheritance(self.constitution)
        self._audit_log: list[dict] = []

    # ── Constitution ──

    def get_constitution(self) -> dict:
        return self.constitution.to_dict()

    def get_principle(self, principle: ConstitutionalPrinciple) -> str:
        return self.constitution.get_statement(principle)

    def list_principles(self) -> list[dict]:
        return [
            {"principle": p.value, "statement": PRINCIPLE_STATEMENTS[p]}
            for p in ConstitutionalPrinciple
        ]

    # ── DNA ──

    def encode_mission_dna(
        self,
        mission_id: str,
        layer: OrganizationalLayer,
    ) -> MissionDNA:
        """Encode constitutional DNA into a mission.

        Every mission inherits its principles from the constitution.
        """
        dna = self.inheritance.encode_dna(mission_id, layer)
        self._audit("dna_encoded", {
            "mission_id": mission_id,
            "layer": layer.value,
        })
        return dna

    def verify_dna(self, mission_id: str,
                   principles: list[ConstitutionalPrinciple]) -> bool:
        return self.inheritance.verify_inheritance(mission_id, principles)

    def get_all_dna(self) -> list[dict]:
        return self.inheritance.list_dna_profiles()

    # ── Compliance ──

    def validate_layer(
        self,
        layer: OrganizationalLayer,
        evidence: dict[str, bool] | None = None,
    ) -> ComplianceReport:
        return self.validator.validate_layer(layer, evidence)

    def audit_organization(
        self,
        layer_evidence: dict[str, dict[str, bool]] | None = None,
    ) -> ConstitutionalAudit:
        """Audit the entire organization for constitutional compliance."""
        audit = self.validator.validate_all_layers(layer_evidence)
        self._audit("organization_audited", {
            "compliant": audit.organization_compliant,
            "checks": audit.total_checks,
        })
        return audit

    def check_upgrade(self, evidence: dict[str, bool]) -> bool:
        return self.validator.check_upgrade_compatibility(evidence)

    # ── Certification ──

    def generate_certification(self) -> dict:
        content = (
            f"CONSTITUTION"
            f"{self.constitution.constitution_id}"
            f"{self.constitution.version}"
        )
        return {
            "component": "CONSTITUTIONAL_LAYER",
            "status": "RATIFIED",
            "constitution_id": self.constitution.constitution_id,
            "version": self.constitution.version,
            "principles": len(ConstitutionalPrinciple),
            "layers_governed": len(OrganizationalLayer),
            "principles_encoded": len(self.inheritance._dna_profiles),
            "ratified_at": self.constitution.ratified_at,
            "provenance_hash": self.constitution.provenance_hash,
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "Constitutions define what an organization remains.",
        }

    # ── Internal ──

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
