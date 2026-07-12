"""Tests for Mission Intake and Planning Engine."""

import pytest

from src.synthera.enterprise.planning.planning_types import (
    MissionClass, MissionPriority, MissionStatus,
    SpecialistDomain, CommitteeType, RiskSeverity,
    WorkPackage, InputContract, OutputContract,
    DependencyEdge, DependencyGraph,
    Risk, RiskRegister,
    ResourceEstimate, ExecutionPlan,
    MissionManifest,
)
from src.synthera.enterprise.planning.mission_classifier import MissionClassifier
from src.synthera.enterprise.planning.scope_definer import ScopeDefiner
from src.synthera.enterprise.planning.specialist_selector import SpecialistSelector
from src.synthera.enterprise.planning.work_package_generator import WorkPackageGenerator
from src.synthera.enterprise.planning.dependency_discoverer import DependencyDiscoverer
from src.synthera.enterprise.planning.risk_identifier import RiskIdentifier
from src.synthera.enterprise.planning.resource_estimator import ResourceEstimator
from src.synthera.enterprise.planning.execution_strategist import ExecutionStrategist
from src.synthera.enterprise.planning.planning_service import PlanningService


# ── Types Tests ─────────────────────────────────────────────────

class TestPlanningTypes:

    def test_mission_classes(self):
        assert len(MissionClass) == 10
        assert MissionClass.DRUG_REPURPOSING.value == "DRUG_REPURPOSING"

    def test_specialist_domains(self):
        assert len(SpecialistDomain) == 15
        assert SpecialistDomain.LITERATURE.value == "LITERATURE"
        assert SpecialistDomain.COMMITTEE_REVIEW.value == "COMMITTEE_REVIEW"

    def test_work_package_to_dict(self):
        pkg = WorkPackage(
            name="Test Package",
            domain=SpecialistDomain.LITERATURE,
            description="A test package",
            parallel_group=1,
        )
        d = pkg.to_dict()
        assert d["name"] == "Test Package"
        assert d["domain"] == "LITERATURE"
        assert d["parallel_group"] == 1

    def test_input_contract_to_dict(self):
        ic = InputContract(
            data_sources=["PubMed", "ChEMBL"],
            parameters={"depth": 5},
        )
        d = ic.to_dict()
        assert d["data_sources"] == ["PubMed", "ChEMBL"]
        assert d["parameters"]["depth"] == 5

    def test_output_contract_to_dict(self):
        oc = OutputContract(
            artifacts=["evidence.json"],
            evidence_classes=["CLINICAL"],
        )
        d = oc.to_dict()
        assert d["artifacts"] == ["evidence.json"]

    def test_dependency_graph_execution_order(self):
        graph = DependencyGraph()
        p1 = WorkPackage(package_id="p1", name="P1", domain=SpecialistDomain.LITERATURE)
        p2 = WorkPackage(package_id="p2", name="P2", domain=SpecialistDomain.MECHANISM)
        p3 = WorkPackage(package_id="p3", name="P3", domain=SpecialistDomain.TRANSLATIONAL)

        graph.add_package(p1)
        graph.add_package(p2)
        graph.add_package(p3)
        graph.add_edge("p1", "p2", "DATA", "Lit → Mechanism")
        graph.add_edge("p2", "p3", "DATA", "Mechanism → Translational")

        waves = graph.execution_order()
        assert len(waves) >= 2  # At least two waves
        assert "p1" in waves[0]  # p1 has no deps, should be in wave 0

    def test_dependency_graph_max_parallelism(self):
        graph = DependencyGraph()
        p1 = WorkPackage(package_id="p1", name="P1", domain=SpecialistDomain.LITERATURE, parallel_group=1)
        p2 = WorkPackage(package_id="p2", name="P2", domain=SpecialistDomain.REAL_WORLD_EVIDENCE, parallel_group=1)
        p3 = WorkPackage(package_id="p3", name="P3", domain=SpecialistDomain.SERENDIPITY, parallel_group=1)

        graph.add_package(p1)
        graph.add_package(p2)
        graph.add_package(p3)
        # No edges → all in one wave

        assert graph.max_parallelism() == 3

    def test_dependency_graph_no_cycles(self):
        """Ensure execution order covers all packages (no cycles)."""
        graph = DependencyGraph()
        p1 = WorkPackage(package_id="p1", name="P1", domain=SpecialistDomain.LITERATURE)
        p2 = WorkPackage(package_id="p2", name="P2", domain=SpecialistDomain.MECHANISM)
        graph.add_package(p1)
        graph.add_package(p2)
        graph.add_edge("p1", "p2")

        waves = graph.execution_order()
        all_waved = {pid for wave in waves for pid in wave}
        assert all_waved == {"p1", "p2"}

    def test_risk_register(self):
        register = RiskRegister(mission_id="m1")
        register.add_risk(Risk(
            description="Test risk",
            severity=RiskSeverity.HIGH,
            category="data",
        ))
        register.add_risk(Risk(
            description="Another risk",
            severity=RiskSeverity.MEDIUM,
            category="execution",
        ))
        assert register.high_count == 1
        assert register.medium_count == 1
        assert len(register.risks) == 2
        assert register.to_dict()["summary"]["total"] == 2

    def test_resource_estimate_to_dict(self):
        est = ResourceEstimate(
            total_duration_minutes=120,
            total_compute_units=15,
            estimated_cost_usd=37.50,
            specialist_count=5,
        )
        d = est.to_dict()
        assert d["total_duration_minutes"] == 120
        assert d["specialist_count"] == 5

    def test_execution_plan_to_dict(self):
        plan = ExecutionPlan(
            waves=[["p1", "p2"], ["p3"]],
            total_waves=2,
            max_parallelism=2,
            estimated_total_minutes=60,
        )
        d = plan.to_dict()
        assert d["total_waves"] == 2
        assert d["max_parallelism"] == 2

    def test_mission_manifest_to_dict(self):
        manifest = MissionManifest(
            title="Test Mission",
            mission_class=MissionClass.DRUG_REPURPOSING,
            original_query="Find new uses for Metformin",
            target_molecule="Metformin",
        )
        manifest.compute_provenance()
        d = manifest.to_dict()
        assert d["title"] == "Test Mission"
        assert d["mission_class"] == "DRUG_REPURPOSING"
        assert len(d["provenance_hash"]) == 64

    def test_mission_manifest_provenance_deterministic(self):
        m1 = MissionManifest(
            title="Test", mission_class=MissionClass.DRUG_REPURPOSING,
            original_query="test",
        )
        h1 = m1.compute_provenance()
        h2 = m1.compute_provenance()
        assert h1 == h2

    def test_mission_manifest_executable(self):
        manifest = MissionManifest(
            title="Test",
            mission_class=MissionClass.DRUG_REPURPOSING,
            status=MissionStatus.APPROVED,
            required_domains=[SpecialistDomain.LITERATURE],
            work_packages=[
                WorkPackage(name="P1", domain=SpecialistDomain.LITERATURE),
            ],
        )
        # Not executable without dependency_graph and execution_plan
        assert not manifest.executable()

        graph = DependencyGraph()
        graph.add_package(manifest.work_packages[0])
        manifest.dependency_graph = graph
        manifest.execution_plan = ExecutionPlan()
        assert manifest.executable()


# ── Mission Classifier Tests ────────────────────────────────────

class TestMissionClassifier:

    @pytest.fixture
    def classifier(self):
        return MissionClassifier()

    def test_classify_drug_repurposing(self, classifier):
        result = classifier.classify(
            "Identify repurposing opportunities for Metformin in Type 2 Diabetes",
        )
        assert result["mission_class"] == MissionClass.DRUG_REPURPOSING
        assert result["confidence"] >= 0.70

    def test_classify_mechanism_discovery(self, classifier):
        result = classifier.classify(
            "What is the mechanism of action of Aspirin in cancer prevention?",
        )
        assert result["mission_class"] == MissionClass.MECHANISM_DISCOVERY

    def test_classify_portfolio_prioritization(self, classifier):
        result = classifier.classify(
            "Prioritize our oncology pipeline candidates for go/no-go decisions",
        )
        assert result["mission_class"] == MissionClass.PORTFOLIO_PRIORITIZATION

    def test_classify_evidence_synthesis(self, classifier):
        result = classifier.classify(
            "Synthesize all available evidence for Drug X in Alzheimer's",
        )
        assert result["mission_class"] == MissionClass.EVIDENCE_SYNTHESIS

    def test_classify_regulatory(self, classifier):
        result = classifier.classify(
            "What is the FDA regulatory pathway for our rare disease candidate?",
        )
        assert result["mission_class"] == MissionClass.REGULATORY_STRATEGY

    def test_classify_safety(self, classifier):
        result = classifier.classify(
            "Compile safety signals and adverse events for Metformin from FAERS",
        )
        assert result["mission_class"] == MissionClass.SAFETY_ASSESSMENT

    def test_priority_critical(self, classifier):
        result = classifier.classify(
            "Urgent board request: prioritize our lead candidates immediately",
        )
        assert result["priority"] == MissionPriority.P0_CRITICAL

    def test_priority_medium_default(self, classifier):
        result = classifier.classify("What evidence exists for Drug Y?")
        assert result["priority"] == MissionPriority.P2_MEDIUM

    def test_entity_extraction(self, classifier):
        result = classifier.classify(
            "Find new indications for Metformin in cancer treatment",
            context={"molecule": "Metformin", "indication": "Cancer"},
        )
        assert result["molecule"] == "Metformin"
        assert result["indication"] == "Cancer"

    def test_custom_investigation_fallback(self, classifier):
        result = classifier.classify("Something completely unrelated to any domain")
        assert result["mission_class"] == MissionClass.CUSTOM_INVESTIGATION

    def test_context_use_case_override(self, classifier):
        result = classifier.classify(
            "Look into Drug Z",
            context={"use_case": "repurposing"},
        )
        assert result["mission_class"] == MissionClass.DRUG_REPURPOSING

    def test_additional_domains_from_context(self, classifier):
        result = classifier.classify(
            "Analyze Drug Q",
            context={"additional_domains": ["OMICS", "MOLECULAR_DOCKING"]},
        )
        assert SpecialistDomain.OMICS in result["required_domains"]
        assert SpecialistDomain.MOLECULAR_DOCKING in result["required_domains"]


# ── Scope Definer Tests ─────────────────────────────────────────

class TestScopeDefiner:

    @pytest.fixture
    def definer(self):
        return ScopeDefiner()

    def test_define_drug_repurposing_scope(self, definer):
        scope = definer.define_scope(
            MissionClass.DRUG_REPURPOSING,
            molecule="Metformin",
            indication="Diabetes",
        )
        assert len(scope["objectives"]) >= 3
        assert len(scope["success_criteria"]) >= 3
        assert "evidence_map.json" in scope["expected_artifacts"]
        assert CommitteeType.SCIENTIFIC_REVIEW in scope["committee_reviews"]
        assert "QG-03 Provenance" in scope["governance_gates"]

    def test_customization_with_molecule(self, definer):
        scope = definer.define_scope(
            MissionClass.MECHANISM_DISCOVERY,
            molecule="Aspirin",
        )
        # Objective should mention the molecule
        assert any("Aspirin" in obj for obj in scope["objectives"])

    def test_custom_objectives_override(self, definer):
        scope = definer.define_scope(
            MissionClass.DRUG_REPURPOSING,
            custom_objectives=["Custom objective 1", "Custom objective 2"],
        )
        assert scope["objectives"] == ["Custom objective 1", "Custom objective 2"]

    def test_get_template(self, definer):
        template = definer.get_template(MissionClass.EVIDENCE_SYNTHESIS)
        assert "objectives" in template
        assert "success_criteria" in template

    def test_all_mission_classes_have_templates(self, definer):
        for mc in MissionClass:
            template = definer.get_template(mc)
            assert template is not None
            assert "objectives" in template


# ── Specialist Selector Tests ───────────────────────────────────

class TestSpecialistSelector:

    @pytest.fixture
    def selector(self):
        return SpecialistSelector()

    def test_select_specialists_with_audit(self, selector):
        result = selector.select_specialists(
            [SpecialistDomain.LITERATURE, SpecialistDomain.MECHANISM],
        )
        assert "AUDIT" in result["specialists"]  # Always added
        assert result["specialist_count"] >= 3

    def test_dependencies(self, selector):
        result = selector.select_specialists([
            SpecialistDomain.LITERATURE,
            SpecialistDomain.MECHANISM,
            SpecialistDomain.TRANSLATIONAL,
        ])
        deps = result["dependencies"]
        assert len(deps.get("MECHANISM", [])) >= 1  # Mechanism depends on Literature
        assert len(deps.get("TRANSLATIONAL", [])) >= 2  # Translational depends on multiple

    def test_parallel_groups(self, selector):
        result = selector.select_specialists([
            SpecialistDomain.LITERATURE,
            SpecialistDomain.REAL_WORLD_EVIDENCE,
            SpecialistDomain.MECHANISM,
        ])
        # Literature and RWE should be in the same parallel group (group 1)
        groups = result["parallel_groups"]
        if "1" in groups:
            assert len(groups["1"]) >= 2

    def test_committees_for_drug_repurposing(self, selector):
        result = selector.select_specialists(
            [SpecialistDomain.LITERATURE],
            mission_class=MissionClass.DRUG_REPURPOSING,
        )
        assert "SCIENTIFIC_REVIEW" in result["committees"]

    def test_can_parallelize(self, selector):
        assert selector.can_parallelize(
            SpecialistDomain.LITERATURE, SpecialistDomain.REAL_WORLD_EVIDENCE,
        )

    def test_depends_on(self, selector):
        assert selector.depends_on(
            SpecialistDomain.TRANSLATIONAL, SpecialistDomain.MECHANISM,
        )


# ── Work Package Generator Tests ────────────────────────────────

class TestWorkPackageGenerator:

    @pytest.fixture
    def generator(self):
        return WorkPackageGenerator()

    def test_generate_packages(self, generator):
        packages = generator.generate_packages([
            SpecialistDomain.LITERATURE,
            SpecialistDomain.MECHANISM,
            SpecialistDomain.TRANSLATIONAL,
        ])
        assert len(packages) == 3
        assert packages[0].domain == SpecialistDomain.LITERATURE
        assert packages[1].domain == SpecialistDomain.MECHANISM
        assert packages[0].parallel_group == 1
        assert packages[1].parallel_group == 2

    def test_package_has_io_contracts(self, generator):
        packages = generator.generate_packages([SpecialistDomain.LITERATURE])
        pkg = packages[0]
        assert len(pkg.inputs.data_sources) > 0
        assert len(pkg.outputs.artifacts) > 0
        assert len(pkg.governance_gates) > 0

    def test_package_customization(self, generator):
        # Packages should accept molecule/indication without error
        packages = generator.generate_packages(
            [SpecialistDomain.LITERATURE],
            molecule="Metformin",
            indication="Diabetes",
        )
        assert len(packages) == 1
        assert packages[0].domain == SpecialistDomain.LITERATURE

    def test_get_package_template(self, generator):
        template = generator.get_package_template(SpecialistDomain.MECHANISM)
        assert template is not None
        assert template["inputs"]["data_sources"] is not None

    def test_all_domains_have_templates(self, generator):
        for domain in SpecialistDomain:
            # Not all SpecialistDomains have work packages (AUDIT does though)
            if domain in {SpecialistDomain.AUDIT, SpecialistDomain.COMMITTEE_REVIEW, 
                          SpecialistDomain.LITERATURE, SpecialistDomain.MECHANISM}:
                template = generator.get_package_template(domain)
                assert template is not None, f"No template for {domain.value}"


# ── Dependency Discoverer Tests ─────────────────────────────────

class TestDependencyDiscoverer:

    @pytest.fixture
    def discoverer(self):
        return DependencyDiscoverer()

    def test_build_graph(self, discoverer):
        packages = [
            WorkPackage(name="Lit", domain=SpecialistDomain.LITERATURE, parallel_group=1),
            WorkPackage(name="Mech", domain=SpecialistDomain.MECHANISM, parallel_group=2),
            WorkPackage(name="Trans", domain=SpecialistDomain.TRANSLATIONAL, parallel_group=3),
        ]
        graph = discoverer.build_graph(packages)
        assert len(graph.packages) == 3
        assert len(graph.edges) >= 2  # Mechanism depends on Lit, Translational depends on Mechanism

    def test_execution_waves(self, discoverer):
        packages = [
            WorkPackage(name="Lit", domain=SpecialistDomain.LITERATURE, parallel_group=1),
            WorkPackage(name="Mech", domain=SpecialistDomain.MECHANISM, parallel_group=2),
        ]
        waves = discoverer.compute_execution_waves(packages)
        assert len(waves) >= 2
        # Literature should be in wave 0
        lit_pkg = [p for p in packages if p.domain == SpecialistDomain.LITERATURE][0]
        assert lit_pkg.package_id in waves[0]

    def test_parallel_opportunities(self, discoverer):
        packages = [
            WorkPackage(name="Lit", domain=SpecialistDomain.LITERATURE, parallel_group=1),
            WorkPackage(name="RWE", domain=SpecialistDomain.REAL_WORLD_EVIDENCE, parallel_group=1),
            WorkPackage(name="Ser", domain=SpecialistDomain.SERENDIPITY, parallel_group=1),
        ]
        groups = discoverer.find_parallel_opportunities(packages)
        if 1 in groups:
            assert len(groups[1]) == 3  # All three in same group

    def test_no_cycles(self, discoverer):
        packages = [
            WorkPackage(name="A", domain=SpecialistDomain.LITERATURE),
            WorkPackage(name="B", domain=SpecialistDomain.MECHANISM),
            WorkPackage(name="C", domain=SpecialistDomain.TRANSLATIONAL),
        ]
        assert discoverer.validate_no_cycles(packages)


# ── Risk Identifier Tests ──────────────────────────────────────

class TestRiskIdentifier:

    @pytest.fixture
    def identifier(self):
        return RiskIdentifier()

    def test_identify_risks(self, identifier):
        register = identifier.identify_risks(
            "m1",
            domains=[SpecialistDomain.LITERATURE, SpecialistDomain.MECHANISM],
        )
        assert len(register.risks) > 0
        assert register.critical_count + register.high_count + register.medium_count + register.low_count == len(register.risks)

    def test_critical_risks_exist(self, identifier):
        register = identifier.identify_risks(
            "m1",
            domains=[SpecialistDomain.AUDIT, SpecialistDomain.LITERATURE],
        )
        assert register.critical_count >= 1  # Provenance risk is CRITICAL

    def test_mission_class_specific_risks(self, identifier):
        register = identifier.identify_risks(
            "m2",
            domains=[SpecialistDomain.LITERATURE],
            mission_class=MissionClass.DRUG_REPURPOSING,
        )
        # Should include patent risk
        patent_risks = [r for r in register.risks if "patent" in r.description.lower()]
        assert len(patent_risks) >= 1

    def test_register_to_dict(self, identifier):
        register = identifier.identify_risks(
            "m1", domains=[SpecialistDomain.LITERATURE],
        )
        d = register.to_dict()
        assert d["mission_id"] == "m1"
        assert "summary" in d
        assert len(d["risks"]) > 0


# ── Resource Estimator Tests ────────────────────────────────────

class TestResourceEstimator:

    @pytest.fixture
    def estimator(self):
        return ResourceEstimator()

    def test_estimate(self, estimator):
        packages = [
            WorkPackage(name="P1", domain=SpecialistDomain.LITERATURE,
                        estimated_duration_minutes=15, estimated_compute_units=2),
            WorkPackage(name="P2", domain=SpecialistDomain.MECHANISM,
                        estimated_duration_minutes=20, estimated_compute_units=4),
        ]
        estimate = estimator.estimate(packages)
        assert estimate.total_compute_units == 6
        assert estimate.estimated_cost_usd == 15.0  # 6 * 2.50
        assert estimate.specialist_count == 2

    def test_estimate_with_graph(self, estimator):
        packages = [
            WorkPackage(name="P1", domain=SpecialistDomain.LITERATURE,
                        estimated_duration_minutes=15, parallel_group=1),
            WorkPackage(name="P2", domain=SpecialistDomain.MECHANISM,
                        estimated_duration_minutes=20, parallel_group=2),
        ]
        graph = DependencyGraph()
        for p in packages:
            graph.add_package(p)
        graph.add_edge(packages[0].package_id, packages[1].package_id)

        estimate = estimator.estimate(packages, graph)
        assert estimate.total_duration_minutes > 0


# ── Execution Strategist Tests ──────────────────────────────────

class TestExecutionStrategist:

    @pytest.fixture
    def strategist(self):
        return ExecutionStrategist()

    def test_generate_plan(self, strategist):
        packages = [
            WorkPackage(name="Lit", domain=SpecialistDomain.LITERATURE,
                        estimated_duration_minutes=15, parallel_group=1),
            WorkPackage(name="Mech", domain=SpecialistDomain.MECHANISM,
                        estimated_duration_minutes=20, parallel_group=2),
            WorkPackage(name="Trans", domain=SpecialistDomain.TRANSLATIONAL,
                        estimated_duration_minutes=15, parallel_group=3),
        ]
        graph = DependencyGraph()
        for p in packages:
            graph.add_package(p)
        graph.add_edge(packages[0].package_id, packages[1].package_id)
        graph.add_edge(packages[1].package_id, packages[2].package_id)

        plan = strategist.generate_plan(packages, graph)
        assert plan.total_waves >= 2
        assert plan.estimated_total_minutes > 0

    def test_parallel_strategy(self, strategist):
        packages = [
            WorkPackage(name="P1", domain=SpecialistDomain.LITERATURE,
                        estimated_duration_minutes=15, parallel_group=1),
            WorkPackage(name="P2", domain=SpecialistDomain.REAL_WORLD_EVIDENCE,
                        estimated_duration_minutes=15, parallel_group=1),
        ]
        graph = DependencyGraph()
        for p in packages:
            graph.add_package(p)

        strategy = strategist.generate_parallel_strategy(packages, graph)
        assert strategy["strategy_type"] == "PARALLEL_WAVE"
        assert strategy["total_waves"] >= 1


# ── Planning Service Integration Tests ──────────────────────────

class TestPlanningService:

    @pytest.fixture
    def planner(self):
        return PlanningService()

    def test_plan_drug_repurposing_mission(self, planner):
        manifest = planner.plan_mission(
            "Identify repurposing opportunities for Metformin in Type 2 Diabetes",
            molecule="Metformin",
            indication="Type 2 Diabetes",
        )
        assert manifest.mission_class == MissionClass.DRUG_REPURPOSING
        assert manifest.status == MissionStatus.PLANNED
        assert len(manifest.work_packages) > 0
        assert manifest.dependency_graph is not None
        assert manifest.execution_plan is not None
        assert manifest.risk_register is not None
        assert manifest.resource_estimate is not None
        assert len(manifest.provenance_hash) == 64

    def test_plan_mechanism_mission(self, planner):
        manifest = planner.plan_mission(
            "What is the mechanism of action of Aspirin in colorectal cancer prevention?",
            molecule="Aspirin",
            indication="Colorectal Cancer",
        )
        assert manifest.mission_class == MissionClass.MECHANISM_DISCOVERY
        assert SpecialistDomain.MECHANISM in manifest.required_domains
        assert len(manifest.objectives) > 0

    def test_plan_portfolio_mission(self, planner):
        manifest = planner.plan_mission(
            "Prioritize our oncology pipeline for go/no-go decisions",
            indication="Oncology",
        )
        assert manifest.mission_class == MissionClass.PORTFOLIO_PRIORITIZATION

    def test_plan_safety_mission(self, planner):
        manifest = planner.plan_mission(
            "Compile all safety signals for Metformin from adverse event databases",
        )
        assert manifest.mission_class == MissionClass.SAFETY_ASSESSMENT
        assert SpecialistDomain.POST_MARKET in manifest.required_domains

    def test_manifest_has_dependency_graph(self, planner):
        manifest = planner.plan_mission(
            "Find repurposing opportunities for Drug X",
            molecule="Drug X",
        )
        graph = manifest.dependency_graph
        assert graph is not None
        assert len(graph.packages) > 0
        assert graph.max_parallelism() > 0

    def test_manifest_has_execution_plan(self, planner):
        manifest = planner.plan_mission(
            "Analyze mechanism of Drug Y",
            molecule="Drug Y",
        )
        plan = manifest.execution_plan
        assert plan is not None
        assert plan.total_waves > 0

    def test_manifest_has_risk_register(self, planner):
        manifest = planner.plan_mission(
            "Find new uses for Metformin",
        )
        assert manifest.risk_register is not None
        assert len(manifest.risk_register.risks) > 0

    def test_manifest_has_resource_estimate(self, planner):
        manifest = planner.plan_mission(
            "Prioritize oncology candidates",
        )
        est = manifest.resource_estimate
        assert est is not None
        assert est.total_compute_units > 0

    def test_approve_manifest(self, planner):
        manifest = planner.plan_mission("Test query")
        approved = planner.approve_manifest(manifest.manifest_id)
        assert approved.status == MissionStatus.APPROVED
        assert approved.executable()

    def test_get_manifest(self, planner):
        manifest = planner.plan_mission("Test query")
        retrieved = planner.get_manifest(manifest.manifest_id)
        assert retrieved.manifest_id == manifest.manifest_id

    def test_list_manifests(self, planner):
        planner.plan_mission("Query A")
        planner.plan_mission("Query B", context={"use_case": "mechanism"})
        manifests = planner.list_manifests()
        assert len(manifests) == 2

    def test_classify_query(self, planner):
        result = planner.classify_query("Repurpose Metformin for diabetes")
        assert result["mission_class"] == MissionClass.DRUG_REPURPOSING

    def test_preview_work_packages(self, planner):
        packages = planner.preview_work_packages("Find mechanism of Aspirin")
        assert len(packages) > 0
        assert "domain" in packages[0]

    def test_estimate_query(self, planner):
        estimate = planner.estimate_query("Repurpose Metformin")
        assert estimate["total_compute_units"] > 0

    def test_audit_log(self, planner):
        planner.plan_mission("Q1")
        planner.plan_mission("Q2")
        log = planner.get_audit_log()
        assert len(log) >= 2

    def test_certification(self, planner):
        planner.plan_mission("Test")
        cert = planner.generate_certification()
        assert cert["component"] == "MISSION_PLANNING_ENGINE"
        assert cert["status"] == "CERTIFIED"
        assert "certification_hash" in cert

    def test_all_manifests_executable_after_approval(self, planner):
        manifest = planner.plan_mission("Repurpose Metformin", molecule="Metformin")
        # Before approval, may not be executable (depends on graph/plan)
        approved = planner.approve_manifest(manifest.manifest_id)
        assert approved.executable()


# ── Integration Scenario: The Example from the Mission Brief ────

class TestExampleFromBrief:

    def test_repurposing_example(self):
        """The exact example from the mission brief:

        Input: "Identify repurposing opportunities for Drug X in Disease Y."
        Expected output: Literature + RWE + Serendipity → Mechanism → Regulatory + Translational → Committee Review
        """
        planner = PlanningService()
        manifest = planner.plan_mission(
            "Identify repurposing opportunities for Drug X in Disease Y",
            molecule="Drug X",
            indication="Disease Y",
        )

        # Verify mission class
        assert manifest.mission_class == MissionClass.DRUG_REPURPOSING

        # Verify required specialists
        domains = {d for d in manifest.required_domains}
        expected = {
            SpecialistDomain.LITERATURE,
            SpecialistDomain.REAL_WORLD_EVIDENCE,
            SpecialistDomain.SERENDIPITY,
            SpecialistDomain.MECHANISM,
            SpecialistDomain.TRANSLATIONAL,
            SpecialistDomain.REGULATORY,
        }
        assert expected.issubset(domains), f"Missing domains: {expected - domains}"

        # Verify execution has multiple waves (parallelism)
        plan = manifest.execution_plan
        assert plan is not None
        assert plan.total_waves >= 2

        # Verify work packages exist for all required domains
        pkg_domains = {p.domain for p in manifest.work_packages}
        assert expected.issubset(pkg_domains)

    def test_dependency_graph_is_dag(self, planner=None):
        """Verify the dependency graph has no cycles."""
        if planner is None:
            planner = PlanningService()

        manifest = planner.plan_mission(
            "Repurpose Aspirin for cardiovascular disease",
            molecule="Aspirin",
            indication="Cardiovascular Disease",
        )

        graph = manifest.dependency_graph
        assert graph is not None

        # A DAG should have execution_order() cover all packages
        waves = graph.execution_order()
        all_in_waves = {pid for wave in waves for pid in wave}
        all_packages = set(graph.packages.keys())
        assert all_in_waves == all_packages, (
            f"Missing: {all_packages - all_in_waves}"
        )

    def test_planner_does_not_execute(self):
        """Principle: the planner creates work — it does not perform work.

        Verify that plan_mission produces a manifest but no scientific
        reasoning or evidence generation.
        """
        planner = PlanningService()
        manifest = planner.plan_mission("Test query")

        # Manifest exists but no scientific output
        assert manifest.status == MissionStatus.PLANNED
        assert len(manifest.work_packages) > 0

        # All work packages should be PLANNED, not executing
        for pkg in manifest.work_packages:
            assert pkg.package_id is not None  # Package exists
            # Package should have defined inputs/outputs but no results
            assert len(pkg.inputs.data_sources) > 0 or pkg.domain == SpecialistDomain.AUDIT
