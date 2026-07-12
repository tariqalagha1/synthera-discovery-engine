"""Artifact Router — contract-based artifact routing between specialists.

Routes artifacts from upstream producers to downstream consumers based
on declared contracts. Downstream packages declare what they need;
the router matches against what upstream packages have produced.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .orchestration_types import ArtifactBus, ArtifactRef


class ArtifactRouter:
    """Contract-based artifact routing engine.

    Matches downstream package input requirements against upstream
    artifact availability. Automatically resolves artifact references
    from the artifact bus.

    Pluggable: replaceable routing strategy for future routing algorithms.
    """

    def __init__(self, bus: ArtifactBus | None = None):
        self.bus = bus or ArtifactBus()

    # ── Routing ──

    def route(
        self,
        required_inputs: list[str],
        package_id: str,
    ) -> dict[str, ArtifactRef]:
        """Route required artifacts to a package.

        Args:
            required_inputs: The artifact names this package needs
            package_id: The consuming package ID (for subscription)

        Returns:
            Dict of artifact_name → ArtifactRef (only available artifacts)
        """
        resolved: dict[str, ArtifactRef] = {}

        for artifact_name in required_inputs:
            self.bus.subscribe(package_id, artifact_name)
            artifact = self.bus.get(artifact_name)
            if artifact:
                resolved[artifact_name] = artifact

        return resolved

    def route_all(
        self,
        input_map: dict[str, list[str]],
    ) -> dict[str, dict[str, ArtifactRef]]:
        """Route artifacts for multiple packages.

        Args:
            input_map: Dict of package_id → [required artifact names]

        Returns:
            Dict of package_id → {artifact_name: ArtifactRef}
        """
        resolved: dict[str, dict[str, ArtifactRef]] = {}
        for pkg_id, required in input_map.items():
            resolved[pkg_id] = self.route(required, pkg_id)
        return resolved

    def check_satisfied(self, required_inputs: list[str]) -> bool:
        """Check if all required inputs are available on the bus.

        Args:
            required_inputs: Artifact names this package requires

        Returns:
            True if all required artifacts are available
        """
        return all(
            self.bus.is_available(name)
            for name in required_inputs
        )

    def get_missing(self, required_inputs: list[str]) -> list[str]:
        """Get the list of required artifacts that are still missing.

        Args:
            required_inputs: Artifact names this package requires

        Returns:
            List of missing artifact names
        """
        return [
            name for name in required_inputs
            if not self.bus.is_available(name)
        ]

    # ── Bus Operations ──

    def publish(self, artifact: ArtifactRef) -> None:
        """Publish an artifact to the bus."""
        self.bus.publish(artifact)

    def list_available(self) -> list[str]:
        """List all available artifacts on the bus."""
        return self.bus.list_available()

    def get_status(self) -> dict:
        """Get the artifact bus status."""
        return self.bus.to_dict()
