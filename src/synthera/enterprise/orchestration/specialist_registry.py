"""Specialist Registry — plugin-based specialist agent registry.

Registers, discovers, and validates specialist plugins. New specialists
are added by registering a SpecialistPlugin implementation —
no orchestrator modification required.

Versioned interfaces, additive evolution only.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .orchestration_types import SpecialistPlugin, SpecialistCapability


class SpecialistRegistry:
    """Plugin registry for specialist agents.

    Manages the lifecycle of specialist plugins:
    - Registration
    - Discovery by domain
    - Capability validation
    - Version tracking
    """

    def __init__(self):
        self._plugins: dict[str, SpecialistPlugin] = {}
        self._by_domain: dict[str, list[str]] = {}

    # ── Registration ──

    def register(self, plugin: SpecialistPlugin) -> None:
        """Register a specialist plugin.

        Multiple versions of the same domain can coexist.
        Each registration is additive — never removes existing plugins.

        Args:
            plugin: A SpecialistPlugin implementation

        Raises:
            ValueError: If a plugin with the same name and version already exists
        """
        cap = plugin.capability
        key = f"{cap.domain}:{cap.version}"

        if key in self._plugins:
            raise ValueError(
                f"Plugin '{cap.name}' version {cap.version} already registered "
                f"for domain {cap.domain}"
            )

        self._plugins[key] = plugin

        if cap.domain not in self._by_domain:
            self._by_domain[cap.domain] = []
        self._by_domain[cap.domain].append(key)

    def unregister(self, domain: str, version: str) -> None:
        """Unregister a specialist plugin. Additive evolution allows removal."""
        key = f"{domain}:{version}"
        if key in self._plugins:
            del self._plugins[key]
        if domain in self._by_domain and key in self._by_domain[domain]:
            self._by_domain[domain].remove(key)
            if not self._by_domain[domain]:
                del self._by_domain[domain]

    # ── Discovery ──

    def get(self, domain: str, version: str = "1.0.0") -> SpecialistPlugin:
        """Get a specialist plugin by domain and version.

        Args:
            domain: Specialist domain (e.g., 'LITERATURE')
            version: Plugin version (default: '1.0.0')

        Returns:
            The SpecialistPlugin instance

        Raises:
            KeyError: If no plugin is registered for the domain/version
        """
        key = f"{domain}:{version}"
        if key not in self._plugins:
            raise KeyError(
                f"No specialist registered for domain '{domain}' version '{version}'. "
                f"Available domains: {list(self._by_domain.keys())}"
            )
        return self._plugins[key]

    def get_latest(self, domain: str) -> SpecialistPlugin | None:
        """Get the latest version of a specialist for a domain."""
        keys = self._by_domain.get(domain, [])
        if not keys:
            return None
        # Sort by version (simple string comparison works for semver)
        latest_key = sorted(keys)[-1]
        return self._plugins.get(latest_key)

    def list_domains(self) -> list[str]:
        """List all registered domain names."""
        return list(self._by_domain.keys())

    def list_plugins(self) -> list[dict]:
        """List all registered plugins with their capabilities."""
        return [
            {
                "domain": cap.domain,
                "name": cap.name,
                "version": cap.version,
                "inputs": cap.input_artifacts,
                "outputs": cap.output_artifacts,
            }
            for cap in self._all_capabilities()
        ]

    def get_capabilities(self) -> dict[str, SpecialistCapability]:
        """Get all registered capabilities keyed by domain:version."""
        return {
            f"{c.domain}:{c.version}": c
            for c in self._all_capabilities()
        }

    # ── Validation ──

    def validate_contracts(self, domain: str,
                           required_inputs: list[str],
                           required_outputs: list[str]) -> bool:
        """Validate that a specialist's contracts match requirements.

        Args:
            domain: Specialist domain
            required_inputs: Expected input artifacts
            required_outputs: Expected output artifacts

        Returns:
            True if contracts are satisfied
        """
        plugin = self.get_latest(domain)
        if plugin is None:
            return False

        cap = plugin.capability
        has_inputs = all(
            inp in cap.input_artifacts
            for inp in required_inputs
        )
        has_outputs = all(
            out in cap.output_artifacts
            for out in required_outputs
        )
        return has_inputs and has_outputs

    def validate_all_contracts(
        self,
        contracts: dict[str, dict],
    ) -> dict[str, bool]:
        """Validate contracts for multiple domains.

        Args:
            contracts: Dict of domain → {inputs: [...], outputs: [...]}

        Returns:
            Dict of domain → valid (bool)
        """
        return {
            domain: self.validate_contracts(
                domain,
                spec.get("inputs", []),
                spec.get("outputs", []),
            )
            for domain, spec in contracts.items()
        }

    # ── Internal ──

    def _all_capabilities(self) -> list[SpecialistCapability]:
        return [p.capability for p in self._plugins.values()]
