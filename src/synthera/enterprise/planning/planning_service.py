"""Planning Service — mission intake and planning orchestrator (Pattern I).

Orchestrates the complete planning pipeline:
1. Classify the incoming query
2. Define scope: objectives, boundaries, success criteria
3. Select required specialists and dependencies
4. Generate work packages with I/O contracts
5. Discover dependencies and build DAG
6. Identify risks and create risk register
7. Estimate resources (time, compute, cost)
8. Generate parallel execution strategy
9. Produce the complete Mission Manifest

Pattern I: unified orchestrator, audit trail, tenant isolation,
zero control plane modifications, zero schema changes.

The planner creates work — it does not perform work.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
from datetime import datetime, timezone
from typing import Any

from .planning_types import (
    MissionManifest, MissionClass, MissionPriority, MissionStatus,
    SpecialistDomain, CommitteeType,
)
from .mission_classifier import MissionClassifier
from .scope_definer import ScopeDefiner
from .specialist_selector import SpecialistSelector
from .work_package_generator import WorkPackageGenerator
from .dependency_discoverer import DependencyDiscoverer
from .risk_identifier import RiskIdentifier
from .resource_estimator import ResourceEstimator
from .execution_strategist import ExecutionStrategist


class PlanningService:
    """Mission Intake and Planning Engine — the organizational front door.

    Transforms scientific questions, customer requests, and strategic
    initiatives into complete, executable mission manifests ready
    for the Hermes orchestration layer.

    The planner creates work — it does not perform work.
    """

    def __init__(self):
        self.classifier = MissionClassifier()
        self.scope_definer = ScopeDefiner()
        self.specialist_selector = SpecialistSelector()
        self.package_generator = WorkPackageGenerator()
        self.dependency_discoverer = DependencyDiscoverer()
        self.risk_identifier = RiskIdentifier()
        self.resource_estimator = ResourceEstimator()
        self.execution_strategist = ExecutionStrategist()

        self._manifests: dict[str, MissionManifest] = {}
        self._audit_log: list[dict] = []

    # ── Main Planning Pipeline ──

    def plan_mission(
        self,
        query: str,
        molecule: str = "",
        indication: str = "",
        context: dict | None = None,
        tenant_id: str = "",
    ) -> MissionManifest:
        """Transform a natural language query into a complete mission manifest.

        This is the primary entry point — a single call produces a fully
        planned, executable mission manifest.

        Args:
            query: Natural language scientific question
            molecule: Target molecule name (or auto-extracted)
            indication: Target indication (or auto-extracted)
            context: Additional context (use_case, priority, etc.)
            tenant_id: Tenant identifier

        Returns:
            Complete MissionManifest ready for execution

        Example:
            manifest = planner.plan_mission(
                "Identify repurposing opportunities for Metformin in cancer",
                molecule="Metformin",
                indication="Cancer",
            )
        """
        # Phase 1: Classify
        classification = self.classifier.classify(query, context or {})
        mission_class = classification["mission_class"]
        priority = classification["priority"]

        # Use auto-extracted entities if not provided
        mol = molecule or classification.get("molecule", "")
        ind = indication or classification.get("indication", "")

        # Phase 2: Define Scope
        scope = self.scope_definer.define_scope(
            mission_class=mission_class,
            molecule=mol,
            indication=ind,
        )

        # Phase 3: Select Specialists
        domains = classification["required_domains"]
        specialist_plan = self.specialist_selector.select_specialists(
            domains=domains,
            mission_class=mission_class,
        )

        # Phase 4: Generate Work Packages
        work_packages = self.package_generator.generate_packages(
            domains=domains,
            molecule=mol,
            indication=ind,
        )

        # Phase 5: Build Dependency Graph
        dep_graph = self.dependency_discoverer.build_graph(work_packages)

        # Phase 6: Identify Risks
        risk_register = self.risk_identifier.identify_risks(
            mission_id="",  # Will be set after manifest creation
            domains=domains,
            mission_class=mission_class,
        )

        # Phase 7: Estimate Resources
        resource_estimate = self.resource_estimator.estimate(
            packages=work_packages,
            dependency_graph=dep_graph,
        )

        # Phase 8: Generate Execution Plan
        execution_plan = self.execution_strategist.generate_plan(
            packages=work_packages,
            graph=dep_graph,
            committees=scope.get("committee_reviews", []),
        )

        # Assembly: Create the manifest
        manifest = MissionManifest(
            title=self._generate_title(query, mission_class, mol, ind),
            mission_class=mission_class,
            priority=priority,
            status=MissionStatus.PLANNED,
            original_query=query,
            target_molecule=mol,
            target_indication=ind,
            objectives=scope["objectives"],
            scope_boundaries=scope["scope_boundaries"],
            success_criteria=scope["success_criteria"],
            required_domains=domains,
            specialist_count=len(domains),
            work_packages=work_packages,
            dependency_graph=dep_graph,
            execution_plan=execution_plan,
            risk_register=risk_register,
            resource_estimate=resource_estimate,
            expected_artifacts=scope["expected_artifacts"],
            committee_reviews=scope["committee_reviews"],
            governance_gates=scope["governance_gates"],
            tenant_id=tenant_id,
        )
        manifest.compute_provenance()

        # Update risk register with manifest ID
        risk_register.mission_id = manifest.manifest_id

        # Store
        self._manifests[manifest.manifest_id] = manifest

        # Audit
        self._audit("mission_planned", {
            "manifest_id": manifest.manifest_id,
            "mission_class": mission_class.value,
            "specialists": len(domains),
            "packages": len(work_packages),
        })

        return manifest

    # ── Manifest Management ──

    def get_manifest(self, manifest_id: str) -> MissionManifest:
        """Retrieve a mission manifest by ID."""
        if manifest_id not in self._manifests:
            raise KeyError(f"Manifest '{manifest_id}' not found")
        return self._manifests[manifest_id]

    def approve_manifest(self, manifest_id: str) -> MissionManifest:
        """Approve a manifest for execution."""
        manifest = self.get_manifest(manifest_id)
        manifest.status = MissionStatus.APPROVED
        manifest.updated_at = datetime.now(timezone.utc).isoformat()
        manifest.compute_provenance()
        self._audit("manifest_approved", {"manifest_id": manifest_id})
        return manifest

    def list_manifests(
        self,
        status: MissionStatus | None = None,
        mission_class: MissionClass | None = None,
    ) -> list[dict]:
        """List manifests, optionally filtered."""
        results = self._manifests.values()
        if status:
            results = [m for m in results if m.status == status]
        if mission_class:
            results = [m for m in results if m.mission_class == mission_class]
        return [m.to_dict() for m in results]

    # ── Quick Planning Operations ──

    def classify_query(self, query: str, context: dict | None = None) -> dict:
        """Classify a query without generating a full manifest."""
        return self.classifier.classify(query, context or {})

    def preview_work_packages(
        self,
        query: str,
        context: dict | None = None,
    ) -> list[dict]:
        """Preview work packages without generating a full manifest."""
        classification = self.classifier.classify(query, context or {})
        domains = classification["required_domains"]
        packages = self.package_generator.generate_packages(domains)
        return [p.to_dict() for p in packages]

    def estimate_query(self, query: str, context: dict | None = None) -> dict:
        """Estimate resources for a query without generating a full manifest."""
        classification = self.classifier.classify(query, context or {})
        domains = classification["required_domains"]
        packages = self.package_generator.generate_packages(domains)
        estimate = self.resource_estimator.estimate(packages)
        return estimate.to_dict()

    # ── Audit ──

    def _audit(self, action: str, detail: dict) -> None:
        self._audit_log.append({
            "action": action,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def get_audit_log(self) -> list[dict]:
        return self._audit_log

    def generate_certification(self) -> dict:
        """Generate a certification token for the planning engine."""
        content = (
            f"MISSION-PLANNING"
            f"{datetime.now(timezone.utc).isoformat()}"
            f"{len(self._manifests)}"
            f"{len(self._audit_log)}"
        )
        return {
            "component": "MISSION_PLANNING_ENGINE",
            "status": "CERTIFIED",
            "manifests_generated": len(self._manifests),
            "audit_entries": len(self._audit_log),
            "certified_at": datetime.now(timezone.utc).isoformat(),
            "certification_hash": hashlib.sha256(content.encode()).hexdigest(),
            "principle": "The planner creates work — it does not perform work.",
        }

    # ── Internal ──

    @staticmethod
    def _generate_title(query: str, mclass: MissionClass,
                        molecule: str, indication: str) -> str:
        """Generate a descriptive title for the mission manifest."""
        if molecule and indication:
            return f"{mclass.value.replace('_', ' ').title()}: {molecule} for {indication}"
        if molecule:
            return f"{mclass.value.replace('_', ' ').title()}: {molecule}"
        # Truncate query for title
        short = query[:80] + ("..." if len(query) > 80 else "")
        return f"{mclass.value.replace('_', ' ').title()}: {short}"
