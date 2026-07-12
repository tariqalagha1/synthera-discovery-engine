"""
compound_normalizer.py — Normalize compound names to standard ontologies
using fuzzy matching against DrugBank, ChEMBL, and PubChem reference sets.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any


@dataclass
class NormalizedCompound:
    original_name: str
    canonical_name: str
    match_confidence: float
    matched_ontology: str = ""
    ontology_id: str = ""
    synonyms: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_name": self.original_name,
            "canonical_name": self.canonical_name,
            "match_confidence": self.match_confidence,
            "matched_ontology": self.matched_ontology,
            "ontology_id": self.ontology_id,
            "synonyms": self.synonyms,
            "warnings": self.warnings,
        }


class CompoundNormalizer:
    """
    Normalize compound names to standard ontologies.

    Uses:
    - Exact match against known compound database
    - Fuzzy matching for approximate matches
    - Common synonym resolution
    - Salt/stereoisomer stripping for cleaner matching
    """

    # Common salt and stereoisomer suffixes to strip
    SALT_PATTERNS = [
        " hydrochloride", " hcl", " sodium", " potassium", " calcium",
        " magnesium", " sulfate", " phosphate", " acetate", " citrate",
        " maleate", " fumarate", " tartrate", " succinate", " mesylate",
        " besylate", " tosylate", " bromide", " iodide", " nitrate",
        " dihydrochloride", " monohydrochloride", " trihydrate", " monohydrate",
        " dihydrate", " anhydrous",
    ]

    # Stereoisomer prefixes to normalize
    STEREO_PREFIXES = [
        "(r)-", "(s)-", "(+)-", "(-)-", "(±)-", "d-", "l-", "dl-",
        "r-", "s-", "trans-", "cis-",
    ]

    def __init__(self):
        # Known compound registry — built-in reference set
        self._registry: dict[str, dict[str, Any]] = self._build_reference_registry()

    def normalize(self, record: dict[str, Any]) -> NormalizedCompound:
        """
        Normalize a compound record.

        Priority:
        1. Exact match in registry
        2. Fuzzy match (≥ 90% similarity) → auto-accept
        3. Fuzzy match (70-89%) → flagged as ambiguous
        4. No match → unmatched with original name as canonical
        """
        original = str(record.get("compound_name", "")).strip()
        if not original:
            raise ValueError("compound_name is required for normalization")

        smiles = str(record.get("smiles", "")).strip()

        # Clean the name
        cleaned = self._clean_name(original)

        # 1. Exact match
        if cleaned.lower() in self._registry:
            entry = self._registry[cleaned.lower()]
            return NormalizedCompound(
                original_name=original,
                canonical_name=entry["name"],
                match_confidence=1.0,
                matched_ontology=entry.get("ontology", ""),
                ontology_id=entry.get("id", ""),
                synonyms=entry.get("synonyms", []),
            )

        # 2. Fuzzy match
        best_match = None
        best_score = 0.0

        for key, entry in self._registry.items():
            score = SequenceMatcher(None, cleaned.lower(), key).ratio()
            if score > best_score:
                best_score = score
                best_match = entry

        if best_match and best_score >= 0.90:
            return NormalizedCompound(
                original_name=original,
                canonical_name=best_match["name"],
                match_confidence=round(best_score, 2),
                matched_ontology=best_match.get("ontology", ""),
                ontology_id=best_match.get("id", ""),
                synonyms=best_match.get("synonyms", []),
            )

        if best_match and best_score >= 0.70:
            return NormalizedCompound(
                original_name=original,
                canonical_name=best_match["name"],
                match_confidence=round(best_score, 2),
                matched_ontology=best_match.get("ontology", ""),
                ontology_id=best_match.get("id", ""),
                synonyms=best_match.get("synonyms", []),
                warnings=[f"Ambiguous match: {best_match['name']} (confidence: {best_score:.0%}). Review recommended."],
            )

        # 3. No match found
        return NormalizedCompound(
            original_name=original,
            canonical_name=cleaned,
            match_confidence=0.0,
            matched_ontology="",
            ontology_id="",
            warnings=["No match found in reference registries. Manual review required."],
        )

    def _clean_name(self, name: str) -> str:
        """Clean and normalize compound name for matching."""
        cleaned = name.strip()

        # Strip salt suffixes
        for salt in self.SALT_PATTERNS:
            if cleaned.lower().endswith(salt.lower()):
                cleaned = cleaned[:-len(salt)].strip()
                break

        # Strip stereoisomer prefixes
        for prefix in self.STEREO_PREFIXES:
            if cleaned.lower().startswith(prefix.lower()):
                cleaned = cleaned[len(prefix):].strip()
                break

        return cleaned

    def _build_reference_registry(self) -> dict[str, dict[str, Any]]:
        """
        Build the reference compound registry.

        Contains commonly repurposed and well-known drugs with their ontology mappings.
        In production, this would be populated from DrugBank/ChEMBL/PubChem APIs.
        """
        return {
            "metformin": {
                "name": "Metformin",
                "ontology": "DrugBank",
                "id": "DB00331",
                "synonyms": ["Glucophage", "dimethylbiguanide", "Metformin HCl"],
            },
            "sildenafil": {
                "name": "Sildenafil",
                "ontology": "DrugBank",
                "id": "DB00203",
                "synonyms": ["Viagra", "Revatio", "UK-92480"],
            },
            "thalidomide": {
                "name": "Thalidomide",
                "ontology": "DrugBank",
                "id": "DB01041",
                "synonyms": ["Thalomid", "Immunoprin"],
            },
            "semaglutide": {
                "name": "Semaglutide",
                "ontology": "DrugBank",
                "id": "DB13928",
                "synonyms": ["Ozempic", "Wegovy", "Rybelsus"],
            },
            "bupropion": {
                "name": "Bupropion",
                "ontology": "DrugBank",
                "id": "DB01156",
                "synonyms": ["Wellbutrin", "Zyban", "amfebutamone"],
            },
            "propranolol": {
                "name": "Propranolol",
                "ontology": "DrugBank",
                "id": "DB00571",
                "synonyms": ["Inderal", "Propranolol HCl"],
            },
            "minoxidil": {
                "name": "Minoxidil",
                "ontology": "DrugBank",
                "id": "DB00350",
                "synonyms": ["Rogaine", "Loniten"],
            },
            "colchicine": {
                "name": "Colchicine",
                "ontology": "DrugBank",
                "id": "DB01394",
                "synonyms": ["Colcrys", "Mitigare"],
            },
            "aspirin": {
                "name": "Aspirin",
                "ontology": "DrugBank",
                "id": "DB00945",
                "synonyms": ["Acetylsalicylic acid", "ASA", "Ecotrin"],
            },
            "ibuprofen": {
                "name": "Ibuprofen",
                "ontology": "DrugBank",
                "id": "DB01050",
                "synonyms": ["Advil", "Motrin", "Brufen"],
            },
            "atorvastatin": {
                "name": "Atorvastatin",
                "ontology": "DrugBank",
                "id": "DB01076",
                "synonyms": ["Lipitor", "Sortis"],
            },
            "omeprazole": {
                "name": "Omeprazole",
                "ontology": "DrugBank",
                "id": "DB00338",
                "synonyms": ["Prilosec", "Losec", "Zegerid"],
            },
            "naltrexone": {
                "name": "Naltrexone",
                "ontology": "DrugBank",
                "id": "DB00704",
                "synonyms": ["Vivitrol", "Revia", "low-dose naltrexone", "LDN"],
            },
            "donepezil": {
                "name": "Donepezil",
                "ontology": "DrugBank",
                "id": "DB00843",
                "synonyms": ["Aricept"],
            },
            "ipilimumab": {
                "name": "Ipilimumab",
                "ontology": "DrugBank",
                "id": "DB06186",
                "synonyms": ["Yervoy", "MDX-010"],
            },
            "dexamethasone": {
                "name": "Dexamethasone",
                "ontology": "DrugBank",
                "id": "DB01234",
                "synonyms": ["Decadron", "DexPak"],
            },
            "losartan": {
                "name": "Losartan",
                "ontology": "DrugBank",
                "id": "DB00678",
                "synonyms": ["Cozaar", "Hyzaar"],
            },
            "fluoxetine": {
                "name": "Fluoxetine",
                "ontology": "DrugBank",
                "id": "DB00472",
                "synonyms": ["Prozac", "Sarafem"],
            },
            "gabapentin": {
                "name": "Gabapentin",
                "ontology": "DrugBank",
                "id": "DB00996",
                "synonyms": ["Neurontin", "Gralise", "Horizant"],
            },
            "pregabalin": {
                "name": "Pregabalin",
                "ontology": "DrugBank",
                "id": "DB00230",
                "synonyms": ["Lyrica"],
            },
        }
