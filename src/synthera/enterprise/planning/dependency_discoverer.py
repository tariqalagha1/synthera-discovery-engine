"""Dependency Discoverer — builds dependency DAGs for mission work packages.

Constructs directed acyclic graphs from work packages to determine
execution order, parallelism opportunities, and critical paths.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .planning_types import (
    WorkPackage, DependencyGraph, DependencyEdge, SpecialistDomain,
)


# ── Domain dependency rules ──

DOMAIN_DEPENDENCY_RULES: dict[SpecialistDomain, dict] = {
    SpecialistDomain.LITERATURE: {
        "depends_on": [],
        "provides": ["literature_evidence", "publication_corpus"],
        "parallel_with": [
            SpecialistDomain.ETHNOMEDICINE,
            SpecialistDomain.REAL_WORLD_EVIDENCE,
            SpecialistDomain.SERENDIPITY,
            SpecialistDomain.OMICS,
        ],
    },
    SpecialistDomain.ETHNOMEDICINE: {
        "depends_on": [],
        "provides": ["traditional_evidence", "ethnopharmacology_data"],
        "parallel_with": [
            SpecialistDomain.LITERATURE,
            SpecialistDomain.REAL_WORLD_EVIDENCE,
            SpecialistDomain.SERENDIPITY,
        ],
    },
    SpecialistDomain.REAL_WORLD_EVIDENCE: {
        "depends_on": [],
        "provides": ["rwe_signals", "clinical_evidence", "safety_signals"],
        "parallel_with": [
            SpecialistDomain.LITERATURE,
            SpecialistDomain.ETHNOMEDICINE,
            SpecialistDomain.SERENDIPITY,
        ],
    },
    SpecialistDomain.SERENDIPITY: {
        "depends_on": [],
        "provides": ["serendipity_signals", "cross_domain_insights"],
        "parallel_with": [
            SpecialistDomain.LITERATURE,
            SpecialistDomain.ETHNOMEDICINE,
            SpecialistDomain.REAL_WORLD_EVIDENCE,
        ],
    },
    SpecialistDomain.MECHANISM: {
        "depends_on": [SpecialistDomain.LITERATURE],
        "provides": ["mechanism_map", "pathway_analysis"],
        "parallel_with": [SpecialistDomain.OMICS],
    },
    SpecialistDomain.OMICS: {
        "depends_on": [],
        "provides": ["genomic_evidence", "proteomic_evidence", "transcriptomic_evidence"],
        "parallel_with": [SpecialistDomain.MECHANISM, SpecialistDomain.LITERATURE],
    },
    SpecialistDomain.TRANSLATIONAL: {
        "depends_on": [SpecialistDomain.MECHANISM, SpecialistDomain.LITERATURE],
        "provides": ["translational_assessment"],
        "parallel_with": [],
    },
    SpecialistDomain.PORTFOLIO: {
        "depends_on": [SpecialistDomain.TRANSLATIONAL, SpecialistDomain.MECHANISM],
        "provides": ["portfolio_ranking"],
        "parallel_with": [SpecialistDomain.REGULATORY, SpecialistDomain.POST_MARKET],
    },
    SpecialistDomain.REGULATORY: {
        "depends_on": [SpecialistDomain.TRANSLATIONAL, SpecialistDomain.LITERATURE],
        "provides": ["regulatory_strategy"],
        "parallel_with": [SpecialistDomain.PORTFOLIO, SpecialistDomain.POST_MARKET],
    },
    SpecialistDomain.POST_MARKET: {
        "depends_on": [SpecialistDomain.REAL_WORLD_EVIDENCE],
        "provides": ["post_market_signals"],
        "parallel_with": [SpecialistDomain.PORTFOLIO, SpecialistDomain.REGULATORY],
    },
    SpecialistDomain.MOLECULAR_DOCKING: {
        "depends_on": [],
        "provides": ["docking_scores", "binding_affinities"],
        "parallel_with": [SpecialistDomain.LITERATURE],
    },
    SpecialistDomain.GRAPH_PREDICTION: {
        "depends_on": [],
        "provides": ["graph_predictions", "drug_target_scores"],
        "parallel_with": [SpecialistDomain.LITERATURE],
    },
    SpecialistDomain.DEEP_LEARNING: {
        "depends_on": [],
        "provides": ["property_predictions", "toxicity_scores"],
        "parallel_with": [SpecialistDomain.LITERATURE],
    },
    SpecialistDomain.COMMITTEE_REVIEW: {
        "depends_on": [SpecialistDomain.TRANSLATIONAL, SpecialistDomain.PORTFOLIO],
        "provides": ["committee_decision"],
        "parallel_with": [],
    },
    SpecialistDomain.AUDIT: {
        "depends_on": [],
        "provides": ["audit_trail", "provenance_chain"],
        "parallel_with": [
            SpecialistDomain.LITERATURE,
            SpecialistDomain.ETHNOMEDICINE,
            SpecialistDomain.REAL_WORLD_EVIDENCE,
        ],
    },
}


class DependencyDiscoverer:
    """Builds dependency directed acyclic graphs for mission work packages.

    Constructs a DAG from work packages, computing:
    - Execution order (topological sort in waves)
    - Parallel execution groups
    - Critical path length
    - Maximum parallelism
    """

    def build_graph(self, packages: list[WorkPackage]) -> DependencyGraph:
        """Build a dependency graph from a list of work packages.

        Discovers dependencies between packages based on domain rules
        and package input/output contracts.
        """
        graph = DependencyGraph()

        for pkg in packages:
            graph.add_package(pkg)

        # Discover edges based on domain dependencies
        for pkg in packages:
            domain = pkg.domain
            rules = DOMAIN_DEPENDENCY_RULES.get(domain, {})

            # Add edges for each upstream dependency
            for dep_domain in rules.get("depends_on", []):
                upstream = self._find_package_by_domain(packages, dep_domain)
                if upstream and upstream.package_id != pkg.package_id:
                    graph.add_edge(
                        upstream.package_id, pkg.package_id,
                        dep_type="DATA",
                        description=f"{domain.value} depends on {dep_domain.value}",
                    )

        return graph

    def compute_execution_waves(self, packages: list[WorkPackage]) -> list[list[str]]:
        """Compute the wave-based execution order for work packages.

        Wave 0: No dependencies (all can run in parallel)
        Wave 1: Depend on Wave 0 outputs
        Wave 2: Depend on Wave 1 outputs
        etc.
        """
        graph = self.build_graph(packages)
        return graph.execution_order()

    def find_parallel_opportunities(self, packages: list[WorkPackage]) -> dict[int, list[str]]:
        """Identify packages that can execute in parallel.

        Groups packages by their parallel_group assignment.
        Packages in the same group can run concurrently.
        """
        groups: dict[int, list[str]] = {}
        for pkg in packages:
            group = pkg.parallel_group
            if group > 0:
                if group not in groups:
                    groups[group] = []
                groups[group].append(pkg.package_id)
        return groups

    def validate_no_cycles(self, packages: list[WorkPackage]) -> bool:
        """Validate that the dependency graph has no cycles."""
        graph = self.build_graph(packages)
        waves = graph.execution_order()
        all_ids = {p.package_id for p in packages}
        waved_ids = set()
        for wave in waves:
            waved_ids.update(wave)
        return waved_ids == all_ids

    @staticmethod
    def _find_package_by_domain(packages: list[WorkPackage],
                                domain: SpecialistDomain) -> WorkPackage | None:
        for pkg in packages:
            if pkg.domain == domain:
                return pkg
        return None
