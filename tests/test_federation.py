"""Tests for External Integration and Federation Layer — MISSION-M11."""

import pytest

from src.synthera.enterprise.federation.federation_types import (
    ConnectorType, ConnectorConfig, ExternalCapability,
    ExternalArtifact, StandardNormalizer,
)
from src.synthera.enterprise.federation.federation_modules import (
    ConnectorRegistry, AdapterEngine, FederationGateway,
    MockAPIConnector, MockDatabaseConnector,
)
from src.synthera.enterprise.federation.federation_service import FederationService


# ── Types Tests ─────────────────────────────────────────────────

class TestFederationTypes:

    def test_connector_types(self):
        assert len(ConnectorType) == 6
        assert ConnectorType.API.value == "API"

    def test_connector_config_to_dict(self):
        cfg = ConnectorConfig(name="PubMed", connector_type=ConnectorType.API,
                             endpoint="https://api.pubmed.gov")
        d = cfg.to_dict()
        assert d["name"] == "PubMed"
        assert d["connector_type"] == "API"

    def test_external_artifact_hash(self):
        art = ExternalArtifact(name="evidence.json", source="PubMed")
        h1 = art.compute_hash()
        h2 = art.compute_hash()
        assert h1 == h2
        assert len(h1) == 64

    def test_normalizer_adapt(self):
        normalizer = StandardNormalizer()
        art = ExternalArtifact(name="data.json", source="PubMed",
                              raw_content={"key": "value"})
        adapted = normalizer.adapt(art, {})
        assert adapted.normalized
        assert adapted.has_provenance
        assert normalizer.validate(adapted)

    def test_normalizer_validate_fails_unnormalized(self):
        normalizer = StandardNormalizer()
        art = ExternalArtifact(name="data.json", source="PubMed")
        assert not normalizer.validate(art)


# ── Connector Registry Tests ──────────────────────────────────

class TestConnectorRegistry:

    @pytest.fixture
    def registry(self):
        return ConnectorRegistry()

    def test_register_and_get(self, registry):
        conn = MockAPIConnector("PubMed")
        registry.register(conn, [
            ExternalCapability(name="search", connector_name="PubMed",
                             connector_type=ConnectorType.API),
        ])
        assert registry.get("PubMed") == conn

    def test_list_connectors(self, registry):
        registry.register(MockAPIConnector("PubMed"))
        registry.register(MockDatabaseConnector("ChEMBL"))
        assert len(registry.list_connectors()) == 2

    def test_find_by_type(self, registry):
        registry.register(MockAPIConnector("PubMed"))
        registry.register(MockDatabaseConnector("ChEMBL"))
        apis = registry.find_by_type(ConnectorType.API)
        assert len(apis) == 1

    def test_find_capability(self, registry):
        conn = MockAPIConnector("PubMed")
        cap = ExternalCapability(name="search", connector_name="PubMed",
                                connector_type=ConnectorType.API)
        registry.register(conn, [cap])
        found = registry.find_capability("search")
        assert found is not None

    def test_unregister(self, registry):
        registry.register(MockAPIConnector("PubMed"))
        registry.unregister("PubMed")
        assert len(registry.list_connectors()) == 0


# ── Adapter Engine Tests ──────────────────────────────────────

class TestAdapterEngine:

    @pytest.fixture
    def engine(self):
        return AdapterEngine()

    def test_adapt(self, engine):
        art = ExternalArtifact(name="data.json", source="PubMed",
                              raw_content={"key": "value"})
        adapted = engine.adapt(art)
        assert adapted.normalized
        assert adapted.has_provenance

    def test_validate(self, engine):
        art = ExternalArtifact(name="data.json", source="PubMed",
                              raw_content={"key": "value"})
        adapted = engine.adapt(art)
        assert engine.validate(adapted)

    def test_adaptation_history(self, engine):
        art = ExternalArtifact(name="data.json", source="PubMed",
                              raw_content={"key": "value"})
        engine.adapt(art)
        history = engine.get_adaptation_history()
        assert len(history) == 1
        assert history[0]["status"] == "SUCCESS"


# ── Federation Gateway Tests ──────────────────────────────────

class TestFederationGateway:

    @pytest.fixture
    def gateway(self):
        reg = ConnectorRegistry()
        adapter = AdapterEngine()
        return FederationGateway(reg, adapter)

    def test_invoke(self, gateway):
        conn = MockAPIConnector("PubMed")
        conn.connect()
        gateway.registry.register(conn, [
            ExternalCapability(name="search", connector_name="PubMed",
                             connector_type=ConnectorType.API),
        ])
        artifact = gateway.invoke("PubMed", "search", {"query": "metformin"})
        assert artifact.normalized
        assert artifact.has_provenance

    def test_safe_invoke_with_fallback(self, gateway):
        conn = MockAPIConnector("PubMed")
        conn.connect()
        gateway.registry.register(conn)

        # Safe invoke should work
        result = gateway.safe_invoke("PubMed", "search", fallback={"cached": True})
        assert result is not None

    def test_failure_isolation(self, gateway):
        """External failures do not propagate to internal systems."""
        conn = MockAPIConnector("BrokenAPI")
        # Don't connect — will fail on invoke
        gateway.registry.register(conn)

        result = gateway.safe_invoke("BrokenAPI", "search", fallback={"cached": True})
        assert result is not None  # Fallback used
        assert result.raw_content.get("fallback") is True

    def test_health_check(self, gateway):
        conn = MockAPIConnector("PubMed")
        conn.connect()
        gateway.registry.register(conn)
        assert gateway.health_check("PubMed")

    def test_federation_report(self, gateway):
        conn = MockAPIConnector("PubMed", response_data={"results": [1, 2, 3]})
        conn.connect()
        gateway.registry.register(conn, [
            ExternalCapability(name="search", connector_name="PubMed",
                             connector_type=ConnectorType.API),
        ])
        gateway.invoke("PubMed", "search", {"query": "test"})
        report = gateway.get_federation_report()
        assert report["total_invocations"] == 1
        assert report["successful"] == 1


# ── Federation Service Integration Tests ──────────────────────

class TestFederationService:

    @pytest.fixture
    def service(self):
        return FederationService()

    def test_register_mock_api(self, service):
        conn = service.register_mock_api("PubMed",
            capabilities=["search", "retrieve", "fetch"],
        )
        assert conn.config.name == "PubMed"
        assert conn._connected

    def test_connect_and_invoke(self, service):
        service.register_mock_api("PubMed")
        artifact = service.invoke("PubMed", "search", {"query": "metformin"})
        assert artifact.normalized
        assert artifact.has_provenance

    def test_safe_invoke_fallback(self, service):
        service.register_mock_api("PubMed")
        result = service.safe_invoke("PubMed", "search", fallback={"cached": True})
        assert result is not None

    def test_multiple_connectors(self, service):
        service.register_mock_api("PubMed")
        service.register_mock_api("ChEMBL")
        service.register_mock_api("ClinicalTrials")

        assert len(service.list_connectors()) == 3
        assert service.health_check("PubMed")

    def test_health_check_all(self, service):
        service.register_mock_api("PubMed")
        service.register_mock_api("ChEMBL")
        health = service.health_check_all()
        assert all(health.values())

    def test_federation_report(self, service):
        service.register_mock_api("PubMed", capabilities=["search"])
        service.invoke("PubMed", "search", {"query": "test"})
        report = service.get_federation_report()
        assert report["connectors"] is not None
        assert report["capabilities"] >= 1

    def test_invocation_history(self, service):
        service.register_mock_api("PubMed")
        service.invoke("PubMed", "search", {"q": "a"})
        service.invoke("PubMed", "search", {"q": "b"})
        history = service.get_invocation_history()
        assert len(history) == 2

    def test_new_connector_added_without_reorganization(self, service):
        """New external systems attach without modifying internal structure."""
        initial = len(service.list_connectors())

        service.register_mock_api("DrugBank", capabilities=["search", "fetch"])
        assert len(service.list_connectors()) == initial + 1

        # All internal layers unchanged — new capability available
        assert service.health_check("DrugBank")

    def test_certification(self, service):
        service.register_mock_api("PubMed")
        cert = service.generate_certification()
        assert cert["component"] == "FEDERATION_LAYER"
        assert cert["connectors"] == 1
        assert "Federated organizations evolve by adding ecosystems" in cert["principle"]


# ── Integration: Federated Organization ───────────────────────

class TestFederatedOrganization:

    def test_ecosystem_growth(self):
        """Organization gains capabilities by adding ecosystems."""
        service = FederationService()

        # Register multiple external systems
        service.register_mock_api("PubMed", capabilities=["search", "retrieve"])
        service.register_mock_api("ChEMBL", capabilities=["query", "download"])
        service.register_mock_api("ClinicalTrials", capabilities=["search", "fetch"])
        service.register_mock_api("FAERS", capabilities=["query", "analyze"])
        service.register_mock_api("DrugBank", capabilities=["search", "fetch"])

        assert len(service.list_connectors()) == 5
        caps = service.list_capabilities()
        assert len(caps) >= 10  # 2 capabilities each × 5 connectors

        # Invoke across multiple connectors
        for name in ["PubMed", "ChEMBL", "ClinicalTrials"]:
            artifact = service.invoke(name, "search", {"query": "metformin"})
            assert artifact.normalized
            assert artifact.has_provenance

        # Report
        report = service.get_federation_report()
        assert report["total_invocations"] == 3
        assert report["success_rate_pct"] == 100.0

    def test_external_failure_isolated(self):
        """External system failure does not propagate internally."""
        service = FederationService()

        # Register a connector that will be unhealthy
        conn = MockAPIConnector("BrokenDB")
        service.register_connector(conn)
        # Don't connect it — invoke will fail

        # Safe invoke returns fallback, not exception
        result = service.safe_invoke("BrokenDB", "query", fallback={"from_cache": True})
        assert result is not None
        assert result.raw_content.get("fallback") is True

        # The internal organization continues operating
        assert len(service.list_connectors()) == 1

    def test_provenance_survives_federation(self):
        """Provenance is preserved across federation boundaries."""
        service = FederationService()
        service.register_mock_api("PubMed")

        artifact = service.invoke("PubMed", "search", {"query": "metformin"})
        assert artifact.has_provenance
        assert len(artifact.sha256_hash) == 64
