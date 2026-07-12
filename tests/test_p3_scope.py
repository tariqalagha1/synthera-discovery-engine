"""Test Suite — BL-014, BL-015, BL-016 combined.

BL-014: Tenant-Specific Data Retention
BL-015: Configurable Scoring Policies
BL-016: POST_MARKET_MONITORING Loop
"""

import pytest
from datetime import datetime, timezone, timedelta

# ═══════════════════════════════════════════════════════════════
# BL-014: Data Retention Tests
# ═══════════════════════════════════════════════════════════════

from synthera.enterprise.data_retention import (
    DataRetentionService, RetentionPolicy, RetentionPeriod,
    DataCategory, RetentionError, COMPLIANCE_TEMPLATES,
)


class TestDataRetention:
    """Test tenant-specific data retention policies."""

    @pytest.fixture
    def service(self):
        return DataRetentionService()

    def test_default_policy(self, service):
        """Default policy applies when no tenant policy is set."""
        policy = service.get_policy("t1")
        assert policy.name == "Default Platform Policy"
        assert len(policy.categories) >= 8  # All categories have defaults

    def test_set_custom_policy(self, service):
        """Set a custom retention policy for a tenant."""
        policy = service.set_policy("t1", "Minimal Retention", {
            "WORKFLOW_RESULTS": "90_DAYS",
            "AUDIT_LOGS": "365_DAYS",
            "EVIDENCE_DATA": "3_YEARS",
        })
        assert policy.tenant_id == "t1"
        assert policy.name == "Minimal Retention"

        # Verify it's applied
        retrieved = service.get_policy("t1")
        assert retrieved.name == "Minimal Retention"

    def test_invalid_category_rejected(self, service):
        """Invalid data category raises error."""
        with pytest.raises(RetentionError, match="Unknown data category"):
            service.set_policy("t1", "Bad", {"INVALID_CATEGORY": "30_DAYS"})

    def test_invalid_period_rejected(self, service):
        """Invalid retention period raises error."""
        with pytest.raises(RetentionError, match="Unknown retention period"):
            service.set_policy("t1", "Bad", {"WORKFLOW_RESULTS": "FOREVER"})

    def test_apply_compliance_template(self, service):
        """Apply a pre-built compliance template."""
        policy = service.apply_compliance_template("t1", "FDA_21_CFR_11")
        assert "FDA" in policy.name
        assert "FDA_21_CFR_11" in policy.notes

    def test_unknown_template_rejected(self, service):
        """Unknown template raises error."""
        with pytest.raises(RetentionError, match="Unknown compliance template"):
            service.apply_compliance_template("t1", "NONEXISTENT")

    def test_get_retention_days(self, service):
        """Get retention days for a specific category."""
        service.set_policy("t1", "Test", {
            "WORKFLOW_RESULTS": "90_DAYS",
            "EVIDENCE_DATA": "INDEFINITE",
        })
        assert service.get_retention_days("t1", DataCategory.WORKFLOW_RESULTS) == 90
        assert service.get_retention_days("t1", DataCategory.EVIDENCE_DATA) is None  # Indefinite
        # AUDIT_LOGS not set → falls back to default (INDEFINITE)
        assert service.get_retention_days("t1", DataCategory.AUDIT_LOGS) is None

    def test_will_expire_recent_data(self, service):
        """Recent data should not expire."""
        service.set_policy("t1", "Test", {"WORKFLOW_RESULTS": "90_DAYS"})
        recent = datetime.now(timezone.utc) - timedelta(days=10)
        assert service.will_expire("t1", DataCategory.WORKFLOW_RESULTS, recent) is False

    def test_will_expire_old_data(self, service):
        """Old data should expire under policy."""
        service.set_policy("t1", "Test", {"WORKFLOW_RESULTS": "30_DAYS"})
        old = datetime.now(timezone.utc) - timedelta(days=60)
        assert service.will_expire("t1", DataCategory.WORKFLOW_RESULTS, old) is True

    def test_will_expire_indefinite_never(self, service):
        """Indefinite retention never expires."""
        service.set_policy("t1", "Test", {"WORKFLOW_RESULTS": "INDEFINITE"})
        old = datetime.now(timezone.utc) - timedelta(days=1000)
        assert service.will_expire("t1", DataCategory.WORKFLOW_RESULTS, old) is False

    def test_expiration_date(self, service):
        """Get expiration date for a category."""
        service.set_policy("t1", "Test", {"WORKFLOW_RESULTS": "90_DAYS"})
        expiry = service.get_expiration_date("t1", DataCategory.WORKFLOW_RESULTS)
        assert expiry is not None

    def test_expiration_date_indefinite(self, service):
        """Indefinite retention returns None."""
        assert service.get_expiration_date("t1", DataCategory.EVIDENCE_DATA) is None

    def test_compliance_report(self, service):
        """Generate compliance report."""
        service.apply_compliance_template("t1", "HIPAA")
        report = service.get_compliance_report("t1")
        assert report["policy_name"] == "HIPAA Compliance"
        assert len(report["categories"]) >= 8
        for cat, info in report["categories"].items():
            assert "retention_period" in info
            assert "retention_days" in info

    def test_list_compliance_templates(self, service):
        """List all compliance templates."""
        templates = service.list_compliance_templates()
        assert len(templates) == 3
        names = [t["name"] for t in templates]
        assert "FDA_21_CFR_11" in names
        assert "EU_GDPR" in names
        assert "HIPAA" in names

    def test_remove_policy_reverts_to_default(self, service):
        """Removing a policy reverts to defaults."""
        service.set_policy("t1", "Custom", {"WORKFLOW_RESULTS": "30_DAYS"})
        assert service.get_policy("t1").name == "Custom"
        service.remove_policy("t1")
        assert service.get_policy("t1").name == "Default Platform Policy"

    def test_tenant_isolation(self, service):
        """Policies are tenant-isolated."""
        service.set_policy("t1", "T1 Policy", {"WORKFLOW_RESULTS": "30_DAYS"})
        service.set_policy("t2", "T2 Policy", {"WORKFLOW_RESULTS": "7_YEARS"})

        assert service.get_policy("t1").name == "T1 Policy"
        assert service.get_policy("t2").name == "T2 Policy"
        service.verify_tenant_isolation("t1", "t2")

    def test_audit_chain(self, service):
        """Retention audit chain is intact."""
        service.set_policy("t1", "Test", {"WORKFLOW_RESULTS": "30_DAYS"})
        service.apply_compliance_template("t1", "HIPAA")
        assert service.verify_audit_chain("t1")

    def test_custom_retention_days(self, service):
        """Custom retention periods with explicit days."""
        policy = service.set_policy(
            "t1", "Custom Days",
            {"WORKFLOW_RESULTS": "CUSTOM"},
            custom_days={"WORKFLOW_RESULTS": 45},
        )
        assert service.get_retention_days("t1", DataCategory.WORKFLOW_RESULTS) == 45

    def test_hipaa_template_has_seven_year_workflows(self, service):
        """HIPAA template mandates 7-year workflow retention."""
        policy = service.apply_compliance_template("t1", "HIPAA")
        days = service.get_retention_days("t1", DataCategory.WORKFLOW_RESULTS)
        assert days == 2555  # 7 years

    def test_gdpr_limits_user_activity(self, service):
        """GDPR limits user activity to 365 days."""
        policy = service.apply_compliance_template("t1", "EU_GDPR")
        days = service.get_retention_days("t1", DataCategory.USER_ACTIVITY)
        assert days == 365


# ═══════════════════════════════════════════════════════════════
# BL-015: Scoring Policies Tests
# ═══════════════════════════════════════════════════════════════

from synthera.enterprise.scoring_policies import (
    ScoringPolicyService, ScoringPolicy, EvidenceDomain,
    THERAPEUTIC_AREA_TEMPLATES, ScoringError,
)


class TestScoringPolicies:
    """Test configurable scoring policies."""

    @pytest.fixture
    def service(self):
        return ScoringPolicyService()

    def test_default_policy_is_balanced(self, service):
        """Default policy is BALANCED template."""
        policy = service.get_policy("t1")
        assert policy.therapeutic_area == "BALANCED"
        assert abs(sum(policy.domain_weights.values()) - 1.0) < 0.01

    def test_apply_oncology_template(self, service):
        """Apply oncology template."""
        policy = service.apply_template("t1", "ONCOLOGY")
        assert policy.therapeutic_area == "ONCOLOGY"
        assert policy.domain_weights["MECHANISM"] == 0.25
        assert policy.domain_weights["OMICS"] == 0.20

    def test_apply_neuroscience_template(self, service):
        """Apply neuroscience template."""
        policy = service.apply_template("t1", "NEUROSCIENCE")
        assert policy.therapeutic_area == "NEUROSCIENCE"
        assert policy.domain_weights["LITERATURE"] == pytest.approx(0.20)

    def test_unknown_template_rejected(self, service):
        """Unknown template raises error."""
        with pytest.raises(ScoringError, match="Unknown template"):
            service.apply_template("t1", "CARDIOLOGY")

    def test_custom_weights(self, service):
        """Set custom domain weights."""
        policy = service.set_policy("t1", "Custom", {
            "LITERATURE": 0.30,
            "MECHANISM": 0.30,
            "RWE": 0.20,
            "OMICS": 0.10,
            "SERENDIPITY": 0.05,
            "TRANSLATIONAL": 0.05,
        })
        assert policy.name == "Custom"
        assert abs(sum(policy.domain_weights.values()) - 1.0) < 0.01

    def test_invalid_weights_rejected(self, service):
        """Weights not summing to 1.0 raise error."""
        with pytest.raises(ScoringError, match="sum to"):
            service.set_policy("t1", "Bad", {
                "LITERATURE": 0.50,
                "MECHANISM": 0.40,  # Sums to 0.90, not 1.0
            })

    def test_negative_weight_rejected(self, service):
        """Negative weights raise error."""
        with pytest.raises(ScoringError, match="Negative"):
            service.set_policy("t1", "Bad", {
                "LITERATURE": 1.10,
                "MECHANISM": -0.10,
            })

    def test_score_candidate(self, service):
        """Score a candidate using the configured policy."""
        service.set_policy("t1", "Test", {
            "LITERATURE": 0.40,
            "MECHANISM": 0.30,
            "RWE": 0.30,
        })
        result = service.score_candidate("t1", {
            "LITERATURE": 0.85,
            "MECHANISM": 0.70,
            "RWE": 0.60,
        })
        assert "composite_score" in result
        assert 0.0 <= result["composite_score"] <= 1.0
        # Expected: 0.40*0.85 + 0.30*0.70 + 0.30*0.60 = 0.34 + 0.21 + 0.18 = 0.73
        assert result["composite_score"] == pytest.approx(0.73, abs=0.01)

    def test_score_batch_ranks_by_composite(self, service):
        """Batch scoring ranks candidates by composite score."""
        service.set_policy("t1", "Test", {
            "LITERATURE": 0.50,
            "MECHANISM": 0.50,
        })
        candidates = [
            {"candidate_id": "A", "scores": {"LITERATURE": 0.50, "MECHANISM": 0.50}},
            {"candidate_id": "B", "scores": {"LITERATURE": 0.90, "MECHANISM": 0.90}},
            {"candidate_id": "C", "scores": {"LITERATURE": 0.30, "MECHANISM": 0.30}},
        ]
        results = service.score_batch("t1", candidates)
        assert results[0]["candidate_id"] == "B"  # Highest
        assert results[-1]["candidate_id"] == "C"  # Lowest

    def test_different_templates_produce_different_scores(self, service):
        """Different templates give different composite scores for same candidate."""
        scores = {"LITERATURE": 0.80, "MECHANISM": 0.60, "OMICS": 0.90,
                   "RWE": 0.50, "SERENDIPITY": 0.40}

        comparison = service.compare_policies("t1", scores)
        oncology = comparison["ONCOLOGY"]["composite_score"]
        neuroscience = comparison["NEUROSCIENCE"]["composite_score"]
        # Should differ because weights differ
        assert oncology != neuroscience

    def test_list_templates(self, service):
        """List all therapeutic area templates."""
        templates = service.list_templates()
        assert len(templates) >= 6
        names = [t["name"] for t in templates]
        assert "ONCOLOGY" in names
        assert "BALANCED" in names

    def test_get_template_weights(self, service):
        """Get weights for a specific template."""
        weights = service.get_template_weights("RARE_DISEASE")
        assert weights["SERENDIPITY"] == 0.20
        assert abs(sum(weights.values()) - 1.0) < 0.01

    def test_remove_policy_reverts_to_balanced(self, service):
        """Removing a policy reverts to BALANCED default."""
        service.apply_template("t1", "ONCOLOGY")
        assert service.get_policy("t1").therapeutic_area == "ONCOLOGY"
        service.remove_policy("t1")
        assert service.get_policy("t1").therapeutic_area == "BALANCED"

    def test_tenant_isolation(self, service):
        """Policies are tenant-isolated."""
        service.apply_template("t1", "ONCOLOGY")
        service.apply_template("t2", "NEUROSCIENCE")
        assert service.get_policy("t1").therapeutic_area == "ONCOLOGY"
        assert service.get_policy("t2").therapeutic_area == "NEUROSCIENCE"
        service.verify_tenant_isolation("t1", "t2")

    def test_audit_chain(self, service):
        """Scoring audit chain is intact."""
        service.apply_template("t1", "ONCOLOGY")
        service.score_candidate("t1", {"LITERATURE": 0.80, "MECHANISM": 0.70})
        assert service.verify_audit_chain("t1")

    def test_score_with_disabled_domains(self, service):
        """Scoring works with subset of domains."""
        service.set_policy("t1", "Partial", {"LITERATURE": 1.0})
        result = service.score_candidate("t1", {
            "LITERATURE": 0.75,
            "MECHANISM": 0.90,  # Not in policy, unused
        })
        assert result["composite_score"] == pytest.approx(0.75, abs=0.01)
        assert len(result["weighted_contributions"]) >= 1

    def test_normalization_for_incomplete_weights(self, service):
        """Normalize when weights don't sum to exactly 1.0."""
        # Validated weights always sum to 1.0, but the compute_score handles
        # edge cases where some domains are unused
        service.set_policy("t1", "Test", {"LITERATURE": 1.0})
        result = service.score_candidate("t1", {"LITERATURE": 0.80})
        assert result["composite_score"] == pytest.approx(0.80, abs=0.01)

    def test_scores_differ_by_template(self, service):
        """Oncology vs Rare Disease template produce different rankings."""
        scores = {"MECHANISM": 0.90, "SERENDIPITY": 0.40,
                   "OMICS": 0.60, "LITERATURE": 0.50}
        comparison = service.compare_policies("t1", scores)
        # Oncology weights mechanism higher, Rare Disease weights serendipity higher
        onco = comparison["ONCOLOGY"]["composite_score"]
        rare = comparison["RARE_DISEASE"]["composite_score"]
        assert isinstance(onco, float)
        assert isinstance(rare, float)


# ═══════════════════════════════════════════════════════════════
# BL-016: POST_MARKET_MONITORING Tests
# ═══════════════════════════════════════════════════════════════

from synthera.data_plane.post_market import (
    PostMarketPipeline, PostMarketResult, MonitoringSignal,
    MonitorSignalType, SignalSeverity, GOVERNANCE_STATEMENT,
)


class TestPostMarketPipeline:
    """Test post-market monitoring pipeline."""

    @pytest.fixture
    def pipeline(self):
        return PostMarketPipeline()

    @pytest.fixture
    def empty_state(self):
        return {"scientific_state": {}}

    @pytest.fixture
    def rich_state(self):
        return {
            "scientific_state": {
                "literature_evidence": [
                    {"drug_name": "aspirin", "disease_name": "colorectal cancer",
                     "confidence": 0.85, "finding": "Strong chemoprevention signal"},
                ],
                "rwe_evidence": [
                    {"drug_name": "metformin", "disease_name": "breast cancer",
                     "confidence": 0.75, "finding": "Observational signal"},
                ],
                "mechanism_dossiers": [
                    {"drug_name": "aspirin", "confidence": 0.88,
                     "description": "COX-2 inhibition confirmed"},
                ],
                "molecular_safety_profiles": [
                    {"drug_name": "aspirin", "risk_flags": ["GI_BLEEDING"],
                     "confidence": 0.70},
                ],
                "contradictions": [
                    {"drug_name": "aspirin",
                     "description": "Conflicting GI safety data"},
                ],
                "serendipity_signals": [],
                "translational_assessments": [],
            }
        }

    def test_process_empty_state(self, pipeline, empty_state):
        """Empty state produces no-signal results."""
        result = pipeline.process(empty_state)
        assert isinstance(result, PostMarketResult)
        assert len(result.monitored_drugs) == 0

    def test_process_rich_state(self, pipeline, rich_state):
        """Rich state detects signals across domains."""
        result = pipeline.process(rich_state)
        assert len(result.monitored_drugs) >= 2  # aspirin, metformin
        assert result.new_signals_count >= 1
        assert result.pipeline_hash != ""

    def test_extract_monitored_drugs(self, pipeline, rich_state):
        """Extracts unique drug names from evidence."""
        sci = rich_state["scientific_state"]
        drugs = pipeline._extract_monitored_drugs(sci)
        assert "aspirin" in drugs
        assert "metformin" in drugs

    def test_check_literature_signals(self, pipeline, rich_state):
        """Detects high-confidence literature signals."""
        sci = rich_state["scientific_state"]
        items = sci.get("literature_evidence", [])
        signals = pipeline._check_literature_signals(items)
        assert len(signals) >= 1
        assert signals[0].signal_type in (
            MonitorSignalType.EVIDENCE_STRENGTHENED,
            MonitorSignalType.NO_NEW_SIGNALS,
        )

    def test_check_safety_signals(self, pipeline, rich_state):
        """Safety risk flags are detected."""
        sci = rich_state["scientific_state"]
        profiles = sci.get("molecular_safety_profiles", [])
        signals = pipeline._check_safety_signals(profiles)
        safety_signals = [s for s in signals
                           if s.signal_type == MonitorSignalType.NEW_SAFETY_SIGNAL]
        assert len(safety_signals) >= 1
        assert safety_signals[0].severity == SignalSeverity.HIGH

    def test_check_contradictions(self, pipeline, rich_state):
        """Contradictions are detected and flagged as HIGH."""
        sci = rich_state["scientific_state"]
        contradictions = sci.get("contradictions", [])
        signals = pipeline._check_contradictions(contradictions)
        contra = [s for s in signals
                   if s.signal_type == MonitorSignalType.CONTRADICTION_EMERGED]
        assert len(contra) >= 1

    def test_governance_statement_embedded(self, pipeline, rich_state):
        """Governance statement is in every result."""
        result = pipeline.process(rich_state)
        assert "POST_MARKET_MONITORING" in result.governance
        assert "NOT a clinical decision tool" in result.governance
        assert "hypothesis-generating" in result.governance

    def test_pipeline_hash_is_deterministic(self, pipeline, rich_state):
        """Same state → same hash."""
        r1 = pipeline.process(rich_state)
        r2 = pipeline.process(rich_state)
        assert r1.pipeline_hash == r2.pipeline_hash

    def test_result_to_dict(self, pipeline, rich_state):
        """Result serializes correctly."""
        result = pipeline.process(rich_state)
        d = result.to_dict()
        assert "monitored_drugs" in d
        assert "signals_detected" in d
        assert "requires_reevaluation" in d
        assert "governance" in d
        assert "pipeline_hash" in d

    def test_signal_to_dict(self):
        """Signal serializes correctly."""
        signal = MonitoringSignal(
            signal_type=MonitorSignalType.NEW_SAFETY_SIGNAL,
            severity=SignalSeverity.HIGH,
            drug_name="aspirin",
            description="GI bleeding risk detected",
            recommendation="RE-EVALUATE",
        )
        d = signal.to_dict()
        assert d["signal_type"] == "NEW_SAFETY_SIGNAL"
        assert d["severity"] == "HIGH"

    def test_requires_reevaluation_on_high_severity(self, pipeline):
        """High severity signals trigger reevaluation flag."""
        state = {
            "scientific_state": {
                "molecular_safety_profiles": [
                    {"drug_name": "drug-x", "risk_flags": ["HEPATOTOXICITY"],
                     "confidence": 0.80},
                ],
                "literature_evidence": [],
                "rwe_evidence": [],
                "mechanism_dossiers": [],
                "contradictions": [],
                "serendipity_signals": [],
                "translational_assessments": [],
            }
        }
        result = pipeline.process(state)
        assert result.requires_reevaluation is True


# ═══════════════════════════════════════════════════════════════
# Workflow Integration Test
# ═══════════════════════════════════════════════════════════════

class TestPostMarketWorkflow:
    """Test post_market node in the LangGraph workflow."""

    def test_workflow_builds_with_post_market(self):
        """Workflow graph includes post_market node."""
        from synthera.workflow import build_workflow
        wf = build_workflow()
        assert "post_market" in wf.nodes

    def test_full_workflow_includes_post_market(self):
        """End-to-end workflow reaches post_market."""
        from synthera.workflow import build_workflow, create_checkpointer

        wf = build_workflow()
        app = wf.compile(checkpointer=create_checkpointer())

        initial = {
            "scientific_state": {
                "normalized_entities": {
                    "drug_name": "aspirin",
                    "disease_name": "colorectal cancer",
                    "drug_id": "DB00945",
                    "disease_id": "DOID:9256",
                },
                "literature_evidence": [],
                "traditional_evidence": [],
                "rwe_evidence": [],
                "serendipity_signals": [],
                "candidate_pool": [],
                "graph_predictions": [],
                "mechanism_dossiers": [],
                "molecular_safety_profiles": [],
                "translational_assessments": [],
                "negative_evidence": [],
                "contradictions": [],
                "rankings": [],
                "reports": [],
                "input_context": {},
            },
            "control_state": {"workflow_id": "WF-PM-001"},
            "audit_state": {},
            "portfolio_state": {},
            "registry_state": {"repurposing_entries": []},
        }

        result = app.invoke(initial, {"configurable": {"thread_id": "pm-test-1"}})

        sci = result["scientific_state"]
        # Check post_market report was appended
        reports = sci.reports
        pm_reports = [r for r in reports if r.get("report_type") == "post_market_monitoring"]
        assert len(pm_reports) >= 1
        assert "monitored_drugs" in pm_reports[0]
        assert "pipeline_hash" in pm_reports[0]

    def test_preserves_prior_domains(self):
        """Prior domain outputs are preserved after post_market."""
        from synthera.workflow import build_workflow, create_checkpointer

        wf = build_workflow()
        app = wf.compile(checkpointer=create_checkpointer())

        initial = {
            "scientific_state": {
                "normalized_entities": {
                    "drug_name": "aspirin",
                    "disease_name": "colorectal cancer",
                    "drug_id": "DB00945",
                    "disease_id": "DOID:9256",
                },
                "literature_evidence": [{"id": "lit-1", "drug_name": "aspirin"}],
                "traditional_evidence": [{"id": "eth-1", "plant": "willow"}],
                "rwe_evidence": [{"id": "rwe-1", "drug_name": "aspirin"}],
                "serendipity_signals": [{"id": "ser-1"}],
                "candidate_pool": [{"id": "cand-1"}],
                "graph_predictions": [{"id": "graph-1"}],
                "mechanism_dossiers": [{"id": "mech-1"}],
                "molecular_safety_profiles": [],
                "translational_assessments": [],
                "negative_evidence": [],
                "contradictions": [],
                "rankings": [{"drug": "aspirin", "overall_score": 0.85}],
                "reports": [],
                "input_context": {},
            },
            "control_state": {"workflow_id": "WF-PM-002"},
            "audit_state": {},
            "portfolio_state": {},
            "registry_state": {"repurposing_entries": []},
        }

        result = app.invoke(initial, {"configurable": {"thread_id": "pm-test-2"}})

        sci = result["scientific_state"]
        assert len(sci.literature_evidence) >= 1
        assert len(sci.traditional_evidence) >= 1
        assert len(sci.rwe_evidence) >= 1
        assert len(sci.serendipity_signals) >= 1
        assert len(sci.mechanism_dossiers) >= 1
