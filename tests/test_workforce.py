"""Tests for Specialist Workforce Layer — MISSION-M9."""

import pytest

from src.synthera.enterprise.workforce.workforce_types import (
    LifecycleStage, SkillCategory, CompatibilityStatus,
    Skill, SpecialistDefinition, WorkforceCatalog, LifecycleRecord,
    VALID_TRANSITIONS,
)
from src.synthera.enterprise.workforce.workforce_modules import (
    CapabilityRegistry, LifecycleManager, WorkforceCatalogManager,
)
from src.synthera.enterprise.workforce.workforce_service import WorkforceService


# ── Types Tests ─────────────────────────────────────────────────

class TestWorkforceTypes:

    def test_lifecycle_stages(self):
        assert len(LifecycleStage) == 8
        assert LifecycleStage.DISCOVERED.value == "DISCOVERED"

    def test_valid_transitions(self):
        assert LifecycleStage.CERTIFIED in VALID_TRANSITIONS[LifecycleStage.REGISTERED]
        assert LifecycleStage.RETIRED in VALID_TRANSITIONS[LifecycleStage.DEPRECATED]
        assert LifecycleStage.FAILED in VALID_TRANSITIONS[LifecycleStage.DEPLOYED]

    def test_skill_to_dict(self):
        s = Skill(name="Literature Mining", category=SkillCategory.SCIENTIFIC,
                  input_artifacts=["query"], output_artifacts=["evidence.json"])
        d = s.to_dict()
        assert d["name"] == "Literature Mining"
        assert d["category"] == "SCIENTIFIC"

    def test_specialist_transition(self):
        spec = SpecialistDefinition(domain="LITERATURE")
        assert spec.lifecycle == LifecycleStage.DISCOVERED
        assert spec.transition_to(LifecycleStage.REGISTERED)
        assert spec.lifecycle == LifecycleStage.REGISTERED

    def test_specialist_invalid_transition(self):
        spec = SpecialistDefinition(domain="LITERATURE")
        assert not spec.transition_to(LifecycleStage.DEPLOYED)  # Can't skip stages

    def test_specialist_is_active(self):
        spec = SpecialistDefinition(domain="LIT")
        spec.lifecycle = LifecycleStage.DEPLOYED
        assert spec.is_active()

    def test_specialist_to_dict(self):
        spec = SpecialistDefinition(
            name="Literature Specialist",
            domain="LITERATURE",
            version="1.0.0",
            skills=[Skill(name="Evidence Mining")],
            supported_mission_classes=["DRUG_REPURPOSING"],
        )
        d = spec.to_dict()
        assert d["domain"] == "LITERATURE"
        assert len(d["skills"]) == 1

    def test_lifecycle_record_to_dict(self):
        rec = LifecycleRecord(
            specialist_id="s1",
            from_stage=LifecycleStage.REGISTERED,
            to_stage=LifecycleStage.CERTIFIED,
            reason="Certification passed",
        )
        d = rec.to_dict()
        assert d["reason"] == "Certification passed"


# ── Capability Registry Tests ──────────────────────────────────

class TestCapabilityRegistry:

    @pytest.fixture
    def registry(self):
        return CapabilityRegistry()

    def test_register_and_get(self, registry):
        spec = SpecialistDefinition(domain="LITERATURE", version="1.0.0")
        registry.register(spec)
        assert registry.get("LITERATURE") == spec

    def test_get_latest(self, registry):
        registry.register(SpecialistDefinition(domain="LIT", version="1.0.0"))
        registry.register(SpecialistDefinition(domain="LIT", version="1.1.0"))
        latest = registry.get_latest("LIT")
        assert latest.version == "1.1.0"

    def test_find_by_skill(self, registry):
        spec = SpecialistDefinition(
            domain="LIT",
            skills=[Skill(name="Evidence Mining")]
        )
        registry.register(spec)
        results = registry.find_by_skill("Evidence Mining")
        assert len(results) == 1

    def test_find_by_mission_class(self, registry):
        spec = SpecialistDefinition(
            domain="LIT",
            supported_mission_classes=["DRUG_REPURPOSING"],
        )
        registry.register(spec)
        results = registry.find_by_mission_class("DRUG_REPURPOSING")
        assert len(results) == 1

    def test_list_active(self, registry):
        s1 = SpecialistDefinition(domain="LIT", lifecycle=LifecycleStage.DEPLOYED)
        s2 = SpecialistDefinition(domain="MECH", lifecycle=LifecycleStage.DISCOVERED)
        registry.register(s1)
        registry.register(s2)
        active = registry.list_active()
        assert len(active) == 1


# ── Lifecycle Manager Tests ─────────────────────────────────────

class TestLifecycleManager:

    @pytest.fixture
    def mgr(self):
        return LifecycleManager(CapabilityRegistry())

    def test_full_lifecycle(self, mgr):
        spec = SpecialistDefinition(domain="LIT", name="Literature")

        mgr.discover(spec)
        assert spec.lifecycle == LifecycleStage.DISCOVERED

        mgr.register_specialist(spec)
        assert spec.lifecycle == LifecycleStage.REGISTERED

        mgr.certify("LIT")
        assert spec.lifecycle == LifecycleStage.CERTIFIED

        mgr.deploy("LIT")
        assert spec.lifecycle == LifecycleStage.DEPLOYED

        mgr.deprecate("LIT", reason="Replaced by v2")
        assert spec.lifecycle == LifecycleStage.DEPRECATED

        mgr.retire("LIT")
        assert spec.lifecycle == LifecycleStage.RETIRED

    def test_upgrade_creates_new_version(self, mgr):
        spec = SpecialistDefinition(domain="LIT", version="1.0.0")
        mgr.discover(spec)
        mgr.register_specialist(spec)
        mgr.certify("LIT")
        mgr.deploy("LIT")

        record, new_spec = mgr.upgrade("LIT", "2.0.0", "1.0.0")
        assert new_spec.version == "2.0.0"
        assert new_spec.lifecycle == LifecycleStage.CERTIFIED
        assert spec.lifecycle == LifecycleStage.UPGRADING
        assert spec.successor_version == "2.0.0"

    def test_lifecycle_history(self, mgr):
        spec = SpecialistDefinition(domain="LIT")
        mgr.discover(spec)
        mgr.register_specialist(spec)
        history = mgr.get_lifecycle_history(spec.specialist_id)
        assert len(history) == 2

    def test_invalid_transition_raises(self, mgr):
        spec = SpecialistDefinition(domain="LIT")
        mgr.discover(spec)
        with pytest.raises(ValueError):
            mgr.deploy("LIT")  # Can't deploy from DISCOVERED


# ── Workforce Catalog Tests ────────────────────────────────────

class TestWorkforceCatalog:

    @pytest.fixture
    def catalog(self):
        reg = CapabilityRegistry()
        return WorkforceCatalogManager(reg)

    def test_generate_catalog(self, catalog):
        reg = catalog.registry
        reg.register(SpecialistDefinition(domain="LIT", lifecycle=LifecycleStage.DEPLOYED))
        reg.register(SpecialistDefinition(domain="MECH", lifecycle=LifecycleStage.CERTIFIED))
        cat = catalog.generate_catalog()
        assert cat.total_specialists == 2
        assert cat.active_specialists == 2

    def test_skill_inventory(self, catalog):
        reg = catalog.registry
        reg.register(SpecialistDefinition(
            domain="LIT",
            skills=[Skill(name="Evidence Mining", category=SkillCategory.SCIENTIFIC),
                     Skill(name="Text Analysis", category=SkillCategory.ANALYTICAL)],
        ))
        inv = catalog.skill_inventory()
        assert inv["total_specialists"] == 1
        assert inv["total_skills"] == 2

    def test_compatibility_matrix(self, catalog):
        reg = catalog.registry
        reg.register(SpecialistDefinition(domain="LIT", version="1.0.0",
                                          output_contracts=["lit.json"]))
        reg.register(SpecialistDefinition(domain="MECH", version="1.0.0",
                                          input_contracts=["lit.json"]))
        matrix = catalog.compatibility_matrix()
        assert len(matrix) == 1
        assert matrix[0]["status"] == "COMPATIBLE"


# ── Workforce Service Integration Tests ────────────────────────

class TestWorkforceService:

    @pytest.fixture
    def service(self):
        return WorkforceService()

    def test_onboard_specialist(self, service):
        spec = service.onboard_specialist(
            name="Literature Mining Specialist",
            domain="LITERATURE",
            description="Mines literature for evidence",
            version="1.0.0",
            skills=[Skill(name="Evidence Mining", category=SkillCategory.SCIENTIFIC)],
            input_contracts=["search_query"],
            output_contracts=["literature_evidence.json"],
            supported_missions=["DRUG_REPURPOSING", "EVIDENCE_SYNTHESIS"],
        )
        assert spec.lifecycle == LifecycleStage.DEPLOYED
        assert spec.domain == "LITERATURE"

    def test_onboard_multiple_specialists(self, service):
        service.onboard_specialist("Lit", "LITERATURE")
        service.onboard_specialist("Mech", "MECHANISM")
        service.onboard_specialist("RWE", "REAL_WORLD_EVIDENCE")

        assert len(service.list_active()) == 3
        assert len(service.list_domains()) == 3

    def test_upgrade_specialist(self, service):
        service.onboard_specialist("Lit", "LITERATURE", version="1.0.0")
        upgraded = service.upgrade_specialist("LITERATURE", "2.0.0", "1.0.0")
        assert upgraded.version == "2.0.0"

    def test_deprecate_and_retire(self, service):
        service.onboard_specialist("Lit", "LITERATURE")
        service.deprecate_specialist("LITERATURE", reason="Replaced")
        spec = service.get_specialist("LITERATURE")
        assert spec.lifecycle == LifecycleStage.DEPRECATED

        service.retire_specialist("LITERATURE")
        assert spec.lifecycle == LifecycleStage.RETIRED

    def test_find_by_skill(self, service):
        service.onboard_specialist(
            "Lit", "LITERATURE",
            skills=[Skill(name="Evidence Mining")],
        )
        results = service.find_by_skill("Evidence Mining")
        assert len(results) == 1

    def test_find_by_mission(self, service):
        service.onboard_specialist(
            "Lit", "LITERATURE",
            supported_missions=["DRUG_REPURPOSING"],
        )
        results = service.find_by_mission("DRUG_REPURPOSING")
        assert len(results) == 1

    def test_get_catalog(self, service):
        service.onboard_specialist("A", "DOMAIN_A")
        service.onboard_specialist("B", "DOMAIN_B")
        cat = service.get_catalog()
        assert cat["total_specialists"] == 2
        assert cat["active_specialists"] == 2

    def test_skill_inventory(self, service):
        service.onboard_specialist(
            "Lit", "LITERATURE",
            skills=[
                Skill(name="Evidence Mining", category=SkillCategory.SCIENTIFIC),
                Skill(name="NLP", category=SkillCategory.COMPUTATIONAL),
            ],
        )
        inv = service.get_skill_inventory()
        assert inv["total_skills"] == 2
        assert "SCIENTIFIC" in inv["skills_by_category"]

    def test_lifecycle_history(self, service):
        spec = service.onboard_specialist("Lit", "LITERATURE")
        history = service.get_lifecycle_history(spec.specialist_id)
        assert len(history) >= 4  # DISCOVER → REGISTER → CERTIFY → DEPLOY

    def test_new_specialist_added_without_reorganization(self, service):
        """Organizations scale by adding specialists — no reorganization needed."""
        domains_before = set(service.list_domains())

        # Add a brand new domain
        service.onboard_specialist(
            "Genomics Specialist",
            "GENOMICS",
            skills=[Skill(name="Variant Analysis", category=SkillCategory.SCIENTIFIC)],
            supported_missions=["TARGET_IDENTIFICATION"],
        )

        domains_after = set(service.list_domains())
        assert "GENOMICS" in domains_after
        assert len(domains_after) == len(domains_before) + 1

    def test_certification(self, service):
        service.onboard_specialist("Lit", "LITERATURE")
        cert = service.generate_certification()
        assert cert["component"] == "WORKFORCE_LAYER"
        assert cert["active_specialists"] == 1
        assert cert["principle"] == "Organizations scale by adding specialists."


# ── Integration: Full Workforce Lifecycle ─────────────────────

class TestFullWorkforceLifecycle:

    def test_complete_specialist_lifecycle(self):
        """Full lifecycle: onboard → upgrade → deprecate → retire."""
        service = WorkforceService()

        # Onboard
        spec = service.onboard_specialist(
            "Lit v1", "LITERATURE", version="1.0.0",
            skills=[Skill(name="Evidence Mining")],
        )
        assert spec.lifecycle == LifecycleStage.DEPLOYED

        # Upgrade
        v2 = service.upgrade_specialist("LITERATURE", "2.0.0", "1.0.0")
        assert v2.version == "2.0.0"
        old = service.get_specialist("LITERATURE", "1.0.0")
        assert old.lifecycle == LifecycleStage.UPGRADING

        # Deprecate old
        service.deprecate_specialist("LITERATURE", "1.0.0")
        assert old.lifecycle == LifecycleStage.DEPRECATED

        # Retire old
        service.retire_specialist("LITERATURE", "1.0.0")
        assert old.lifecycle == LifecycleStage.RETIRED

        # New version still active
        active = service.get_specialist("LITERATURE", "2.0.0")
        assert active.lifecycle == LifecycleStage.CERTIFIED

    def test_organization_scales_by_adding_specialists(self):
        """Principle: Organizations scale by adding people.
                     Software organizations scale by adding specialists."""
        service = WorkforceService()

        # Build a full workforce incrementally
        domains = [
            ("LITERATURE", [Skill(name="Evidence Mining")]),
            ("REAL_WORLD_EVIDENCE", [Skill(name="RWE Analysis")]),
            ("MECHANISM", [Skill(name="Pathway Mapping"), Skill(name="Graph Prediction")]),
            ("TRANSLATIONAL", [Skill(name="Translational Assessment")]),
            ("REGULATORY", [Skill(name="Regulatory Strategy")]),
            ("GENOMICS", [Skill(name="Variant Analysis")]),
            ("SAFETY", [Skill(name="Safety Signal Detection")]),
        ]

        for i, (domain, skills) in enumerate(domains):
            service.onboard_specialist(
                f"{domain} Specialist", domain,
                skills=skills,
            )
            assert len(service.list_active()) == i + 1

        # Full workforce
        inv = service.get_skill_inventory()
        assert inv["total_specialists"] == 7
        assert inv["total_skills"] >= 8
        assert inv["domains"] == 7

        # Organization scaled without reorganization
        assert len(service.list_domains()) == 7
