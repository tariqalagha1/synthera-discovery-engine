"""Execution Strategist — generates parallel execution plans from work packages.

Takes a dependency graph and produces a wave-based execution plan
showing exactly which work packages run in each wave, estimated
timing, and committee review gates.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .planning_types import (
    WorkPackage, DependencyGraph, ExecutionPlan, CommitteeType,
)


class ExecutionStrategist:
    """Generates execution plans from work package dependency graphs.

    Produces wave-based parallel execution strategies:
    - Which packages run in each wave
    - Estimated duration per wave
    - Committee review gates between waves
    - Total estimated execution time
    """

    def generate_plan(
        self,
        packages: list[WorkPackage],
        graph: DependencyGraph,
        committees: list[CommitteeType] | None = None,
    ) -> ExecutionPlan:
        """Generate a complete parallel execution plan.

        Args:
            packages: All work packages for the mission
            graph: The dependency graph (already built)
            committees: Committee reviews to schedule

        Returns:
            ExecutionPlan with waves, timing, and committee gates
        """
        waves = graph.execution_order()
        if not waves:
            return ExecutionPlan(
                total_waves=0,
                max_parallelism=0,
            )

        plan = ExecutionPlan(
            waves=waves,
            total_waves=len(waves),
            max_parallelism=graph.max_parallelism(),
        )

        # Estimate duration per wave
        total_minutes = 0
        for i, wave in enumerate(waves):
            wave_duration = max(
                (self._pkg_duration(packages, pid) for pid in wave),
                default=0,
            )

            # Add committee gate after waves that feed into review
            if i < len(waves) - 1 and self._needs_committee_gate(wave, packages):
                plan.committee_gates.append({
                    "after_wave": i + 1,
                    "type": "COMMITTEE_REVIEW",
                    "estimated_duration_minutes": 30,
                })
                total_minutes += 30  # Committee review takes time

            total_minutes += wave_duration

        plan.estimated_total_minutes = total_minutes

        return plan

    def generate_parallel_strategy(
        self,
        packages: list[WorkPackage],
        graph: DependencyGraph,
    ) -> dict:
        """Generate a detailed parallel execution strategy.

        Returns a human-readable and machine-executable plan showing
        what can run in parallel and what must wait.
        """
        waves = graph.execution_order()
        strategy: dict = {
            "strategy_type": "PARALLEL_WAVE",
            "total_waves": len(waves),
            "max_parallelism": graph.max_parallelism(),
            "critical_path_length": graph.critical_path_length(),
            "waves": [],
        }

        for i, wave in enumerate(waves):
            wave_info = {
                "wave": i + 1,
                "packages": [],
                "execution_mode": "PARALLEL" if len(wave) > 1 else "SEQUENTIAL",
            }
            for pid in wave:
                pkg = self._find_package(packages, pid)
                if pkg:
                    wave_info["packages"].append({
                        "package_id": pid,
                        "name": pkg.name,
                        "domain": pkg.domain.value,
                        "estimated_minutes": pkg.estimated_duration_minutes,
                    })
            strategy["waves"].append(wave_info)

        return strategy

    @staticmethod
    def _pkg_duration(packages: list[WorkPackage], package_id: str) -> int:
        pkg = _find_pkg(packages, package_id)
        return pkg.estimated_duration_minutes if pkg else 0

    @staticmethod
    def _needs_committee_gate(wave: list[str],
                              packages: list[WorkPackage]) -> bool:
        for pid in wave:
            pkg = _find_pkg(packages, pid)
            if pkg and "REVIEW" in pkg.name.upper():
                return True
        return False

    @staticmethod
    def _find_package(packages: list[WorkPackage],
                      package_id: str) -> WorkPackage | None:
        for pkg in packages:
            if pkg.package_id == package_id:
                return pkg
        return None


def _find_pkg(packages: list[WorkPackage], package_id: str) -> WorkPackage | None:
    for pkg in packages:
        if pkg.package_id == package_id:
            return pkg
    return None
