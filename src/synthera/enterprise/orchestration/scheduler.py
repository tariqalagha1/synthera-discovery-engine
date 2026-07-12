"""Scheduler — pluggable execution schedulers for the orchestration engine.

Default: WaveScheduler — DAG-based wave execution.
Pluggable: PriorityScheduler, ResourceAwareScheduler (future).

The scheduler determines which work packages execute next based on
the dependency graph state, not hardcoded workflows.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .orchestration_types import (
    SchedulerStrategy, PackageState, PackageExecutionRecord,
)


class WaveScheduler(SchedulerStrategy):
    """Default DAG-based wave scheduler.

    Executes packages in dependency order — all packages in a wave
    must complete (or fail/skip) before the next wave begins.

    Dependencies are resolved from the DAG; no hardcoded ordering.
    """

    def schedule(
        self,
        waves: list[list[str]],
        package_states: dict[str, PackageState],
        dependencies: dict[str, list[str]],
    ) -> list[str]:
        """Determine the next wave of packages to execute.

        Args:
            waves: The pre-computed wave order from the DAG
            package_states: Current state of each package
            dependencies: Package dependency map (pkg_id → [dep_pkg_ids])

        Returns:
            List of package IDs ready to execute (empty if all complete)
        """
        for wave in waves:
            all_in_wave_complete = True
            ready: list[str] = []

            for pkg_id in wave:
                state = package_states.get(pkg_id, PackageState.PENDING)

                if state == PackageState.COMPLETED:
                    continue
                elif state == PackageState.SKIPPED:
                    continue
                elif state == PackageState.FAILED:
                    # Check if dependencies allow skipping
                    if self._can_proceed_without(pkg_id, dependencies, package_states):
                        continue
                    all_in_wave_complete = False
                elif state in (PackageState.PENDING, PackageState.RETRYING):
                    # Check if all dependencies are satisfied
                    if self._dependencies_satisfied(pkg_id, dependencies, package_states):
                        ready.append(pkg_id)
                    all_in_wave_complete = False
                elif state in (PackageState.RUNNING, PackageState.QUEUED):
                    all_in_wave_complete = False

            if ready:
                return ready

            if not all_in_wave_complete:
                return []  # Wait for current wave to complete

        return []  # All done

    @staticmethod
    def _dependencies_satisfied(
        pkg_id: str,
        dependencies: dict[str, list[str]],
        package_states: dict[str, PackageState],
    ) -> bool:
        """Check if all dependencies for a package are satisfied."""
        deps = dependencies.get(pkg_id, [])
        for dep_id in deps:
            dep_state = package_states.get(dep_id, PackageState.PENDING)
            if dep_state not in (PackageState.COMPLETED, PackageState.SKIPPED):
                return False
        return True

    @staticmethod
    def _can_proceed_without(
        pkg_id: str,
        dependencies: dict[str, list[str]],
        package_states: dict[str, PackageState],
    ) -> bool:
        """Check if downstream packages can proceed despite this failure."""
        # If this package's consumers have alternative paths, they can proceed
        # For now, blocking failures prevent downstream execution
        return False
