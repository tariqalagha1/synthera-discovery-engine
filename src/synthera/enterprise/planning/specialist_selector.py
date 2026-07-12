"""Specialist Selector — determines required specialist domains for a mission.

Selects which scientific specialist domains are needed, determines
which can execute in parallel, which depend on prior outputs, and
which supervisors and committees are required.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations

from .planning_types import (
    SpecialistDomain, MissionClass, CommitteeType,
)


# ── Dependency Rules: which specialists depend on which ──

SPECIALIST_DEPENDENCIES: dict[SpecialistDomain, list[SpecialistDomain]] = {
    SpecialistDomain.LITERATURE: [],
    SpecialistDomain.ETHNOMEDICINE: [],
    SpecialistDomain.REAL_WORLD_EVIDENCE: [],
    SpecialistDomain.SERENDIPITY: [],
    SpecialistDomain.MECHANISM: [SpecialistDomain.LITERATURE],
    SpecialistDomain.OMICS: [],
    SpecialistDomain.TRANSLATIONAL: [SpecialistDomain.MECHANISM, SpecialistDomain.LITERATURE],
    SpecialistDomain.PORTFOLIO: [SpecialistDomain.TRANSLATIONAL, SpecialistDomain.MECHANISM],
    SpecialistDomain.REGULATORY: [SpecialistDomain.TRANSLATIONAL, SpecialistDomain.LITERATURE],
    SpecialistDomain.POST_MARKET: [SpecialistDomain.REAL_WORLD_EVIDENCE],
    SpecialistDomain.MOLECULAR_DOCKING: [],
    SpecialistDomain.GRAPH_PREDICTION: [],
    SpecialistDomain.DEEP_LEARNING: [],
    SpecialistDomain.COMMITTEE_REVIEW: [SpecialistDomain.TRANSLATIONAL, SpecialistDomain.PORTFOLIO],
    SpecialistDomain.AUDIT: [],
}

# ── Parallelism rules: who can run concurrently ──

PARALLEL_GROUPS: dict[int, list[SpecialistDomain]] = {
    1: [
        SpecialistDomain.LITERATURE,
        SpecialistDomain.ETHNOMEDICINE,
        SpecialistDomain.REAL_WORLD_EVIDENCE,
        SpecialistDomain.SERENDIPITY,
        SpecialistDomain.MOLECULAR_DOCKING,
        SpecialistDomain.GRAPH_PREDICTION,
        SpecialistDomain.DEEP_LEARNING,
    ],
    2: [
        SpecialistDomain.MECHANISM,
        SpecialistDomain.OMICS,
    ],
    3: [
        SpecialistDomain.TRANSLATIONAL,
    ],
    4: [
        SpecialistDomain.PORTFOLIO,
        SpecialistDomain.REGULATORY,
        SpecialistDomain.POST_MARKET,
    ],
    5: [
        SpecialistDomain.COMMITTEE_REVIEW,
    ],
}

# ── Committee triggers per mission class ──

MISSION_COMMITTEES: dict[MissionClass, list[CommitteeType]] = {
    MissionClass.DRUG_REPURPOSING: [CommitteeType.SCIENTIFIC_REVIEW],
    MissionClass.MECHANISM_DISCOVERY: [CommitteeType.SCIENTIFIC_REVIEW],
    MissionClass.PORTFOLIO_PRIORITIZATION: [CommitteeType.PORTFOLIO_REVIEW],
    MissionClass.REGULATORY_STRATEGY: [CommitteeType.REGULATORY_REVIEW],
    MissionClass.SAFETY_ASSESSMENT: [CommitteeType.SAFETY_REVIEW],
    MissionClass.EVIDENCE_SYNTHESIS: [],
    MissionClass.COMPETITIVE_INTELLIGENCE: [],
    MissionClass.TARGET_IDENTIFICATION: [CommitteeType.SCIENTIFIC_REVIEW],
    MissionClass.BIOMARKER_DISCOVERY: [CommitteeType.SCIENTIFIC_REVIEW],
    MissionClass.CUSTOM_INVESTIGATION: [],
}


class SpecialistSelector:
    """Determines which specialist domains are required and their execution dependencies.

    Produces:
    - List of required specialists
    - Dependency relationships between specialists
    - Parallel execution groups (which can run concurrently)
    - Committee review requirements
    """

    def select_specialists(
        self,
        domains: list[SpecialistDomain],
        mission_class: MissionClass = MissionClass.CUSTOM_INVESTIGATION,
    ) -> dict:
        """Select and organize specialists for a mission.

        Args:
            domains: The required specialist domains
            mission_class: Mission class for committee determination

        Returns:
            Dict with specialists, dependencies, parallel_groups, committees
        """
        # Ensure AUDIT is always included
        if SpecialistDomain.AUDIT not in domains:
            domains = list(domains) + [SpecialistDomain.AUDIT]

        # Compute dependencies
        all_deps: dict[str, list[str]] = {}
        for domain in domains:
            deps = SPECIALIST_DEPENDENCIES.get(domain, [])
            # Only include deps that are in our domain set
            relevant_deps = [
                d.value for d in deps if d in domains
            ]
            all_deps[domain.value] = relevant_deps

        # Compute parallel groups (who can run concurrently)
        parallel_groups: dict[int, list[str]] = {}
        for group_num, group_domains in PARALLEL_GROUPS.items():
            in_group = [
                d.value for d in domains if d in group_domains
            ]
            if in_group:
                parallel_groups[group_num] = in_group

        # Determine committees
        committees = MISSION_COMMITTEES.get(
            mission_class,
            MISSION_COMMITTEES[MissionClass.CUSTOM_INVESTIGATION],
        )

        # Add COMMITTEE_REVIEW to domains if committees exist
        if committees and SpecialistDomain.COMMITTEE_REVIEW not in domains:
            domains = list(domains) + [SpecialistDomain.COMMITTEE_REVIEW]
            parallel_groups.setdefault(5, []).append(SpecialistDomain.COMMITTEE_REVIEW.value)

        return {
            "specialists": [d.value for d in domains],
            "specialist_count": len(domains),
            "dependencies": all_deps,
            "parallel_groups": {str(k): v for k, v in sorted(parallel_groups.items())},
            "committees": [c.value for c in committees],
            "independent_domains": [
                d.value for d in domains
                if not SPECIALIST_DEPENDENCIES.get(d, [])
            ],
            "dependent_domains": [
                d.value for d in domains
                if SPECIALIST_DEPENDENCIES.get(d, [])
            ],
        }

    def can_parallelize(self, domain_a: SpecialistDomain,
                        domain_b: SpecialistDomain) -> bool:
        """Check if two specialist domains can run in parallel."""
        for group in PARALLEL_GROUPS.values():
            if domain_a in group and domain_b in group:
                return True
        return False

    def depends_on(self, domain: SpecialistDomain,
                   potential_dependency: SpecialistDomain) -> bool:
        """Check if a domain depends on another."""
        deps = SPECIALIST_DEPENDENCIES.get(domain, [])
        return potential_dependency in deps
