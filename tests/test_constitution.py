"""Tests for Constitutional and Mission DNA Layer — MISSION-M12."""

import pytest

from src.synthera.enterprise.constitution.constitution_types import (
    ConstitutionalPrinciple, OrganizationalLayer,
    MissionDNA, ComplianceCheck, ComplianceReport,
    ConstitutionalAudit, SyntheraConstitution,
    PRINCIPLE_STATEMENTS, LAYER_PRINCIPLES,
)
from src.synthera.enterprise.constitution.constitution_modules import (
    ConstitutionalValidator, DNAInheritance, ConstitutionalService,
)


# ── Types Tests ─────────────────────────────────────────────────

class TestConstitutionTypes:

    def test_ten_principles(self):
        assert len(ConstitutionalPrinciple) == 10
        assert ConstitutionalPrinciple.SCIENTIFIC_INTEGRITY.value == "SCIENTIFIC_INTEGRITY"

    def test_eight_layers(self):
        assert len(OrganizationalLayer) == 8
        assert OrganizationalLayer.PLANNER.value == "PLANNER"

    def test_every_layer_has_principles(self):
        for layer in OrganizationalLayer:
            assert layer in LAYER_PRINCIPLES
            assert len(LAYER_PRINCIPLES[layer]) >= 2

    def test_every_principle_has_statement(self):
        for principle in ConstitutionalPrinciple:
            assert principle in PRINCIPLE_STATEMENTS
            assert len(PRINCIPLE_STATEMENTS[principle]) > 20

    def test_constitution_to_dict(self):
        c = SyntheraConstitution()
        c.compute_provenance()
        d = c.to_dict()
        assert d["constitution_id"] == "SYNTHERA-CONSTITUTION-v1"
        assert len(d["principles"]) == 10
        assert len(d["provenance_hash"]) == 64

    def test_mission_dna_provenance(self):
        dna = MissionDNA(
            layer=OrganizationalLayer.PLANNER,
            principles=[ConstitutionalPrinciple.PROVENANCE_PRESERVATION],
        )
        h1 = dna.compute_provenance()
        h2 = dna.compute_provenance()
        assert h1 == h2
        assert len(h1) == 64

    def test_mission_dna_inherits(self):
        dna = MissionDNA(
            layer=OrganizationalLayer.COMMITTEE,
            principles=[ConstitutionalPrinciple.CONTRADICTION_PRESERVATION],
        )
        assert dna.inherits(ConstitutionalPrinciple.CONTRADICTION_PRESERVATION)
        assert not dna.inherits(ConstitutionalPrinciple.TENANT_ISOLATION)

    def test_compliance_report_compute(self):
        report = ComplianceReport(layer=OrganizationalLayer.PLANNER)
        report.checks = [
            ComplianceCheck(principle=ConstitutionalPrinciple.PROVENANCE_PRESERVATION, passed=True),
            ComplianceCheck(principle=ConstitutionalPrinciple.AUDITABILITY, passed=True),
        ]
        report.compute()
        assert report.compliant
        assert report.passed_count == 2

    def test_constitutional_audit_compute(self):
        audit = ConstitutionalAudit()
        audit.layer_reports = {
            "PLANNER": ComplianceReport(compliant=True, passed_count=3),
            "ORCHESTRATOR": ComplianceReport(compliant=True, passed_count=4),
        }
        audit.compute()
        assert audit.organization_compliant
        assert audit.total_passed == 7
        assert len(audit.audit_hash) == 64


# ── Constitutional Validator Tests ─────────────────────────────

class TestConstitutionalValidator:

    @pytest.fixture
    def validator(self):
        return ConstitutionalValidator()

    def test_validate_planner_layer(self, validator):
        evidence = {
            "PROVENANCE_PRESERVATION": True,
            "UPGRADEABILITY_GUARANTEE": True,
            "AUDITABILITY": True,
        }
        report = validator.validate_layer(OrganizationalLayer.PLANNER, evidence)
        assert report.compliant
        assert report.passed_count == 3

    def test_validate_layer_with_failure(self, validator):
        # COMMITTEE layer requires CONTRADICTION_PRESERVATION, UNCERTAINTY_PRESERVATION, AUDITABILITY
        evidence = {"CONTRADICTION_PRESERVATION": False}
        report = validator.validate_layer(OrganizationalLayer.COMMITTEE, evidence)
        assert not report.compliant

    def test_validate_all_layers(self, validator):
        evidence = {
            "PLANNER": {"PROVENANCE_PRESERVATION": True, "UPGRADEABILITY_GUARANTEE": True, "AUDITABILITY": True},
            "ORCHESTRATOR": {"GOVERNANCE_ENFORCEMENT": True, "TENANT_ISOLATION": True, "UPGRADEABILITY_GUARANTEE": True},
            "SUPERVISOR": {"GOVERNANCE_ENFORCEMENT": True, "SCIENTIFIC_INTEGRITY": True, "HUMAN_OVERSIGHT": True},
            "COMMITTEE": {"CONTRADICTION_PRESERVATION": True, "UNCERTAINTY_PRESERVATION": True, "AUDITABILITY": True},
            "EXECUTIVE": {"GOVERNANCE_ENFORCEMENT": True, "AUDITABILITY": True},
            "WORKFORCE": {"UPGRADEABILITY_GUARANTEE": True, "AUDITABILITY": True},
            "MEMORY": {"PROVENANCE_PRESERVATION": True, "REPRODUCIBILITY": True},
            "FEDERATION": {"TENANT_ISOLATION": True, "PROVENANCE_PRESERVATION": True},
        }
        audit = validator.validate_all_layers(evidence)
        assert audit.organization_compliant
        assert audit.total_failed == 0

    def test_check_upgrade_compatible(self, validator):
        evidence = {p.value: True for p in ConstitutionalPrinciple}
        assert validator.check_upgrade_compatibility(evidence)

    def test_check_upgrade_incompatible(self, validator):
        evidence = {p.value: True for p in ConstitutionalPrinciple}
        evidence["TENANT_ISOLATION"] = False
        assert not validator.check_upgrade_compatibility(evidence)

    def test_detect_conflict(self, validator):
        a = {"PROVENANCE_PRESERVATION": True, "TENANT_ISOLATION": True}
        b = {"PROVENANCE_PRESERVATION": True, "TENANT_ISOLATION": False}
        conflicts = validator.detect_conflict(a, b)
        assert "TENANT_ISOLATION" in conflicts


# ── DNA Inheritance Tests ──────────────────────────────────────

class TestDNAInheritance:

    @pytest.fixture
    def inheritance(self):
        return DNAInheritance()

    def test_encode_dna_for_every_layer(self, inheritance):
        for layer in OrganizationalLayer:
            dna = inheritance.encode_dna(f"mission-{layer.value}", layer)
            assert dna.layer == layer
            assert len(dna.principles) >= 2

    def test_planner_dna_contains_provenance(self, inheritance):
        dna = inheritance.encode_dna("m1", OrganizationalLayer.PLANNER)
        assert ConstitutionalPrinciple.PROVENANCE_PRESERVATION in dna.principles

    def test_committee_dna_contains_contradiction(self, inheritance):
        dna = inheritance.encode_dna("m2", OrganizationalLayer.COMMITTEE)
        assert ConstitutionalPrinciple.CONTRADICTION_PRESERVATION in dna.principles

    def test_verify_inheritance_correct(self, inheritance):
        dna = inheritance.encode_dna("m1", OrganizationalLayer.PLANNER)
        assert inheritance.verify_inheritance("m1", dna.principles)

    def test_verify_inheritance_insufficient(self, inheritance):
        inheritance.encode_dna("m1", OrganizationalLayer.PLANNER)
        assert not inheritance.verify_inheritance("m1", [])  # No principles claimed

    def test_get_dna(self, inheritance):
        inheritance.encode_dna("m1", OrganizationalLayer.PLANNER)
        dna = inheritance.get_dna("m1")
        assert dna is not None
        assert dna.layer == OrganizationalLayer.PLANNER

    def test_dna_provenance_unique(self, inheritance):
        d1 = inheritance.encode_dna("m1", OrganizationalLayer.PLANNER)
        d2 = inheritance.encode_dna("m2", OrganizationalLayer.PLANNER)
        assert d1.provenance_hash != d2.provenance_hash


# ── Constitutional Service Integration Tests ───────────────────

class TestConstitutionalService:

    @pytest.fixture
    def service(self):
        return ConstitutionalService()

    def test_get_constitution(self, service):
        c = service.get_constitution()
        assert c["constitution_id"] == "SYNTHERA-CONSTITUTION-v1"
        assert len(c["principles"]) == 10

    def test_get_principle(self, service):
        stmt = service.get_principle(ConstitutionalPrinciple.TENANT_ISOLATION)
        assert "tenant" in stmt.lower()

    def test_encode_all_layers(self, service):
        for layer in OrganizationalLayer:
            dna = service.encode_mission_dna(f"m-{layer.value}", layer)
            assert dna.layer == layer
            assert len(dna.principles) >= 2

    def test_verify_dna(self, service):
        dna = service.encode_mission_dna("m1", OrganizationalLayer.PLANNER)
        assert service.verify_dna("m1", dna.principles)

    def test_audit_organization_compliant(self, service):
        evidence = {
            layer.value: {p.value: True for p in LAYER_PRINCIPLES[layer]}
            for layer in OrganizationalLayer
        }
        audit = service.audit_organization(evidence)
        assert audit.organization_compliant
        assert audit.total_failed == 0

    def test_audit_organization_with_violations(self, service):
        evidence = {
            layer.value: {p.value: True for p in LAYER_PRINCIPLES[layer]}
            for layer in OrganizationalLayer
        }
        evidence["PLANNER"]["PROVENANCE_PRESERVATION"] = False

        audit = service.audit_organization(evidence)
        assert not audit.organization_compliant

    def test_upgrade_check(self, service):
        ok = {p.value: True for p in ConstitutionalPrinciple}
        assert service.check_upgrade(ok)

    def test_certification(self, service):
        cert = service.generate_certification()
        assert cert["component"] == "CONSTITUTIONAL_LAYER"
        assert cert["status"] == "RATIFIED"
        assert cert["principles"] == 10
        assert cert["layers_governed"] == 8
        assert "Constitutions define what an organization remains" in cert["principle"]


# ── Integration: Constitutional Organization ──────────────────

class TestConstitutionalOrganization:

    def test_all_layers_compliant_by_default(self):
        """When all evidence is present, the organization is fully compliant."""
        service = ConstitutionalService()

        evidence = {
            layer.value: {p.value: True for p in LAYER_PRINCIPLES[layer]}
            for layer in OrganizationalLayer
        }
        audit = service.audit_organization(evidence)
        assert audit.organization_compliant
        assert audit.total_checks > 0
        assert audit.total_passed == audit.total_checks

    def test_future_layer_inherits_automatically(self):
        """New layers automatically inherit from the constitution."""
        service = ConstitutionalService()

        dna = service.encode_mission_dna("future-component", OrganizationalLayer.PLANNER)
        assert dna.inherited_from == "SYNTHERA-CONSTITUTION-v1"
        assert len(dna.principles) == len(LAYER_PRINCIPLES[OrganizationalLayer.PLANNER])

    def test_identity_preserved_through_growth(self):
        """The constitution ensures identity survives growth."""
        service = ConstitutionalService()

        # Encode DNA for all layers
        for layer in OrganizationalLayer:
            service.encode_mission_dna(f"test-{layer.value}", layer)

        # Audit
        evidence = {
            layer.value: {p.value: True for p in LAYER_PRINCIPLES[layer]}
            for layer in OrganizationalLayer
        }
        audit = service.audit_organization(evidence)
        assert audit.organization_compliant

        constitution = service.get_constitution()
        assert constitution["version"] == "1.0.0"
        # Constitution is immutable — it doesn't change as organization grows
