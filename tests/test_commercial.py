"""Tests for Commercial Enablement — MISSION-M4."""

import pytest

from src.synthera.enterprise.commercial.commercial_types import (
    PilotStage, PilotHealth, DemoScenario, PricingTier,
    DemoConfig, DemoSession,
    PilotCustomer, PilotChecklist,
    ROICalculation,
    BattleCard, SalesFAQ,
    CustomerHealthScore, QBRTemplate,
    CommercialReadinessCertification,
)
from src.synthera.enterprise.commercial.demo_builder import DemoBuilder
from src.synthera.enterprise.commercial.pilot_kit import PilotKit
from src.synthera.enterprise.commercial.roi_calculator import ROICalculator
from src.synthera.enterprise.commercial.sales_enablement import SalesEnablement
from src.synthera.enterprise.commercial.customer_success import CustomerSuccess
from src.synthera.enterprise.commercial.commercial_service import CommercialService


# ── Types Tests ─────────────────────────────────────────────────

class TestCommercialTypes:

    def test_pilot_stages(self):
        assert PilotStage.RECRUITMENT.value == "RECRUITMENT"
        assert PilotStage.CONVERSION.value == "CONVERSION"
        assert len(PilotStage) == 9

    def test_demo_scenarios(self):
        assert DemoScenario.DRUG_REPURPOSING
        assert DemoScenario.MECHANISM_DISCOVERY
        assert len(DemoScenario) == 6

    def test_pricing_tiers(self):
        assert PricingTier.TRIAL
        assert PricingTier.ENTERPRISE
        assert len(PricingTier) == 4

    def test_demo_config_to_dict(self):
        config = DemoConfig(
            scenario=DemoScenario.DRUG_REPURPOSING,
            target_molecule="Metformin",
            branding_enabled=True,
        )
        d = config.to_dict()
        assert d["scenario"] == "DRUG_REPURPOSING"
        assert d["target_molecule"] == "Metformin"
        assert d["branding_enabled"] is True

    def test_demo_session_to_dict(self):
        session = DemoSession(
            config=DemoConfig(),
            tenant_id="demo-abc123",
            landing_url="https://demo.synthera.ai/abc",
        )
        d = session.to_dict()
        assert d["tenant_id"] == "demo-abc123"
        assert "config" in d

    def test_pilot_customer_to_dict(self):
        customer = PilotCustomer(
            organization_name="Acme Pharma",
            contact_name="Jane Doe",
            stage=PilotStage.RECRUITMENT,
        )
        d = customer.to_dict()
        assert d["organization_name"] == "Acme Pharma"
        assert d["stage"] == "RECRUITMENT"

    def test_roi_calculation_to_dict(self):
        calc = ROICalculation(
            organization_name="Test Corp",
            annual_r_and_d_spend_usd=50000000.0,
            net_annual_benefit_usd=5000000.0,
            roi_multiple=12.5,
        )
        d = calc.to_dict()
        assert d["organization_name"] == "Test Corp"
        assert d["roi_multiple"] == 12.5

    def test_battle_card_to_dict(self):
        card = BattleCard(
            competitor_name="Competitor X",
            synthera_advantages=["Faster", "Cheaper"],
            win_themes=["Speed", "Quality"],
        )
        d = card.to_dict()
        assert d["competitor_name"] == "Competitor X"
        assert len(d["synthera_advantages"]) == 2

    def test_sales_faq_to_dict(self):
        faq = SalesFAQ(
            category="pricing",
            question="How much?",
            answer="It depends.",
        )
        d = faq.to_dict()
        assert d["category"] == "pricing"
        assert d["question"] == "How much?"

    def test_customer_health_score_to_dict(self):
        hs = CustomerHealthScore(
            customer_id="cust-1",
            overall_score=85.0,
        )
        d = hs.to_dict()
        assert d["overall_score"] == 85.0

    def test_qbr_template_to_dict(self):
        qbr = QBRTemplate(
            customer_id="cust-1",
            quarter="Q3",
            year=2026,
            executive_summary="Great quarter.",
        )
        d = qbr.to_dict()
        assert d["quarter"] == "Q3"
        assert d["year"] == 2026

    def test_commercial_readiness_certification(self):
        cert = CommercialReadinessCertification(
            demo_environment_ready=True,
            pilot_toolkit_ready=True,
            onboarding_flow_ready=True,
            sales_materials_ready=True,
            roi_package_ready=True,
            executive_package_ready=True,
            pilot_playbooks_ready=True,
            customer_success_ready=True,
            support_handoff_ready=True,
        )
        readiness = cert.compute_readiness()
        assert readiness == 100.0
        assert cert.overall_ready is True

    def test_commercial_readiness_not_ready(self):
        cert = CommercialReadinessCertification(
            demo_environment_ready=True,
            pilot_toolkit_ready=False,
            onboarding_flow_ready=False,
            sales_materials_ready=True,
            roi_package_ready=True,
            executive_package_ready=True,
            pilot_playbooks_ready=True,
            customer_success_ready=False,
            support_handoff_ready=True,
        )
        readiness = cert.compute_readiness()
        assert readiness < 100.0
        assert not cert.overall_ready

    def test_commercial_readiness_hash(self):
        cert = CommercialReadinessCertification(
            demo_environment_ready=True,
            pilot_toolkit_ready=True,
            onboarding_flow_ready=True,
            sales_materials_ready=True,
            roi_package_ready=True,
            executive_package_ready=True,
            pilot_playbooks_ready=True,
            customer_success_ready=True,
            support_handoff_ready=True,
        )
        cert.compute_readiness()
        h1 = cert.compute_hash()
        h2 = cert.compute_hash()
        assert h1 == h2  # Deterministic
        assert len(h1) == 64  # SHA-256


# ── Demo Builder Tests ──────────────────────────────────────────

class TestDemoBuilder:

    @pytest.fixture
    def builder(self):
        return DemoBuilder()

    def test_create_demo(self, builder):
        session = builder.create_demo(DemoScenario.DRUG_REPURPOSING)
        assert session.active
        assert session.tenant_id.startswith("demo-")
        assert session.landing_url.startswith("https://demo.synthera.ai/")
        assert "username" in session.admin_credentials
        assert len(session.admin_credentials["password"]) >= 16

    def test_create_branded_demo(self, builder):
        session = builder.create_branded_demo(
            "Acme Pharma", scenario=DemoScenario.MECHANISM_DISCOVERY,
        )
        assert session.config.branding_enabled
        assert "acme-pharma" in session.config.tenant_prefix

    def test_get_session(self, builder):
        session = builder.create_demo()
        retrieved = builder.get_session(session.session_id)
        assert retrieved.session_id == session.session_id

    def test_get_session_not_found(self, builder):
        with pytest.raises(KeyError):
            builder.get_session("nonexistent")

    def test_end_demo(self, builder):
        session = builder.create_demo()
        builder.end_demo(session.session_id)
        assert not session.active

    def test_extend_demo(self, builder):
        session = builder.create_demo()
        original_expiry = session.expires_at
        extended = builder.extend_demo(session.session_id, 30)
        assert extended.expires_at != original_expiry

    def test_get_active_demos(self, builder):
        builder.create_demo()
        builder.create_demo(DemoScenario.MECHANISM_DISCOVERY)
        active = builder.get_active_demos()
        assert len(active) == 2

    def test_cleanup_expired(self, builder):
        builder.create_demo()
        # Modify expiry to be in the past
        for sid, session in builder._active_sessions.items():
            session.expires_at = "2020-01-01T00:00:00+00:00"
        cleaned = builder.cleanup_expired()
        assert cleaned >= 1

    def test_list_scenarios(self, builder):
        scenarios = builder.list_scenarios()
        assert len(scenarios) == 6
        assert any(s["scenario"] == "DRUG_REPURPOSING" for s in scenarios)

    def test_get_scenario_metadata(self, builder):
        data = builder.get_scenario_metadata(DemoScenario.DRUG_REPURPOSING)
        assert data["title"] == "Drug Repurposing Discovery"
        assert "workflow_steps" in data
        assert "key_talking_points" in data

    def test_get_demo_script(self, builder):
        script = builder.get_demo_script(DemoScenario.EVIDENCE_SYNTHESIS)
        assert "Demo Script" in script
        assert "Walkthrough" in script
        assert "Key Talking Points" in script


# ── Pilot Kit Tests ────────────────────────────────────────────

class TestPilotKit:

    @pytest.fixture
    def kit(self):
        return PilotKit()

    def test_create_pilot_customer(self, kit):
        customer = kit.create_pilot_customer(
            "Acme Pharma", contact_name="Dr. Smith",
            contact_email="smith@acme.com",
        )
        assert customer.organization_name == "Acme Pharma"
        assert customer.stage == PilotStage.RECRUITMENT
        assert len(customer.success_criteria) >= 4

    def test_get_customer(self, kit):
        customer = kit.create_pilot_customer("Test Org")
        retrieved = kit.get_customer(customer.customer_id)
        assert retrieved.organization_name == "Test Org"

    def test_advance_stage(self, kit):
        customer = kit.create_pilot_customer("Test Org")
        updated = kit.advance_stage(customer.customer_id, PilotStage.KICKOFF)
        assert updated.stage == PilotStage.KICKOFF

    def test_update_health(self, kit):
        customer = kit.create_pilot_customer("Test Org")
        updated = kit.update_health(customer.customer_id, PilotHealth.YELLOW)
        assert updated.health == PilotHealth.YELLOW

    def test_generate_checklist(self, kit):
        customer = kit.create_pilot_customer("Test Org")
        # Advance to KICKOFF
        kit.advance_stage(customer.customer_id, PilotStage.KICKOFF)
        checklist = kit.generate_checklist(customer.customer_id)
        assert checklist.total_count > 0
        assert len(checklist.items) > 0

    def test_generate_full_playbook(self, kit):
        customer = kit.create_pilot_customer("Acme Pharma")
        playbook = kit.generate_full_playbook(customer.customer_id)
        assert playbook["organization"] == "Acme Pharma"
        assert "phases" in playbook
        assert len(playbook["phases"]) >= 8
        assert "success_criteria" in playbook

    def test_generate_executive_summary(self, kit):
        customer = kit.create_pilot_customer("Acme Pharma")
        summary = kit.generate_executive_summary(customer.customer_id)
        assert "Acme Pharma" in summary
        assert "RECRUITMENT" in summary

    def test_health_check_green(self, kit):
        customer = kit.create_pilot_customer("Test Org")
        kit.advance_stage(customer.customer_id, PilotStage.EXECUTION)
        customer.billing_setup_complete = True
        health = kit.health_check(customer.customer_id)
        assert health == PilotHealth.GREEN

    def test_health_check_yellow(self, kit):
        customer = kit.create_pilot_customer("Test Org")
        kit.advance_stage(customer.customer_id, PilotStage.EXECUTION)
        # billing not set up
        health = kit.health_check(customer.customer_id)
        assert health == PilotHealth.YELLOW

    def test_list_customers_by_stage(self, kit):
        kit.create_pilot_customer("A")
        c2 = kit.create_pilot_customer("B")
        kit.advance_stage(c2.customer_id, PilotStage.SCOPING)

        all_customers = kit.list_customers()
        assert len(all_customers) == 2

        scoping = kit.list_customers(stage=PilotStage.SCOPING)
        assert len(scoping) == 1


# ── ROI Calculator Tests ───────────────────────────────────────

class TestROICalculator:

    @pytest.fixture
    def calc(self):
        return ROICalculator()

    def test_calculate_roi(self, calc):
        result = calc.calculate_roi(
            organization_name="Big Pharma Inc",
            industry="Pharmaceutical",
            annual_r_and_d_spend_usd=100000000.0,
            use_case="drug_repurposing",
            pricing_tier=PricingTier.ENTERPRISE,
        )
        assert result.organization_name == "Big Pharma Inc"
        assert result.net_annual_benefit_usd > 0
        assert result.roi_multiple > 1.0

    def test_calculate_roi_with_benchmarks(self, calc):
        result = calc.calculate_roi(
            organization_name="Biotech Startup",
            industry="Biotechnology",
            pricing_tier=PricingTier.PROFESSIONAL,
        )
        assert result.annual_subscription_cost_usd == 50000.0
        assert result.roi_multiple > 0

    def test_calculate_actual_roi(self, calc):
        result = calc.calculate_actual_roi(
            organization_name="Post-Pilot Corp",
            pre_synthera_cycle_months=18.0,
            post_synthera_cycle_months=6.0,
            pre_synthera_cost_per_candidate=500000.0,
            post_synthera_cost_per_candidate=150000.0,
            candidates_analyzed=20,
            annual_sub_cost=50000.0,
        )
        assert result.expected_time_reduction_months == 12.0
        assert result.net_annual_benefit_usd > 0

    def test_generate_roi_report(self, calc):
        result = calc.calculate_roi("Test Corp")
        report = calc.generate_roi_report(result.calc_id)
        assert report["report_type"] == "ROI_ANALYSIS"
        assert report["organization"] == "Test Corp"

    def test_roi_report_not_found(self, calc):
        with pytest.raises(KeyError):
            calc.generate_roi_report("nonexistent")

    def test_executive_roi_slide(self, calc):
        result = calc.calculate_roi("Test Corp")
        slide = calc.generate_executive_roi_slide(result.calc_id)
        assert "Synthera ROI" in slide
        assert "Test Corp" in slide
        assert "Financial Impact" in slide

    def test_comparison_roi(self, calc):
        calcs = calc.comparison_roi("Test Corp")
        assert len(calcs) == 4  # All four pricing tiers

    def test_industry_benchmarks(self, calc):
        benchmarks = calc.get_industry_benchmarks()
        assert "Pharmaceutical" in benchmarks
        assert "Biotechnology" in benchmarks

    def test_efficiency_gains(self, calc):
        gains = calc.get_efficiency_gains("mechanism_discovery")
        assert gains["time_reduction_pct"] > 0

    def test_pricing(self, calc):
        pricing = calc.get_pricing()
        assert "TRIAL" in pricing
        assert "PROFESSIONAL" in pricing
        assert pricing["TRIAL"]["annual_cost_usd"] == 0


# ── Sales Enablement Tests ─────────────────────────────────────

class TestSalesEnablement:

    @pytest.fixture
    def sales(self):
        return SalesEnablement()

    def test_get_battle_card(self, sales):
        card = sales.get_battle_card("manual_consulting")
        assert card.competitor_name == "Manual Consulting / In-House Teams"
        assert len(card.win_themes) > 0

    def test_get_battle_card_not_found(self, sales):
        with pytest.raises(KeyError):
            sales.get_battle_card("nonexistent")

    def test_list_battle_cards(self, sales):
        cards = sales.list_battle_cards()
        assert len(cards) >= 5  # At least 5 pre-built cards

    def test_get_objection_response(self, sales):
        resp = sales.get_objection_response(
            "manual_consulting", "We already have a team for this",
        )
        assert resp is not None
        assert "amplifies" in resp.lower()

    def test_get_faqs_all(self, sales):
        faqs = sales.get_faqs()
        assert len(faqs) >= 10

    def test_get_faqs_by_category(self, sales):
        faqs = sales.get_faqs(category="pricing")
        assert len(faqs) >= 1
        assert all(f["category"] == "pricing" for f in faqs)

    def test_search_faqs(self, sales):
        results = sales.search_faqs("data source")
        assert len(results) >= 1

    def test_sales_one_pager(self, sales):
        pager = sales.generate_sales_one_pager()
        assert "Synthera" in pager
        assert "Pilot Program" in pager

    def test_positioning_statement(self, sales):
        stmt = sales.generate_positioning_statement()
        assert "Synthera is the AI-powered" in stmt

    def test_value_proposition(self, sales):
        vp = sales.generate_value_proposition("drug_repurposing")
        assert "repurposing" in vp.lower()

    def test_add_custom_battle_card(self, sales):
        card = BattleCard(
            competitor_name="New Competitor",
            synthera_advantages=["Better"],
        )
        sales.add_custom_battle_card("new_comp", card)
        retrieved = sales.get_battle_card("new_comp")
        assert retrieved.competitor_name == "New Competitor"


# ── Customer Success Tests ─────────────────────────────────────

class TestCustomerSuccess:

    @pytest.fixture
    def cs(self):
        return CustomerSuccess()

    def test_assess_health_healthy(self, cs):
        score = cs.assess_health(
            "cust-1",
            usage_metrics={"workflows_run": 50, "candidates_analyzed": 30},
            days_since_last_login=1,
            satisfaction_score=4.5,
            technical_issues=0,
        )
        assert score.overall_score >= 80
        assert len(score.risk_factors) == 0

    def test_assess_health_at_risk(self, cs):
        score = cs.assess_health(
            "cust-2",
            usage_metrics={"workflows_run": 2},
            days_since_last_login=20,
            satisfaction_score=2.5,
            technical_issues=4,
            subscription_status="past_due",
        )
        assert score.overall_score < 70
        assert len(score.risk_factors) > 0
        assert len(score.recommendations) > 0

    def test_get_health(self, cs):
        cs.assess_health("cust-1")
        score = cs.get_health("cust-1")
        assert score.customer_id == "cust-1"

    def test_get_health_not_found(self, cs):
        with pytest.raises(KeyError):
            cs.get_health("nonexistent")

    def test_health_summary(self, cs):
        cs.assess_health("cust-1", usage_metrics={"workflows_run": 50})
        cs.assess_health("cust-2", usage_metrics={"workflows_run": 0})
        summary = cs.health_summary()
        assert summary["total"] == 2
        assert "healthy" in summary

    def test_generate_qbr(self, cs):
        cs.assess_health("cust-1", usage_metrics={"workflows_run": 50})
        qbr = cs.generate_qbr("cust-1", quarter="Q3", year=2026)
        assert qbr.customer_id == "cust-1"
        assert qbr.quarter == "Q3"
        assert "excellent health" in qbr.executive_summary.lower()

    def test_generate_qbr_at_risk(self, cs):
        cs.assess_health(
            "cust-2",
            usage_metrics={"workflows_run": 0},
            satisfaction_score=1.5,
            days_since_last_login=25,
            technical_issues=6,
            subscription_status="suspended",
        )
        qbr = cs.generate_qbr("cust-2", quarter="Q4", year=2026)
        assert "at risk" in qbr.executive_summary.lower()

    def test_list_qbrs(self, cs):
        cs.assess_health("cust-1")
        cs.generate_qbr("cust-1", quarter="Q3")
        cs.generate_qbr("cust-1", quarter="Q4")
        qbrs = cs.list_qbrs(customer_id="cust-1")
        assert len(qbrs) == 2

    def test_renewal_playbook_expand(self, cs):
        cs.assess_health("cust-1", usage_metrics={"workflows_run": 50})
        playbook = cs.generate_renewal_playbook("cust-1")
        assert playbook["renewal_recommendation"] == "RENEW"
        assert "EXPAND" in playbook.get("strategy", "")

    def test_renewal_playbook_rescue(self, cs):
        cs.assess_health(
            "cust-3",
            usage_metrics={"workflows_run": 0},
            satisfaction_score=1.0,
            days_since_last_login=40,
            technical_issues=10,
            subscription_status="suspended",
        )
        playbook = cs.generate_renewal_playbook("cust-3")
        assert playbook["renewal_recommendation"] == "AT_RISK"
        assert "RESCUE" in playbook.get("strategy", "")


# ── Commercial Service Integration Tests ──────────────────────

class TestCommercialService:

    @pytest.fixture
    def service(self):
        return CommercialService()

    def test_initialization(self, service):
        assert service.demo is not None
        assert service.pilot is not None
        assert service.roi is not None
        assert service.sales is not None
        assert service.success is not None

    def test_launch_demo(self, service):
        session = service.launch_demo(DemoScenario.DRUG_REPURPOSING)
        assert session.active
        assert session.tenant_id.startswith("demo-")

    def test_launch_branded_demo(self, service):
        session = service.launch_demo(
            DemoScenario.MECHANISM_DISCOVERY,
            branded=True,
            organization_name="Acme Corp",
        )
        assert session.config.branding_enabled

    def test_get_demo_scenarios(self, service):
        scenarios = service.get_demo_scenarios()
        assert len(scenarios) == 6

    def test_get_demo_script(self, service):
        script = service.get_demo_script(DemoScenario.PORTFOLIO_PRIORITIZATION)
        assert "Demo Script" in script

    def test_register_pilot(self, service):
        customer = service.register_pilot(
            "Acme Pharma", contact_name="Dr. Jones",
            contact_email="jones@acme.com",
        )
        assert customer.organization_name == "Acme Pharma"
        assert customer.stage == PilotStage.RECRUITMENT

    def test_get_pilot_playbook(self, service):
        customer = service.register_pilot("Acme Pharma")
        playbook = service.get_pilot_playbook(customer.customer_id)
        assert playbook["organization"] == "Acme Pharma"

    def test_advance_pilot(self, service):
        customer = service.register_pilot("Test Org")
        updated = service.advance_pilot(
            customer.customer_id, PilotStage.KICKOFF,
        )
        assert updated.stage == PilotStage.KICKOFF

    def test_pilot_executive_summary(self, service):
        customer = service.register_pilot("Acme Pharma")
        summary = service.pilot_executive_summary(customer.customer_id)
        assert "Acme Pharma" in summary

    def test_calculate_prospective_roi(self, service):
        calc = service.calculate_prospective_roi(
            "Big Pharma", industry="Pharmaceutical",
        )
        assert calc.roi_multiple > 1.0

    def test_calculate_actual_roi(self, service):
        calc = service.calculate_actual_roi(
            "Test Corp",
            pre_cycle_months=18.0, post_cycle_months=6.0,
            pre_cost=500000.0, post_cost=150000.0,
            candidates=20, annual_cost=50000.0,
        )
        assert calc.net_annual_benefit_usd > 0

    def test_roi_executive_slide(self, service):
        calc = service.calculate_prospective_roi("Big Pharma")
        slide = service.roi_executive_slide(calc.calc_id)
        assert "Big Pharma" in slide

    def test_roi_comparison(self, service):
        calcs = service.roi_comparison("Test Corp")
        assert len(calcs) == 4

    def test_get_battle_card(self, service):
        card = service.get_battle_card("manual_consulting")
        assert "Manual Consulting" in card.competitor_name

    def test_get_sales_one_pager(self, service):
        pager = service.get_sales_one_pager()
        assert "Synthera" in pager

    def test_get_positioning(self, service):
        stmt = service.get_positioning()
        assert "Synthera" in stmt

    def test_get_faqs(self, service):
        faqs = service.get_faqs(category="security")
        assert len(faqs) >= 1

    def test_assess_customer_health(self, service):
        score = service.assess_customer_health(
            "cust-1", usage_metrics={"workflows_run": 50},
        )
        assert score.overall_score >= 80

    def test_generate_qbr(self, service):
        service.assess_customer_health("cust-1")
        qbr = service.generate_qbr("cust-1", quarter="Q3")
        assert qbr.customer_id == "cust-1"

    def test_get_renewal_playbook(self, service):
        service.assess_customer_health("cust-1")
        playbook = service.get_renewal_playbook("cust-1")
        assert "renewal_recommendation" in playbook

    def test_certify_commercial_readiness(self, service):
        cert = service.certify_commercial_readiness()
        assert cert.overall_ready is True
        assert cert.readiness_pct == 100.0
        assert len(cert.certification_hash) == 64

    def test_audit_log(self, service):
        service.launch_demo()
        service.register_pilot("Test Corp")
        service.calculate_prospective_roi("Test Corp")
        log = service.get_audit_log()
        assert len(log) >= 3

    def test_certification_token(self, service):
        token = service.generate_certification_token()
        assert token["mission"] == "MISSION-M4"
        assert token["status"] == "CERTIFIED"
        assert "certification_hash" in token
        assert len(token["modules"]) == 5

    def test_full_commercial_workflow(self, service):
        """End-to-end: demo → pilot → ROI → health → QBR → certify."""
        # 1. Launch demo
        demo = service.launch_demo(DemoScenario.DRUG_REPURPOSING)
        assert demo.active

        # 2. Register pilot
        customer = service.register_pilot(
            "Acme Pharma", "Dr. Jones", "jones@acme.com",
        )

        # 3. Get playbook and advance stages
        playbook = service.get_pilot_playbook(customer.customer_id)
        assert playbook["organization"] == "Acme Pharma"

        service.advance_pilot(customer.customer_id, PilotStage.KICKOFF)
        service.advance_pilot(customer.customer_id, PilotStage.EXECUTION)

        # 4. Calculate ROI
        roi = service.calculate_prospective_roi("Acme Pharma")
        assert roi.roi_multiple > 0

        # 5. Assess health
        health = service.assess_customer_health(customer.customer_id)
        assert health.overall_score > 0

        # 6. Generate QBR
        qbr = service.generate_qbr(customer.customer_id)
        assert qbr is not None

        # 7. Certify
        cert = service.certify_commercial_readiness()
        assert cert.overall_ready

        # 8. Audit trail intact
        log = service.get_audit_log()
        assert len(log) >= 5


# ── Integration Scenarios ──────────────────────────────────────

class TestCommercialIntegration:

    def test_demo_to_pilot_conversion_flow(self):
        """Simulate: prospect sees demo → registers for pilot."""
        service = CommercialService()

        # Demo phase
        demo = service.launch_demo(DemoScenario.DRUG_REPURPOSING, branded=True,
                                   organization_name="Prospect Corp")
        assert demo.active

        # Conversion to pilot
        customer = service.register_pilot(
            "Prospect Corp",
            contact_name="Alice",
            contact_email="alice@prospect.com",
        )
        assert customer.stage == PilotStage.RECRUITMENT

        # ROI calculation for the proposal
        roi = service.calculate_prospective_roi(
            "Prospect Corp",
            annual_r_and_d=75000000.0,
            tier=PricingTier.PROFESSIONAL,
        )
        assert roi.net_annual_benefit_usd > 0

        # End demo
        service.end_demo(demo.session_id)
        assert not demo.active

    def test_roi_across_all_pricing_tiers(self):
        """Validate ROI calculations for all tiers."""
        calc = ROICalculator()
        calcs = calc.comparison_roi("Test Corp", annual_r_and_d=100000000.0)

        tiers = [PricingTier.TRIAL, PricingTier.ACADEMIC,
                 PricingTier.PROFESSIONAL, PricingTier.ENTERPRISE]

        for tier, c in zip(tiers, calcs):
            # Trial should have highest ROI (free)
            if tier == PricingTier.TRIAL:
                assert c.roi_multiple > 100  # Free = very high ROI
            # Enterprise should still be strongly positive
            if tier == PricingTier.ENTERPRISE:
                assert c.roi_multiple > 1.0

    def test_all_demo_scenarios_have_scripts(self):
        """Every demo scenario must have a script."""
        builder = DemoBuilder()
        for scenario in DemoScenario:
            script = builder.get_demo_script(scenario)
            assert "Demo Script" in script
            assert "Walkthrough" in script

    def test_all_faq_categories_covered(self):
        """All expected FAQ categories are present."""
        sales = SalesEnablement()
        all_faqs = sales.get_faqs()
        categories = {f["category"] for f in all_faqs}
        expected = {"product", "security", "pricing", "pilot",
                    "technical", "scientific", "compliance",
                    "implementation", "support"}
        assert categories >= expected

    def test_all_battle_cards_have_win_themes(self):
        """Every battle card must have win themes."""
        sales = SalesEnablement()
        for card_info in sales.list_battle_cards():
            card = sales.get_battle_card(card_info["key"])
            assert len(card.win_themes) > 0, f"{card.competitor_name} has no win themes"
            assert len(card.synthera_advantages) > 0

    def test_customer_health_deterministic(self):
        """Same inputs = same health score."""
        cs = CustomerSuccess()
        s1 = cs.assess_health("cust-a", usage_metrics={"workflows_run": 50})
        s2 = cs.assess_health("cust-a", usage_metrics={"workflows_run": 50})
        assert s1.overall_score == s2.overall_score
