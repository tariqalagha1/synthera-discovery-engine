"""Resource Estimator — estimates compute, time, and cost for missions.

Estimates total duration, compute units, cost, data volume, memory
requirements, and peak concurrency from work package specifications.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .planning_types import (
    WorkPackage, ResourceEstimate, DependencyGraph,
)


class ResourceEstimator:
    """Estimates resources required for mission execution.

    Computes:
    - Total duration (accounting for parallelism)
    - Total compute units
    - Estimated cost
    - Data volume
    - Peak memory requirements
    - Peak concurrent packages
    """

    COST_PER_COMPUTE_UNIT_USD = 2.50  # Approximate cloud compute cost
    DATA_PER_PACKAGE_GB = 0.5  # Average data volume per package
    MEMORY_PER_PACKAGE_GB = 0.5  # Average memory per package

    def estimate(
        self,
        packages: list[WorkPackage],
        dependency_graph: DependencyGraph | None = None,
    ) -> ResourceEstimate:
        """Estimate total resources for a set of work packages.

        Args:
            packages: Work packages for the mission
            dependency_graph: Optional pre-built dependency graph

        Returns:
            ResourceEstimate with total duration, compute, cost, memory
        """
        estimate = ResourceEstimate()

        # Total compute
        estimate.total_compute_units = sum(
            pkg.estimated_compute_units for pkg in packages
        )

        # Duration: computed from execution waves (accounts for parallelism)
        if dependency_graph:
            waves = dependency_graph.execution_order()
            estimate.total_duration_minutes = 0
            for wave in waves:
                wave_max = max(
                    (self._find_package(packages, pid).estimated_duration_minutes
                     for pid in wave if self._find_package(packages, pid)),
                    default=0,
                )
                estimate.total_duration_minutes += wave_max
            estimate.peak_concurrent_packages = dependency_graph.max_parallelism()
        else:
            # Fallback: sum all durations
            estimate.total_duration_minutes = sum(
                pkg.estimated_duration_minutes for pkg in packages
            )
            # Estimate parallelism from parallel groups
            groups = set(pkg.parallel_group for pkg in packages if pkg.parallel_group > 0)
            estimate.peak_concurrent_packages = max(
                (sum(1 for pkg in packages if pkg.parallel_group == g)
                 for g in groups),
                default=1,
            )

        # Cost
        estimate.estimated_cost_usd = (
            estimate.total_compute_units * self.COST_PER_COMPUTE_UNIT_USD
        )

        # Data and memory
        estimate.data_volume_estimate_gb = len(packages) * self.DATA_PER_PACKAGE_GB
        estimate.peak_memory_gb = estimate.peak_concurrent_packages * self.MEMORY_PER_PACKAGE_GB

        # Specialist count (unique domains)
        estimate.specialist_count = len(set(pkg.domain for pkg in packages))

        # Governance gates
        all_gates = set()
        for pkg in packages:
            all_gates.update(pkg.governance_gates)
        estimate.governance_gates = len(all_gates)

        # Committee reviews
        estimate.committee_reviews = sum(
            1 for pkg in packages
            if "REVIEW" in pkg.name.upper() or "COMMITTEE" in pkg.name.upper()
        )

        return estimate

    @staticmethod
    def _find_package(packages: list[WorkPackage],
                      package_id: str) -> WorkPackage | None:
        for pkg in packages:
            if pkg.package_id == package_id:
                return pkg
        return None
