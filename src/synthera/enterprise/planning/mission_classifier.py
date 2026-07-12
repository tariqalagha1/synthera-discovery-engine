"""Mission Classifier — classifies incoming scientific questions by domain.

Uses keyword matching and domain taxonomy to map natural language queries
to MissionClass, required specialist domains, and priority levels.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import re
from typing import Any

from .planning_types import (
    MissionClass, MissionPriority, SpecialistDomain,
)


# ── Domain Taxonomy ──

MISSION_CLASS_KEYWORDS: dict[MissionClass, list[str]] = {
    MissionClass.DRUG_REPURPOSING: [
        "repurpos", "reposition", "new indication", "second use",
        "alternative indication", "drug reuse", "reprofile",
        "new use for", "existing drug", "approved drug",
    ],
    MissionClass.MECHANISM_DISCOVERY: [
        "mechanism of action", "moa", "pathway", "mode of action",
        "molecular mechanism", "how does", "target identification",
        "binding", "interaction", "signaling cascade",
    ],
    MissionClass.PORTFOLIO_PRIORITIZATION: [
        "portfolio", "prioritize", "ranking", "triage",
        "pipeline", "candidates", "go no-go", "go/no-go",
        "decision", "resource allocation", "compare",
    ],
    MissionClass.EVIDENCE_SYNTHESIS: [
        "evidence", "synthesize", "systematic review", "literature review",
        "meta-analysis", "dossier", "compile", "summary",
        "what is known about", "state of the art", "landscape",
    ],
    MissionClass.REGULATORY_STRATEGY: [
        "regulatory", "fda", "ema", "submission", "approval",
        "orphan drug", "fast track", "breakthrough", "nda",
        "ind", "regulatory pathway", "compliance",
    ],
    MissionClass.COMPETITIVE_INTELLIGENCE: [
        "competitor", "competitive", "landscape", "market",
        "pipeline scan", "patent", "ip", "intellectual property",
        "rival", "alternative products",
    ],
    MissionClass.TARGET_IDENTIFICATION: [
        "target", "druggable", "novel target", "target discovery",
        "protein target", "gene target", "druggability",
    ],
    MissionClass.BIOMARKER_DISCOVERY: [
        "biomarker", "prognostic", "diagnostic", "predictive marker",
        "surrogate endpoint", "companion diagnostic",
    ],
    MissionClass.SAFETY_ASSESSMENT: [
        "safety", "toxicity", "adverse event", "side effect",
        "contraindication", "fears", "drug-drug interaction",
        "toxicology", "safety signal",
    ],
}

MISSION_PRIORITY_KEYWORDS: dict[MissionPriority, list[str]] = {
    MissionPriority.P0_CRITICAL: [
        "urgent", "critical", "immediate", "asap", "emergency",
        "deadline", "board request", "investor", "partner",
    ],
    MissionPriority.P1_HIGH: [
        "important", "priority", "active program", "lead",
        "phase", "clinical candidate", "high value",
    ],
    MissionPriority.P2_MEDIUM: [
        "explore", "investigate", "research", "understand",
        "background", "preliminary",
    ],
}

# Map of mission class → required specialist domains
MISSION_SPECIALIST_MAP: dict[MissionClass, list[SpecialistDomain]] = {
    MissionClass.DRUG_REPURPOSING: [
        SpecialistDomain.LITERATURE,
        SpecialistDomain.ETHNOMEDICINE,
        SpecialistDomain.REAL_WORLD_EVIDENCE,
        SpecialistDomain.SERENDIPITY,
        SpecialistDomain.MECHANISM,
        SpecialistDomain.TRANSLATIONAL,
        SpecialistDomain.REGULATORY,
    ],
    MissionClass.MECHANISM_DISCOVERY: [
        SpecialistDomain.LITERATURE,
        SpecialistDomain.MECHANISM,
        SpecialistDomain.OMICS,
        SpecialistDomain.GRAPH_PREDICTION,
        SpecialistDomain.DEEP_LEARNING,
        SpecialistDomain.MOLECULAR_DOCKING,
    ],
    MissionClass.PORTFOLIO_PRIORITIZATION: [
        SpecialistDomain.LITERATURE,
        SpecialistDomain.MECHANISM,
        SpecialistDomain.PORTFOLIO,
        SpecialistDomain.TRANSLATIONAL,
        SpecialistDomain.COMMITTEE_REVIEW,
    ],
    MissionClass.EVIDENCE_SYNTHESIS: [
        SpecialistDomain.LITERATURE,
        SpecialistDomain.REAL_WORLD_EVIDENCE,
        SpecialistDomain.ETHNOMEDICINE,
        SpecialistDomain.AUDIT,
    ],
    MissionClass.REGULATORY_STRATEGY: [
        SpecialistDomain.REGULATORY,
        SpecialistDomain.LITERATURE,
        SpecialistDomain.REAL_WORLD_EVIDENCE,
    ],
    MissionClass.COMPETITIVE_INTELLIGENCE: [
        SpecialistDomain.LITERATURE,
        SpecialistDomain.REAL_WORLD_EVIDENCE,
        SpecialistDomain.POST_MARKET,
    ],
    MissionClass.TARGET_IDENTIFICATION: [
        SpecialistDomain.LITERATURE,
        SpecialistDomain.MECHANISM,
        SpecialistDomain.OMICS,
        SpecialistDomain.GRAPH_PREDICTION,
    ],
    MissionClass.BIOMARKER_DISCOVERY: [
        SpecialistDomain.LITERATURE,
        SpecialistDomain.OMICS,
        SpecialistDomain.REAL_WORLD_EVIDENCE,
    ],
    MissionClass.SAFETY_ASSESSMENT: [
        SpecialistDomain.REAL_WORLD_EVIDENCE,
        SpecialistDomain.LITERATURE,
        SpecialistDomain.POST_MARKET,
    ],
    MissionClass.CUSTOM_INVESTIGATION: [
        SpecialistDomain.LITERATURE,
        SpecialistDomain.MECHANISM,
        SpecialistDomain.AUDIT,
    ],
}


class MissionClassifier:
    """Classifies incoming scientific questions by domain, priority, and required specialists.

    Uses keyword matching against a curated domain taxonomy to determine:
    - Which mission class the query belongs to
    - What priority level it deserves
    - Which specialist domains are required
    """

    def classify(self, query: str, context: dict | None = None) -> dict[str, Any]:
        """Classify a natural language query into a mission type.

        Args:
            query: The natural language scientific question
            context: Optional context (target molecule, indication, urgency)

        Returns:
            Dict with mission_class, priority, required_domains, and extracted entities
        """
        q = query.lower()

        # Classify mission type
        mission_class = self._classify_mission(q, context or {})

        # Determine priority
        priority = self._determine_priority(q, context or {})

        # Select required specialists
        domains = self._select_specialists(mission_class, q, context or {})

        # Extract entities (molecule, indication)
        entities = self._extract_entities(query, context or {})

        return {
            "query": query,
            "mission_class": mission_class,
            "priority": priority,
            "required_domains": domains,
            "molecule": entities.get("molecule", ""),
            "indication": entities.get("indication", ""),
            "confidence": self._classification_confidence(q, mission_class),
        }

    def _classify_mission(self, query_lower: str, context: dict) -> MissionClass:
        """Match query against keyword taxonomy."""
        scores: dict[MissionClass, int] = {}

        for mclass, keywords in MISSION_CLASS_KEYWORDS.items():
            score = 0
            for kw in keywords:
                if kw.lower() in query_lower:
                    score += 1
            if score > 0:
                scores[mclass] = score

        # Check context for hints
        use_case = context.get("use_case", "").lower()
        if use_case:
            for mclass, keywords in MISSION_CLASS_KEYWORDS.items():
                for kw in keywords:
                    if kw.lower() in use_case:
                        scores[mclass] = scores.get(mclass, 0) + 2

        if not scores:
            return MissionClass.CUSTOM_INVESTIGATION

        # Return highest-scoring class
        return max(scores, key=scores.get)

    def _determine_priority(self, query_lower: str, context: dict) -> MissionPriority:
        """Determine mission priority from urgency signals."""
        for pclass, keywords in MISSION_PRIORITY_KEYWORDS.items():
            for kw in keywords:
                if kw.lower() in query_lower:
                    return pclass

        # Context override
        if context.get("priority"):
            try:
                return MissionPriority(context["priority"])
            except ValueError:
                pass

        return MissionPriority.P2_MEDIUM

    def _select_specialists(
        self, mclass: MissionClass, query_lower: str, context: dict,
    ) -> list[SpecialistDomain]:
        """Select required specialist domains for the mission."""
        base = list(MISSION_SPECIALIST_MAP.get(mclass, MISSION_SPECIALIST_MAP[MissionClass.CUSTOM_INVESTIGATION]))

        # Add domains based on additional keywords in the query
        if any(kw in query_lower for kw in ["omics", "genomic", "proteomic", "transcriptomic"]):
            if SpecialistDomain.OMICS not in base:
                base.append(SpecialistDomain.OMICS)

        if any(kw in query_lower for kw in ["safety", "tox", "adverse"]):
            if SpecialistDomain.POST_MARKET not in base:
                base.append(SpecialistDomain.POST_MARKET)

        if any(kw in query_lower for kw in ["portfolio", "rank", "compare", "prioritiz"]):
            if SpecialistDomain.PORTFOLIO not in base:
                base.append(SpecialistDomain.PORTFOLIO)

        # Context override
        extra = context.get("additional_domains", [])
        for d in extra:
            try:
                domain = SpecialistDomain(d)
                if domain not in base:
                    base.append(domain)
            except ValueError:
                pass

        return base

    @staticmethod
    def _extract_entities(query: str, context: dict) -> dict[str, str]:
        """Extract molecule and indication from query or context."""
        molecule = context.get("molecule", "")
        indication = context.get("indication", "")

        # Simple named entity patterns
        if not molecule:
            patterns = [
                r"(?:for|of|drug|candidate)\s+([A-Z][a-z]+(?:mab|nib|mib|tinib|zomib|cept|plermin|parin|sartan|pril|olol|statin|dipine|afil|cycline|floxacin|prazole))",
                r"([A-Z][a-z]{3,20})\s+(?:in|for|against)\s+",
            ]
            for pattern in patterns:
                m = re.search(pattern, query)
                if m:
                    molecule = m.group(1)
                    break

        if not indication:
            patterns = [
                r"(?:in|for|against|treating|treats?)\s+([A-Za-z\s]{3,40}?)(?:\.|$|\?)",
            ]
            for pattern in patterns:
                m = re.search(pattern, query)
                if m:
                    indication = m.group(1).strip()
                    break

        return {"molecule": molecule, "indication": indication}

    @staticmethod
    def _classification_confidence(query_lower: str, mclass: MissionClass) -> float:
        """Estimate classification confidence as a ratio of matched keywords."""
        keywords = MISSION_CLASS_KEYWORDS.get(mclass, [])
        if not keywords:
            return 0.5

        matched = sum(1 for kw in keywords if kw.lower() in query_lower)
        if matched >= 3:
            return 0.95
        if matched >= 2:
            return 0.85
        if matched >= 1:
            return 0.70
        return 0.40  # Default match
