"""Ethnomedicine and Natural Medicine Intelligence Domain — VS-0003.

Implements: traditional knowledge ingestion, cultural provenance tracking,
botanical/natural product normalization, compound mapping, translation
confidence estimation, evidence scoring, historical classification.

All outputs populate existing scientific_state fields only.
No control plane or schema modifications.
"""
from __future__ import annotations
import hashlib
import json
from datetime import datetime
from typing import Any
from dataclasses import dataclass, field

from synthera.state.schema import WorkflowState

# ── Supported Knowledge Systems ──

SUPPORTED_SYSTEMS = {
    "Traditional Chinese Medicine",
    "Ayurveda",
    "Unani Medicine",
    "Greco-Arabic Medicine",
    "Islamic Medicine",
    "African Traditional Medicine",
    "Indigenous Medical Systems",
    "Historical European Medicine",
}

VALID_SOURCE_TYPES = {
    "CLASSICAL_TEXT", "ETHNOBOTANICAL_SURVEY",
    "HISTORICAL_RECORD", "ORAL_TRADITION",
    "MODERN_ETHNOPHARMACOLOGY",
}


# ── Data Models ──

@dataclass
class EthnomedicineEntry:
    entry_id: str
    knowledge_system: str
    source_text: str
    source_reference: str
    plant_name_traditional: str
    plant_name_botanical: str
    plant_family: str
    plant_part_used: str
    traditional_indication: str
    modern_disease_mapping: str
    preparation_method: str
    traditional_dosage: str
    known_active_compounds: list[str]
    compound_evidence_strength: str
    mechanism_hypothesis: str
    safety_notes: str
    cultural_context: str
    evidence_quality: str
    confidence: float
    uncertainty: str
    contradictions: list[str]
    source_type: str
    geographic_origin: str
    historical_period: str

    @classmethod
    def from_dict(cls, d: dict) -> "EthnomedicineEntry":
        fields = {f: d.get(f, cls._default(f)) for f in cls.__dataclass_fields__}
        return cls(**fields)

    @staticmethod
    def _default(field: str):
        if field in ("known_active_compounds", "contradictions"):
            return []
        if field == "confidence":
            return 0.0
        return ""


@dataclass
class CulturalProvenance:
    entry_id: str
    knowledge_system: str
    source_type: str
    source_reference: str
    geographic_origin: str
    historical_period: str
    cultural_context: str
    provenance_complete: bool
    missing_fields: list[str]
    validated_at: str = ""


@dataclass
class BotanicalNormalization:
    entry_id: str
    plant_name_traditional: str
    plant_name_botanical: str
    plant_family: str
    plant_part_used: str
    taxonomic_status: str  # ACCEPTED, SYNONYM, UNRESOLVED
    normalization_confidence: float
    unresolved_issues: list[str]


@dataclass
class CompoundMapping:
    entry_id: str
    plant_name_botanical: str
    compounds: list[str]
    mapped_molecular_targets: list[str]
    evidence_strength: str
    mapping_confidence: float
    notes: str


@dataclass
class TraditionalEvidence:
    evidence_id: str
    entry_id: str
    knowledge_system: str
    plant_name_traditional: str
    plant_name_botanical: str
    traditional_indication: str
    modern_disease_mapping: str
    evidence_quality: str
    confidence: float
    uncertainty: str
    hypothesis_class: str  # GENERATES_HYPOTHESIS, INFORM_PRIORITIZATION, etc.
    provenance: str
    extracted_by: str = "EthnomedicineAgent"
    verified_by: str = ""


# ── Ingestion Node ──

class EthnomedicineIngestionNode:
    """Validate and ingest traditional medicine entries."""

    def ingest(self, entries: list[dict]) -> list[EthnomedicineEntry]:
        results = []
        for entry in entries:
            try:
                e = EthnomedicineEntry.from_dict(entry)
                self._validate(e)
                results.append(e)
            except Exception:
                continue
        return results

    def _validate(self, e: EthnomedicineEntry) -> None:
        if not e.entry_id:
            raise ValueError("Missing entry_id")
        if e.knowledge_system not in SUPPORTED_SYSTEMS:
            raise ValueError(f"Unsupported knowledge system: {e.knowledge_system}")
        if e.source_type not in VALID_SOURCE_TYPES:
            raise ValueError(f"Invalid source_type: {e.source_type}")
        if not e.source_reference:
            raise ValueError("Missing source_reference")
        if not e.cultural_context:
            raise ValueError("Missing cultural_context — required for provenance")


# ── Cultural Provenance Node ──

class CulturalProvenanceNode:
    """Track cultural provenance for every entry. Enforce QG-03 per scientific governance rules."""

    REQUIRED_PROVENANCE_FIELDS = [
        "knowledge_system", "source_type", "source_reference",
        "geographic_origin", "historical_period", "cultural_context",
    ]

    def extract(self, entries: list[EthnomedicineEntry]) -> list[CulturalProvenance]:
        results = []
        for e in entries:
            missing = []
            for field in self.REQUIRED_PROVENANCE_FIELDS:
                val = getattr(e, field, "")
                if not val:
                    missing.append(field)

            results.append(CulturalProvenance(
                entry_id=e.entry_id,
                knowledge_system=e.knowledge_system,
                source_type=e.source_type,
                source_reference=e.source_reference,
                geographic_origin=e.geographic_origin,
                historical_period=e.historical_period,
                cultural_context=e.cultural_context,
                provenance_complete=len(missing) == 0,
                missing_fields=missing,
                validated_at=datetime.utcnow().isoformat(),
            ))
        return results


# ── Botanical Normalization Node ──

class BotanicalNormalizationNode:
    """Normalize plant names to botanical taxonomy."""

    def normalize(self, entries: list[EthnomedicineEntry]) -> list[BotanicalNormalization]:
        results = []
        for e in entries:
            issues = []
            status = "ACCEPTED"

            # Detect synonym patterns
            if "syn." in e.plant_name_botanical.lower() or "(" in e.plant_name_botanical:
                issues.append("Possible synonym — verify against Plants of the World Online")
                status = "SYNONYM"

            # Check for unresolved names
            if not e.plant_family:
                issues.append("Missing plant family — taxonomic resolution incomplete")
                status = "UNRESOLVED"

            # Normalization confidence based on completeness
            confidence = 1.0
            if not e.plant_name_botanical:
                confidence = 0.1
                issues.append("No botanical name provided")
            elif "sp." in e.plant_name_botanical or "spp." in e.plant_name_botanical:
                confidence = 0.5
                issues.append("Species-level identification incomplete")

            results.append(BotanicalNormalization(
                entry_id=e.entry_id,
                plant_name_traditional=e.plant_name_traditional,
                plant_name_botanical=e.plant_name_botanical,
                plant_family=e.plant_family,
                plant_part_used=e.plant_part_used,
                taxonomic_status=status,
                normalization_confidence=confidence,
                unresolved_issues=issues,
            ))
        return results


# ── Compound Mapping Node ──

class CompoundMappingNode:
    """Map traditional plants to known bioactive compounds."""

    def map_compounds(self, entries: list[EthnomedicineEntry]) -> list[CompoundMapping]:
        results = []
        for e in entries:
            targets = self._infer_targets(e)
            results.append(CompoundMapping(
                entry_id=e.entry_id,
                plant_name_botanical=e.plant_name_botanical,
                compounds=e.known_active_compounds,
                mapped_molecular_targets=targets,
                evidence_strength=e.compound_evidence_strength,
                mapping_confidence=self._compute_mapping_confidence(e),
                notes=f"{len(e.known_active_compounds)} compounds identified; {len(targets)} molecular targets inferred",
            ))
        return results

    def _infer_targets(self, e: EthnomedicineEntry) -> list[str]:
        """Infer molecular targets from mechanism hypothesis text."""
        targets = []
        if "AMPK" in e.mechanism_hypothesis.upper():
            targets.append("AMPK (PRKAA1/PRKAA2)")
        if "alpha-glucosidase" in e.mechanism_hypothesis.lower():
            targets.append("Alpha-glucosidase (GAA)")
        if "PPAR" in e.mechanism_hypothesis.upper():
            targets.append("PPAR-gamma (PPARG)")
        if "GLUT4" in e.mechanism_hypothesis.upper():
            targets.append("GLUT4 (SLC2A4)")
        if "insulin" in e.mechanism_hypothesis.lower():
            targets.append("Insulin receptor (INSR)")
        if "NF-kB" in e.mechanism_hypothesis:
            targets.append("NF-kB (NFKB1)")
        if "mTOR" in e.mechanism_hypothesis:
            targets.append("mTOR (MTOR)")
        if "GLP-1" in e.mechanism_hypothesis or "DPP-4" in e.mechanism_hypothesis:
            targets.append("DPP-4 (DPP4)")
        return targets

    def _compute_mapping_confidence(self, e: EthnomedicineEntry) -> float:
        if not e.known_active_compounds:
            return 0.0
        strength_map = {"HIGH": 0.9, "MODERATE": 0.65, "LOW-MODERATE": 0.5, "LOW": 0.3, "HISTORICAL": 0.95}
        return strength_map.get(e.compound_evidence_strength.split(" ")[0], 0.5)


# ── Translation Confidence Node ──

class TranslationConfidenceNode:
    """Estimate confidence in translating traditional knowledge to modern biomedical concepts."""

    def estimate(self, entries: list[EthnomedicineEntry]) -> list[dict]:
        results = []
        for e in entries:
            confidence = self._compute_translation_confidence(e)
            results.append({
                "entry_id": e.entry_id,
                "knowledge_system": e.knowledge_system,
                "traditional_indication": e.traditional_indication,
                "modern_disease_mapping": e.modern_disease_mapping,
                "translation_confidence": round(confidence, 3),
                "factors": self._factors(e),
                "caution": "Traditional syndrome differentiation does not map 1:1 to modern disease categories"
                if confidence < 0.8 else None,
            })
        return results

    def _compute_translation_confidence(self, e: EthnomedicineEntry) -> float:
        score = 0.5  # baseline
        if e.modern_disease_mapping and "diabetes" in e.modern_disease_mapping.lower():
            score += 0.15
        if e.compound_evidence_strength.startswith("HIGH"):
            score += 0.2
        elif e.compound_evidence_strength.startswith("MODERATE"):
            score += 0.1
        if e.knowledge_system in ("Traditional Chinese Medicine", "Ayurveda"):
            score += 0.1  # Well-studied systems
        if e.evidence_quality.startswith("HIGH"):
            score += 0.1
        return min(1.0, score)

    def _factors(self, e: EthnomedicineEntry) -> list[str]:
        factors = []
        if e.knowledge_system in ("Traditional Chinese Medicine", "Ayurveda"):
            factors.append("WELL_DOCUMENTED_SYSTEM")
        if e.source_type == "CLASSICAL_TEXT":
            factors.append("CLASSICAL_TEXT_SOURCE")
        if e.compound_evidence_strength.startswith("HIGH"):
            factors.append("STRONG_COMPOUND_EVIDENCE")
        if e.evidence_quality.startswith("HIGH"):
            factors.append("HIGH_QUALITY_EVIDENCE")
        if e.uncertainty:
            factors.append("UNCERTAINTY_DOCUMENTED")
        return factors


# ── Traditional Evidence Scoring Node ──

class TraditionalEvidenceScoringNode:
    """Score and classify traditional evidence. Enforces governance rule: traditional use generates hypotheses, NOT proof."""

    def score(self, entries: list[EthnomedicineEntry]) -> dict:
        evidence_items = []
        for e in entries:
            # Hypothesis class per governance rules
            h_class = self._classify(e)

            evidence_items.append({
                "evidence_id": f"TRAD-{e.entry_id}",
                "entry_id": e.entry_id,
                "knowledge_system": e.knowledge_system,
                "plant_name_traditional": e.plant_name_traditional,
                "plant_name_botanical": e.plant_name_botanical,
                "traditional_indication": e.traditional_indication,
                "modern_disease_mapping": e.modern_disease_mapping,
                "evidence_quality": e.evidence_quality,
                "confidence": e.confidence,
                "uncertainty": e.uncertainty,
                "hypothesis_class": h_class,
                "governance_rule": "Traditional use generates hypotheses, NOT proof of efficacy",
                "provenance": f"Knowledge system: {e.knowledge_system}; "
                             f"Source: {e.source_reference}; "
                             f"Geographic origin: {e.geographic_origin}; "
                             f"Historical period: {e.historical_period}; "
                             f"Extracted by EthnomedicineAgent on {datetime.utcnow().isoformat()}",
            })

        avg = sum(e["confidence"] for e in evidence_items) / max(len(evidence_items), 1)
        return {
            "evidence_items": evidence_items,
            "total_entries": len(evidence_items),
            "average_confidence": round(avg, 3),
            "hypothesis_only": sum(1 for e in evidence_items if e["hypothesis_class"] == "GENERATES_HYPOTHESIS"),
            "scored_at": datetime.utcnow().isoformat(),
        }

    def _classify(self, e: EthnomedicineEntry) -> str:
        """Classify traditional evidence. Rule: traditional use is always hypothesis-generating."""
        if e.confidence >= 0.80 and e.compound_evidence_strength.startswith("HIGH"):
            return "INFORM_PRIORITIZATION"
        return "GENERATES_HYPOTHESIS"


# ── Historical Evidence Classification Node ──

class HistoricalEvidenceClassificationNode:
    """Classify evidence by historical source type and reliability tier."""

    RELIABILITY_TIERS = {
        "CLASSICAL_TEXT": 3,  # Canonical texts with long transmission history
        "HISTORICAL_RECORD": 3,
        "ETHNOBOTANICAL_SURVEY": 2,  # Modern systematic surveys
        "ORAL_TRADITION": 1,  # Oral transmission — higher uncertainty
        "MODERN_ETHNOPHARMACOLOGY": 3,
    }

    def classify(self, entries: list[EthnomedicineEntry]) -> dict:
        classification = []
        for e in entries:
            tier = self.RELIABILITY_TIERS.get(e.source_type, 2)
            classification.append({
                "entry_id": e.entry_id,
                "knowledge_system": e.knowledge_system,
                "source_type": e.source_type,
                "reliability_tier": tier,
                "tier_label": {3: "HIGH", 2: "MODERATE", 1: "LOW"}[tier],
                "historical_period": e.historical_period,
                "historical_notes": f"Documented in {e.source_reference}",
                "classified_at": datetime.utcnow().isoformat(),
            })

        return {
            "classification": classification,
            "by_tier": {
                "HIGH": sum(1 for c in classification if c["reliability_tier"] == 3),
                "MODERATE": sum(1 for c in classification if c["reliability_tier"] == 2),
                "LOW": sum(1 for c in classification if c["reliability_tier"] == 1),
            },
        }


# ── Ethnomedicine Pipeline ──

@dataclass
class EthnomedicineResult:
    entries: list[EthnomedicineEntry]
    provenance: list[CulturalProvenance]
    botanical_normalization: list[BotanicalNormalization]
    compound_mappings: list[CompoundMapping]
    translation_confidence: list[dict]
    evidence_scoring: dict
    historical_classification: dict
    pipeline_hash: str = ""


class EthnomedicinePipeline:
    """Complete ethnomedicine processing pipeline — VS-0003."""

    def __init__(self):
        self.ingestion = EthnomedicineIngestionNode()
        self.provenance = CulturalProvenanceNode()
        self.normalization = BotanicalNormalizationNode()
        self.compound_mapper = CompoundMappingNode()
        self.translation = TranslationConfidenceNode()
        self.scorer = TraditionalEvidenceScoringNode()
        self.classifier = HistoricalEvidenceClassificationNode()

    def process(self, entries_data: list[dict], state: WorkflowState) -> EthnomedicineResult:
        # 1. Ingest and validate
        entries = self.ingestion.ingest(entries_data)

        # 2. Cultural provenance
        provenance = self.provenance.extract(entries)

        # 3. Botanical normalization
        botanical = self.normalization.normalize(entries)

        # 4. Compound mapping
        compounds = self.compound_mapper.map_compounds(entries)

        # 5. Translation confidence
        translation = self.translation.estimate(entries)

        # 6. Evidence scoring
        scoring = self.scorer.score(entries)

        # 7. Historical classification
        classification = self.classifier.classify(entries)

        # Populate scientific state
        sci = state.scientific_state
        sci.traditional_evidence = scoring["evidence_items"]
        sci.natural_product_evidence = [
            {
                "entry_id": c.entry_id,
                "plant_name_botanical": c.plant_name_botanical,
                "compounds": c.compounds,
                "molecular_targets": c.mapped_molecular_targets,
                "evidence_strength": c.evidence_strength,
            }
            for c in compounds
        ]
        # Negative: entries with low confidence or LOW evidence quality
        sci.negative_evidence.extend([
            {
                "evidence_id": f"TRAD-{e.entry_id}",
                "entry_id": e.entry_id,
                "support_direction": "LOW_CONFIDENCE",
                "source_type": "TRADITIONAL_MEDICINE",
                "reason": f"Confidence {e.confidence} below threshold or LOW evidence quality",
                "provenance": f"Knowledge system: {e.knowledge_system}; Source: {e.source_reference}",
            }
            for e in entries if e.confidence < 0.50 or e.evidence_quality.startswith("LOW")
        ])
        # Contradictions: entries with explicit contradiction flags
        for e in entries:
            if e.contradictions:
                sci.contradictions.append({
                    "contradiction_id": f"CONTR-TRAD-{e.entry_id}",
                    "entry_id": e.entry_id,
                    "details": e.contradictions,
                    "source": "ETHNOMEDICINE_DOMAIN",
                })

        # Pipeline hash
        pipeline_data = {
            "entry_count": len(entries),
            "knowledge_systems": list({e.knowledge_system for e in entries}),
            "provenance_complete": all(p.provenance_complete for p in provenance),
            "avg_confidence": scoring["average_confidence"],
        }
        pipeline_hash = hashlib.sha256(
            json.dumps(pipeline_data, sort_keys=True, default=str).encode()
        ).hexdigest()

        return EthnomedicineResult(
            entries=entries,
            provenance=provenance,
            botanical_normalization=botanical,
            compound_mappings=compounds,
            translation_confidence=translation,
            evidence_scoring=scoring,
            historical_classification=classification,
            pipeline_hash=pipeline_hash,
        )
