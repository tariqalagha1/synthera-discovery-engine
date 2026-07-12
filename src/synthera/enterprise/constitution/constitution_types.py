"""Constitutional Types — principles, DNA, inheritance, compliance.

Constitutional identity of Synthera: permanent organizational DNA
that governs behavior, decisions, upgrades, and evolution across
every layer of the organization.

Constitution before implementation, inheritance over duplication,
additive evolution, immutable historical principles,
versioned constitutional artifacts, executable governance.

The constitution defines how the organization behaves.
It does NOT execute work, supervise work, or make decisions.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


# ── Constitutional Principles ──

class ConstitutionalPrinciple(str, Enum):
    SCIENTIFIC_INTEGRITY = "SCIENTIFIC_INTEGRITY"
    PROVENANCE_PRESERVATION = "PROVENANCE_PRESERVATION"
    CONTRADICTION_PRESERVATION = "CONTRADICTION_PRESERVATION"
    UNCERTAINTY_PRESERVATION = "UNCERTAINTY_PRESERVATION"
    GOVERNANCE_ENFORCEMENT = "GOVERNANCE_ENFORCEMENT"
    UPGRADEABILITY_GUARANTEE = "UPGRADEABILITY_GUARANTEE"
    TENANT_ISOLATION = "TENANT_ISOLATION"
    AUDITABILITY = "AUDITABILITY"
    REPRODUCIBILITY = "REPRODUCIBILITY"
    HUMAN_OVERSIGHT = "HUMAN_OVERSIGHT"


PRINCIPLE_STATEMENTS: dict[ConstitutionalPrinciple, str] = {
    ConstitutionalPrinciple.SCIENTIFIC_INTEGRITY:
        "Evidence must be separated by class. Observational association must not "
        "be labeled causation. Model confidence must not be presented as clinical certainty.",
    ConstitutionalPrinciple.PROVENANCE_PRESERVATION:
        "Every material claim must link to a source and extraction history. "
        "SHA-256 provenance chains must survive all transformations.",
    ConstitutionalPrinciple.CONTRADICTION_PRESERVATION:
        "Conflicts must be preserved, not averaged away. Failed and negative "
        "findings must remain searchable. Contradictions are evidence, not errors.",
    ConstitutionalPrinciple.UNCERTAINTY_PRESERVATION:
        "Every result must include confidence scores and uncertainty statements. "
        "Uncertainty must be quantified, not hidden.",
    ConstitutionalPrinciple.GOVERNANCE_ENFORCEMENT:
        "Every transition is policy-checked. Every artifact is contract-validated. "
        "Governance violations must be detected and escalated.",
    ConstitutionalPrinciple.UPGRADEABILITY_GUARANTEE:
        "New capabilities must be additive. Existing interfaces must remain stable. "
        "Backward compatibility is guaranteed. Organization grows, it does not change.",
    ConstitutionalPrinciple.TENANT_ISOLATION:
        "Each tenant's data, workflows, and artifacts are isolated. No cross-tenant "
        "leakage is permitted. Isolation is verified at every boundary.",
    ConstitutionalPrinciple.AUDITABILITY:
        "Every decision, every transition, every artifact must be traceable. "
        "Audit trails are immutable and complete.",
    ConstitutionalPrinciple.REPRODUCIBILITY:
        "Every result must be recreatable from stored inputs, versions, settings, "
        "and seeds. Reproducibility is a scientific requirement, not a feature.",
    ConstitutionalPrinciple.HUMAN_OVERSIGHT:
        "Human review is mandatory for GO, publication, and high-impact conclusions. "
        "Automation augments human judgment — it does not replace it.",
}


# ── Organizational Layer ──

class OrganizationalLayer(str, Enum):
    PLANNER = "PLANNER"
    ORCHESTRATOR = "ORCHESTRATOR"
    SUPERVISOR = "SUPERVISOR"
    COMMITTEE = "COMMITTEE"
    EXECUTIVE = "EXECUTIVE"
    WORKFORCE = "WORKFORCE"
    MEMORY = "MEMORY"
    FEDERATION = "FEDERATION"


LAYER_PRINCIPLES: dict[OrganizationalLayer, list[ConstitutionalPrinciple]] = {
    OrganizationalLayer.PLANNER: [
        ConstitutionalPrinciple.PROVENANCE_PRESERVATION,
        ConstitutionalPrinciple.UPGRADEABILITY_GUARANTEE,
        ConstitutionalPrinciple.AUDITABILITY,
    ],
    OrganizationalLayer.ORCHESTRATOR: [
        ConstitutionalPrinciple.GOVERNANCE_ENFORCEMENT,
        ConstitutionalPrinciple.TENANT_ISOLATION,
        ConstitutionalPrinciple.UPGRADEABILITY_GUARANTEE,
    ],
    OrganizationalLayer.SUPERVISOR: [
        ConstitutionalPrinciple.GOVERNANCE_ENFORCEMENT,
        ConstitutionalPrinciple.SCIENTIFIC_INTEGRITY,
        ConstitutionalPrinciple.HUMAN_OVERSIGHT,
    ],
    OrganizationalLayer.COMMITTEE: [
        ConstitutionalPrinciple.CONTRADICTION_PRESERVATION,
        ConstitutionalPrinciple.UNCERTAINTY_PRESERVATION,
        ConstitutionalPrinciple.AUDITABILITY,
    ],
    OrganizationalLayer.EXECUTIVE: [
        ConstitutionalPrinciple.GOVERNANCE_ENFORCEMENT,
        ConstitutionalPrinciple.AUDITABILITY,
    ],
    OrganizationalLayer.WORKFORCE: [
        ConstitutionalPrinciple.UPGRADEABILITY_GUARANTEE,
        ConstitutionalPrinciple.AUDITABILITY,
    ],
    OrganizationalLayer.MEMORY: [
        ConstitutionalPrinciple.PROVENANCE_PRESERVATION,
        ConstitutionalPrinciple.REPRODUCIBILITY,
    ],
    OrganizationalLayer.FEDERATION: [
        ConstitutionalPrinciple.TENANT_ISOLATION,
        ConstitutionalPrinciple.PROVENANCE_PRESERVATION,
    ],
}


# ── Mission DNA ──

@dataclass
class MissionDNA:
    """The genetic code of a mission — principles it inherits and upholds."""
    dna_id: str = field(default_factory=lambda: str(uuid4()))
    mission_id: str = ""
    layer: OrganizationalLayer = OrganizationalLayer.PLANNER
    principles: list[ConstitutionalPrinciple] = field(default_factory=list)
    inherited_from: str = "SYNTHERA_CONSTITUTION"
    version: str = "1.0.0"
    encoded_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    provenance_hash: str = ""

    def compute_provenance(self) -> str:
        content = f"{self.dna_id}{self.layer.value}{self.version}{self.encoded_at}"
        self.provenance_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.provenance_hash

    def inherits(self, principle: ConstitutionalPrinciple) -> bool:
        return principle in self.principles

    def to_dict(self) -> dict:
        return {
            "dna_id": self.dna_id,
            "mission_id": self.mission_id,
            "layer": self.layer.value,
            "principles": [p.value for p in self.principles],
            "inherited_from": self.inherited_from,
            "version": self.version,
            "encoded_at": self.encoded_at,
            "provenance_hash": self.provenance_hash,
        }


# ── Constitutional Compliance ──

@dataclass
class ComplianceCheck:
    """A single constitutional compliance check."""
    check_id: str = field(default_factory=lambda: str(uuid4()))
    layer: OrganizationalLayer = OrganizationalLayer.PLANNER
    principle: ConstitutionalPrinciple = ConstitutionalPrinciple.SCIENTIFIC_INTEGRITY
    passed: bool = False
    evidence: str = ""
    checked_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "check_id": self.check_id,
            "layer": self.layer.value,
            "principle": self.principle.value,
            "passed": self.passed,
            "evidence": self.evidence,
            "checked_at": self.checked_at,
        }


@dataclass
class ComplianceReport:
    """Complete constitutional compliance report."""
    report_id: str = field(default_factory=lambda: str(uuid4()))
    layer: OrganizationalLayer = OrganizationalLayer.PLANNER
    checks: list[ComplianceCheck] = field(default_factory=list)
    passed_count: int = 0
    failed_count: int = 0
    compliant: bool = False
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def compute(self) -> None:
        self.passed_count = sum(1 for c in self.checks if c.passed)
        self.failed_count = len(self.checks) - self.passed_count
        self.compliant = self.failed_count == 0

    def to_dict(self) -> dict:
        return {
            "report_id": self.report_id,
            "layer": self.layer.value,
            "checks": [c.to_dict() for c in self.checks],
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "compliant": self.compliant,
            "generated_at": self.generated_at,
        }


# ── Constitutional Audit ──

@dataclass
class ConstitutionalAudit:
    """Complete constitutional audit across all organizational layers."""
    audit_id: str = field(default_factory=lambda: str(uuid4()))
    layer_reports: dict[str, ComplianceReport] = field(default_factory=dict)
    total_checks: int = 0
    total_passed: int = 0
    total_failed: int = 0
    organization_compliant: bool = False
    audited_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    audit_hash: str = ""

    def compute(self) -> None:
        self.total_checks = sum(len(r.checks) for r in self.layer_reports.values())
        self.total_passed = sum(r.passed_count for r in self.layer_reports.values())
        self.total_failed = sum(r.failed_count for r in self.layer_reports.values())
        self.organization_compliant = self.total_failed == 0

        content = f"{self.audit_id}{self.total_passed}{self.total_failed}{self.audited_at}"
        self.audit_hash = hashlib.sha256(content.encode()).hexdigest()

    def to_dict(self) -> dict:
        return {
            "audit_id": self.audit_id,
            "layers_audited": len(self.layer_reports),
            "total_checks": self.total_checks,
            "total_passed": self.total_passed,
            "total_failed": self.total_failed,
            "organization_compliant": self.organization_compliant,
            "layer_reports": {
                k: v.to_dict() for k, v in self.layer_reports.items()
            },
            "audited_at": self.audited_at,
            "audit_hash": self.audit_hash,
        }


# ── Synthera Constitution ──

@dataclass
class SyntheraConstitution:
    """The permanent constitutional identity of Synthera.

    This is the single source of organizational truth. All layers,
    missions, and future growth inherit from this constitution.
    """
    constitution_id: str = "SYNTHERA-CONSTITUTION-v1"
    version: str = "1.0.0"
    ratified_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    principles: list[ConstitutionalPrinciple] = field(default_factory=lambda: list(ConstitutionalPrinciple))
    principle_statements: dict[str, str] = field(default_factory=lambda: dict(PRINCIPLE_STATEMENTS))
    layer_mapping: dict[str, list[str]] = field(default_factory=lambda: {
        k.value: [p.value for p in v] for k, v in LAYER_PRINCIPLES.items()
    })
    provenance_hash: str = ""

    def compute_provenance(self) -> str:
        content = f"{self.constitution_id}{self.version}{self.ratified_at}"
        self.provenance_hash = hashlib.sha256(content.encode()).hexdigest()
        return self.provenance_hash

    def get_dna(self, layer: OrganizationalLayer) -> MissionDNA:
        """Get the constitutional DNA for an organizational layer.

        Every layer inherits its principles from the constitution.
        New layers inherit automatically — no redesign required.
        """
        principles = LAYER_PRINCIPLES.get(layer, [])
        dna = MissionDNA(
            layer=layer,
            principles=principles,
            inherited_from=self.constitution_id,
        )
        dna.compute_provenance()
        return dna

    def get_statement(self, principle: ConstitutionalPrinciple) -> str:
        return self.principle_statements.get(principle, "")

    def to_dict(self) -> dict:
        return {
            "constitution_id": self.constitution_id,
            "version": self.version,
            "ratified_at": self.ratified_at,
            "principles": [p.value for p in self.principles],
            "principle_statements": {
                p.value: self.principle_statements[p]
                for p in self.principles
            },
            "layer_mapping": self.layer_mapping,
            "provenance_hash": self.provenance_hash,
        }
