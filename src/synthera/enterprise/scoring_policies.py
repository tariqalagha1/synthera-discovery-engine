"""Configurable Scoring Policies — per-tenant domain weighting.

Enterprise feature. Pattern I service. No control plane changes.
No schema modifications. No architecture redesign.

Allows tenants to configure evidence domain weights for candidate
scoring, tuned to their therapeutic area strategy (oncology,
neuroscience, rare disease, etc.).
"""

from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4
from typing import Any


# ═══════════════════════════════════════════════════════════════
# Types
# ═══════════════════════════════════════════════════════════════

class EvidenceDomain(str, Enum):
    """Scorable evidence domains."""
    LITERATURE = "LITERATURE"
    ETHNOMEDICINE = "ETHNOMEDICINE"
    RWE = "RWE"
    SERENDIPITY = "SERENDIPITY"
    MECHANISM = "MECHANISM"
    OMICS = "OMICS"
    MOLECULAR_SAFETY = "MOLECULAR_SAFETY"
    TRANSLATIONAL = "TRANSLATIONAL"
    GRAPH_PREDICTIONS = "GRAPH_PREDICTIONS"
    PORTFOLIO = "PORTFOLIO"
    REGULATORY = "REGULATORY"


class ScoringDimension(str, Enum):
    """Dimensions that contribute to the composite score."""
    SCIENTIFIC_VALUE = "SCIENTIFIC_VALUE"
    FEASIBILITY = "FEASIBILITY"
    SAFETY = "SAFETY"
    NOVELTY = "NOVELTY"
    COMMERCIAL_POTENTIAL = "COMMERCIAL_POTENTIAL"
    REGULATORY_PATHWAY = "REGULATORY_PATHWAY"


class PolicyScope(str, Enum):
    """Scope at which a scoring policy applies."""
    TENANT = "TENANT"
    WORKSPACE = "WORKSPACE"
    PROJECT = "PROJECT"


# Therapeutic area templates
THERAPEUTIC_AREA_TEMPLATES: dict[str, dict[str, float]] = {
    "ONCOLOGY": {
        "MECHANISM": 0.25,
        "OMICS": 0.20,
        "LITERATURE": 0.15,
        "RWE": 0.10,
        "MOLECULAR_SAFETY": 0.10,
        "TRANSLATIONAL": 0.10,
        "SERENDIPITY": 0.05,
        "ETHNOMEDICINE": 0.03,
        "GRAPH_PREDICTIONS": 0.02,
    },
    "NEUROSCIENCE": {
        "MECHANISM": 0.20,
        "LITERATURE": 0.20,
        "RWE": 0.15,
        "OMICS": 0.10,
        "TRANSLATIONAL": 0.15,
        "MOLECULAR_SAFETY": 0.10,
        "SERENDIPITY": 0.05,
        "ETHNOMEDICINE": 0.03,
        "GRAPH_PREDICTIONS": 0.02,
    },
    "RARE_DISEASE": {
        "MECHANISM": 0.20,
        "SERENDIPITY": 0.20,
        "RWE": 0.15,
        "LITERATURE": 0.10,
        "OMICS": 0.10,
        "ETHNOMEDICINE": 0.10,
        "TRANSLATIONAL": 0.10,
        "GRAPH_PREDICTIONS": 0.03,
        "MOLECULAR_SAFETY": 0.02,
    },
    "IMMUNOLOGY": {
        "MECHANISM": 0.20,
        "LITERATURE": 0.15,
        "OMICS": 0.15,
        "RWE": 0.15,
        "MOLECULAR_SAFETY": 0.10,
        "TRANSLATIONAL": 0.10,
        "SERENDIPITY": 0.10,
        "GRAPH_PREDICTIONS": 0.03,
        "ETHNOMEDICINE": 0.02,
    },
    "INFECTIOUS_DISEASE": {
        "LITERATURE": 0.20,
        "RWE": 0.20,
        "MECHANISM": 0.15,
        "ETHNOMEDICINE": 0.15,
        "SERENDIPITY": 0.10,
        "TRANSLATIONAL": 0.10,
        "OMICS": 0.05,
        "GRAPH_PREDICTIONS": 0.03,
        "MOLECULAR_SAFETY": 0.02,
    },
    "BALANCED": {
        "LITERATURE": 0.15,
        "MECHANISM": 0.15,
        "RWE": 0.15,
        "OMICS": 0.10,
        "SERENDIPITY": 0.10,
        "TRANSLATIONAL": 0.10,
        "MOLECULAR_SAFETY": 0.10,
        "ETHNOMEDICINE": 0.05,
        "GRAPH_PREDICTIONS": 0.05,
        "PORTFOLIO": 0.05,
    },
}


@dataclass
class DomainWeight:
    """Weight assigned to a single evidence domain."""
    domain: EvidenceDomain = EvidenceDomain.LITERATURE
    weight: float = 0.0          # 0.0–1.0, all weights must sum to 1.0
    enabled: bool = True
    min_confidence: float = 0.0  # Minimum confidence threshold for this domain's evidence

    def to_dict(self) -> dict:
        return {
            "domain": self.domain.value,
            "weight": self.weight,
            "enabled": self.enabled,
            "min_confidence": self.min_confidence,
        }


@dataclass
class ScoringPolicy:
    """A configurable scoring policy for a tenant/workspace/project."""
    policy_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    name: str = ""
    scope: PolicyScope = PolicyScope.TENANT
    therapeutic_area: str = "BALANCED"
    domain_weights: dict[str, float] = field(default_factory=dict)  # domain → weight
    dimension_weights: dict[str, float] = field(default_factory=dict)
    min_overall_confidence: float = 0.0
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = ""

    def to_dict(self) -> dict:
        return {
            "policy_id": self.policy_id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "scope": self.scope.value,
            "therapeutic_area": self.therapeutic_area,
            "domain_weights": self.domain_weights,
            "dimension_weights": self.dimension_weights,
            "min_overall_confidence": self.min_overall_confidence,
            "enabled": self.enabled,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def validate_weights(self) -> list[str]:
        """Validate that domain weights sum to approximately 1.0."""
        errors = []
        total = sum(self.domain_weights.values())
        if abs(total - 1.0) > 0.01 and len(self.domain_weights) > 0:
            errors.append(
                f"Domain weights sum to {total:.4f}, expected 1.0 (±0.01)"
            )
        for domain, weight in self.domain_weights.items():
            if weight < 0:
                errors.append(f"Negative weight for {domain}: {weight}")
            if weight > 1.0:
                errors.append(f"Weight exceeds 1.0 for {domain}: {weight}")
        return errors

    def compute_score(
        self, domain_scores: dict[str, float],
    ) -> dict[str, Any]:
        """Compute a weighted composite score from domain scores.

        Args:
            domain_scores: Dict mapping EvidenceDomain.value → score (0.0–1.0).

        Returns:
            Dict with composite_score, weighted_contributions, and unused_domains.
        """
        composite = 0.0
        contributions = {}
        used_weight = 0.0

        for domain_str, weight in self.domain_weights.items():
            score = domain_scores.get(domain_str, 0.0)
            contribution = score * weight
            contributions[domain_str] = {
                "raw_score": score,
                "weight": weight,
                "contribution": contribution,
            }
            composite += contribution
            used_weight += weight

        # Normalize if some domains were disabled
        if used_weight > 0 and abs(used_weight - 1.0) > 0.001:
            composite = composite / used_weight

        unused = [
            d for d in domain_scores
            if d not in self.domain_weights
        ]

        return {
            "composite_score": round(composite, 4),
            "weighted_contributions": contributions,
            "total_weight_used": round(used_weight, 4),
            "unused_domains": unused,
        }


@dataclass
class ScoringAuditEvent:
    """Audit event for scoring operations."""
    event_id: str = field(default_factory=lambda: str(uuid4()))
    tenant_id: str = ""
    event_type: str = ""
    detail: dict = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    previous_hash: str = ""

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "tenant_id": self.tenant_id,
            "event_type": self.event_type,
            "detail": self.detail,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
        }

    def compute_hash(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, default=str)
        return hashlib.sha256(payload.encode()).hexdigest()


class ScoringError(Exception):
    """Base scoring exception."""
    pass


# ═══════════════════════════════════════════════════════════════
# Service
# ═══════════════════════════════════════════════════════════════

class ScoringPolicyService:
    """Tenant-scoped configurable scoring policy management.

    Enables tenants to customize evidence domain weights for candidate
    scoring. Pre-built therapeutic area templates (oncology, neuroscience,
    rare disease, immunology, infectious disease, balanced) provide
    sensible defaults that can be further customized.
    """

    def __init__(self):
        self._policies: dict[str, ScoringPolicy] = {}  # tenant_id → policy
        self._audit_events: list[ScoringAuditEvent] = []

    # ── Policy Management ──

    def get_policy(self, tenant_id: str) -> ScoringPolicy:
        """Get the active scoring policy for a tenant.

        Returns BALANCED default if no tenant policy is configured.
        """
        if tenant_id in self._policies:
            return self._policies[tenant_id]

        # Return balanced default
        return ScoringPolicy(
            tenant_id=tenant_id,
            name="Balanced (Default)",
            therapeutic_area="BALANCED",
            domain_weights=dict(THERAPEUTIC_AREA_TEMPLATES["BALANCED"]),
        )

    def set_policy(
        self, tenant_id: str, name: str,
        domain_weights: dict[str, float] | None = None,
        therapeutic_area: str = "",
        scope: str = "TENANT",
        min_overall_confidence: float = 0.0,
    ) -> ScoringPolicy:
        """Set or update a tenant's scoring policy.

        Args:
            tenant_id: Tenant to configure.
            name: Policy name.
            domain_weights: Dict EvidenceDomain.value → weight (0.0–1.0).
                           If None and therapeutic_area is set, uses the template.
            therapeutic_area: Pre-built template name (ONCOLOGY, NEUROSCIENCE, etc.).
            scope: TENANT, WORKSPACE, or PROJECT.
            min_overall_confidence: Minimum composite score to surface a candidate.
        """
        if not tenant_id:
            raise ScoringError("tenant_id is required")

        # Determine weights
        if domain_weights:
            weights = domain_weights
        elif therapeutic_area and therapeutic_area in THERAPEUTIC_AREA_TEMPLATES:
            weights = dict(THERAPEUTIC_AREA_TEMPLATES[therapeutic_area])
        else:
            weights = dict(THERAPEUTIC_AREA_TEMPLATES["BALANCED"])

        policy = ScoringPolicy(
            tenant_id=tenant_id,
            name=name,
            scope=PolicyScope(scope.upper()) if scope else PolicyScope.TENANT,
            therapeutic_area=therapeutic_area or "CUSTOM",
            domain_weights=weights,
            min_overall_confidence=min_overall_confidence,
        )

        # Validate
        errors = policy.validate_weights()
        if errors:
            raise ScoringError(f"Invalid scoring policy: {'; '.join(errors)}")

        if tenant_id in self._policies:
            policy.policy_id = self._policies[tenant_id].policy_id
            policy.updated_at = datetime.now(timezone.utc).isoformat()

        self._policies[tenant_id] = policy
        self._audit("POLICY_SET", tenant_id, {
            "name": name,
            "therapeutic_area": policy.therapeutic_area,
            "domains_configured": len(weights),
        })
        return policy

    def apply_template(
        self, tenant_id: str, template_name: str,
    ) -> ScoringPolicy:
        """Apply a pre-built therapeutic area template.

        Args:
            tenant_id: Tenant to configure.
            template_name: One of ONCOLOGY, NEUROSCIENCE, RARE_DISEASE,
                          IMMUNOLOGY, INFECTIOUS_DISEASE, BALANCED.
        """
        if template_name not in THERAPEUTIC_AREA_TEMPLATES:
            raise ScoringError(
                f"Unknown template: {template_name}. "
                f"Available: {list(THERAPEUTIC_AREA_TEMPLATES.keys())}"
            )

        return self.set_policy(
            tenant_id=tenant_id,
            name=f"{template_name.replace('_', ' ').title()} Template",
            therapeutic_area=template_name,
        )

    def remove_policy(self, tenant_id: str) -> None:
        """Remove a tenant-specific policy — reverts to BALANCED default."""
        if tenant_id in self._policies:
            del self._policies[tenant_id]
            self._audit("POLICY_REMOVED", tenant_id, {})

    # ── Scoring ──

    def score_candidate(
        self, tenant_id: str, domain_scores: dict[str, float],
    ) -> dict[str, Any]:
        """Score a candidate using the tenant's configured policy.

        Args:
            tenant_id: Tenant whose policy to use.
            domain_scores: Dict EvidenceDomain.value → score (0.0–1.0).

        Returns:
            Composite score with weighted contributions per domain.
        """
        policy = self.get_policy(tenant_id)
        result = policy.compute_score(domain_scores)

        self._audit("CANDIDATE_SCORED", tenant_id, {
            "composite_score": result["composite_score"],
            "domains_used": len(result["weighted_contributions"]),
        })
        return {
            **result,
            "policy_name": policy.name,
            "therapeutic_area": policy.therapeutic_area,
        }

    def score_batch(
        self, tenant_id: str, candidates: list[dict[str, float]],
    ) -> list[dict[str, Any]]:
        """Score multiple candidates and rank by composite score.

        Args:
            tenant_id: Tenant whose policy to use.
            candidates: List of {candidate_id: str, scores: {domain: value}}.

        Returns:
            Candidates ranked by composite score descending.
        """
        results = []
        for c in candidates:
            result = self.score_candidate(tenant_id, c.get("scores", {}))
            result["candidate_id"] = c.get("candidate_id", "unknown")
            results.append(result)

        results.sort(key=lambda r: r["composite_score"], reverse=True)
        return results

    # ── Templates ──

    def list_templates(self) -> list[dict]:
        """List all therapeutic area templates with their domain weights."""
        return [
            {
                "name": name,
                "domain_weights": weights,
            }
            for name, weights in THERAPEUTIC_AREA_TEMPLATES.items()
        ]

    def get_template_weights(self, template_name: str) -> dict[str, float]:
        """Get domain weights for a specific template."""
        if template_name not in THERAPEUTIC_AREA_TEMPLATES:
            raise ScoringError(f"Unknown template: {template_name}")
        return dict(THERAPEUTIC_AREA_TEMPLATES[template_name])

    # ── Comparison ──

    def compare_policies(
        self, tenant_id: str, candidate_scores: dict[str, float],
    ) -> dict[str, Any]:
        """Compare how different templates would score the same candidate.

        Useful for tenant admins evaluating which therapeutic area
        template best matches their strategy.
        """
        results = {}
        for name, weights in THERAPEUTIC_AREA_TEMPLATES.items():
            policy = ScoringPolicy(
                tenant_id=tenant_id,
                name=name,
                domain_weights=dict(weights),
            )
            result = policy.compute_score(candidate_scores)
            results[name] = {
                "composite_score": result["composite_score"],
                "top_contributors": sorted(
                    result["weighted_contributions"].items(),
                    key=lambda x: x[1]["contribution"], reverse=True,
                )[:3],
            }
        return results

    # ── Tenant Isolation ──

    def verify_tenant_isolation(self, tenant_a: str, tenant_b: str) -> None:
        """Verify no policy data crosses tenant boundaries."""
        for tid in self._policies:
            assert tid in (tenant_a, tenant_b), f"Cross-tenant policy: {tid}"

    # ── Audit ──

    def _audit(self, event_type: str, tenant_id: str,
               detail: dict) -> ScoringAuditEvent:
        previous_hash = ""
        if self._audit_events:
            previous_hash = self._audit_events[-1].compute_hash()

        event = ScoringAuditEvent(
            tenant_id=tenant_id, event_type=event_type,
            detail=detail, previous_hash=previous_hash,
        )
        self._audit_events.append(event)
        return event

    def get_audit_trail(self, tenant_id: str = "") -> list[dict]:
        events = self._audit_events
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        return [e.to_dict() for e in events]

    def verify_audit_chain(self, tenant_id: str = "") -> bool:
        events = self._audit_events
        if tenant_id:
            events = [e for e in events if e.tenant_id == tenant_id]
        for i in range(1, len(events)):
            if events[i].previous_hash != events[i - 1].compute_hash():
                return False
        return True
