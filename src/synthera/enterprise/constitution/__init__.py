"""Synthera Constitutional and Mission DNA Layer — MISSION-M12.

Permanent organizational DNA: constitutional principles that govern
behavior, decisions, upgrades, and evolution across every layer.

Principle: Constitutions define what an organization remains.
"""

from .constitution_types import (
    ConstitutionalPrinciple, OrganizationalLayer,
    MissionDNA, ComplianceCheck, ComplianceReport,
    ConstitutionalAudit, SyntheraConstitution,
    PRINCIPLE_STATEMENTS, LAYER_PRINCIPLES,
)
from .constitution_modules import (
    ConstitutionalValidator, DNAInheritance, ConstitutionalService,
)

__all__ = [
    "ConstitutionalPrinciple", "OrganizationalLayer",
    "MissionDNA", "ComplianceCheck", "ComplianceReport",
    "ConstitutionalAudit", "SyntheraConstitution",
    "PRINCIPLE_STATEMENTS", "LAYER_PRINCIPLES",
    "ConstitutionalValidator", "DNAInheritance", "ConstitutionalService",
]
