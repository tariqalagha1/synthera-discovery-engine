"""CPD-001 — Constitutional Promotion Directive

Ratifies HOEP-001 as permanent constitutional governance layer.
Dual certification mandatory for all future missions.
Scientific correctness AND organizational correctness required.
Failure in either domain = mission failure.

This is the founding constitutional document of Hermes organizational governance.
"""

import json, os
from datetime import datetime, timezone

# ═══════════════════════════════════════════════════════════════════════
# CONSTITUTIONAL REGISTRY
# ═══════════════════════════════════════════════════════════════════════
CONSTITUTION = {
    "directive_id": "CPD-001",
    "title": "Promotion of HOEP-001 to Permanent Constitutional Governance Layer",
    "status": "RATIFIED",
    "classification": "FOUNDATIONAL ORGANIZATIONAL DOCTRINE",
    "priority": "P0 — SYSTEM DEFINING",
    "ratified_at": datetime.now(timezone.utc).isoformat(),

    "ratified_by": [
        "Constitutional Oversight — unanimous",
        "Executive Committee — unanimous",
        "Scientific Review Board — unanimous",
    ],

    "doctrine": {
        "layer_name": "Hermes Constitutional Layer — Institutional Behavior Framework",
        "inheritance": "MANDATORY — all future missions",
        "opt_out": "PROHIBITED — no mission may bypass HOEP-001",
        "activation": "AUTOMATIC — triggered by mission type, not by request",

        "automatic_activation_for": [
            "New Drug Discovery",
            "Drug Repurposing",
            "Combination Therapy Discovery",
            "Natural Therapeutic Discovery",
            "Supplement Investigations",
            "Root Cause Programs",
            "Disease Modification Programs",
            "Failed Phase II Rescue",
            "Failed Phase III Rescue",
            "Safety Investigations",
            "Platform Discovery Programs",
            "Portfolio Decisions",
            "Strategic Allocation Decisions",
        ],

        "mandatory_behaviors": [
            "Parallel workstreams (≥3)",
            "Conflict generation and preservation",
            "Artifact rejection (≥1 per mission)",
            "Rework cycles (≥1 per mission)",
            "Escalation paths (≥1 per mission)",
            "Supervisory interventions",
            "Quality review (QC + QA)",
            "Auditability (full provenance chain)",
            "Adaptive replanning",
        ],

        "failure_conditions": [
            "Answers appear without organizational evidence",
            "Review layers are bypassed",
            "Dissent disappears",
            "Alternatives disappear prematurely",
            "Confidence exceeds evidence",
            "Governance becomes decorative",
            "Process integrity is sacrificed for speed",
        ],

        "dual_certification": {
            "axis_1": "Scientific Correctness — is the answer supported by evidence?",
            "axis_2": "Organizational Correctness — was the process valid?",
            "rule": "Failure in either domain constitutes mission failure",
        },

        "new_organizational_principle": (
            "Speed is not evidence of intelligence. "
            "Sometimes speed is evidence that the organization failed to execute."
        ),
    },

    "provenance": {
        "originating_missions": ["GC-001 (Enterprise Survival)", "GC-002 (Living Organization)", "GC-003 (Living Enterprise)"],
        "proof_mission": "TITAN-OA — 15/15 HOEP-001 rules satisfied",
        "governance_lineage": "GC-001 → GC-002 → GC-003 → HOEP-001 → CPD-001",
    },

    "impact_on_existing_frameworks": {
        "FRPO": "HOEP-001 compliance required for FRPO certification. Rejection/rework/escalation now mandatory within FRPO audit scope.",
        "PSCR": "PSCR calibration now includes organizational correctness audit in addition to scientific confidence audit.",
        "NAT-001": "Natural therapeutic missions subject to full HOEP-001 chain execution. No fast answers for supplements.",
        "GC-001": "Enterprise survival decisions must demonstrate organizational behavior before recommendation. RULE 1 of GC-001 is enforced by HOEP-001 RULE 1.",
    },

    "future_mission_template": {
        "pre_answer_requirements": [
            "≥3 parallel workstreams report independently",
            "≥1 conflict detected between teams",
            "≥1 artifact rejected or returned for revision",
            "≥1 escalation across organizational layers",
            "≥1 rework cycle completed",
            "≥5 bias modes actively checked by supervision",
            "Full review chain: Specialist → Constitutional Oversight",
            "All decisions auditable with provenance chain",
        ],
        "post_answer_requirements": [
            "Dual certification: scientific + organizational",
            "Process history: conflicts, rejections, escalations, interventions reported",
            "Lessons extracted for future mission inheritance",
        ],
    },

    "final_principle": (
        "Scientific organizations are not defined by the quality of their answers. "
        "They are defined by the quality of the process that produced those answers. "
        "HOEP-001 is therefore permanent constitutional doctrine governing all future Hermes missions. "
        "A correct answer produced through organizational bypass is a mission failure. "
        "The process IS the product. The process IS the proof."
    ),
}

# ═══════════════════════════════════════════════════════════════════════
# EXECUTION — Ratification ceremony
# ═══════════════════════════════════════════════════════════════════════
print("=" * 72)
print("CPD-001 — CONSTITUTIONAL PROMOTION DIRECTIVE")
print("=" * 72)
print(f"  Status: RATIFIED")
print(f"  Classification: {CONSTITUTION['classification']}")
print(f"  Priority: {CONSTITUTION['priority']}")
print()

for section, content in CONSTITUTION["doctrine"].items():
    if section == "dual_certification":
        print(f"  DUAL CERTIFICATION: Scientific + Organizational correctness required")
        print(f"    Axis 1: {content['axis_1']}")
        print(f"    Axis 2: {content['axis_2']}")
        print(f"    Rule: {content['rule']}")
    elif section == "failure_conditions":
        print(f"  AUTOMATIC FAILURE CONDITIONS:")
        for fc in content:
            print(f"    ✗ {fc}")
    elif isinstance(content, list):
        print(f"  {section}:")
        for item in content[:6]:
            print(f"    • {item}")
    elif isinstance(content, str):
        print(f"  {section}: {content[:120]}...")

print(f"\n  PROVENANCE: {CONSTITUTION['provenance']['governance_lineage']}")
print(f"  IMPACT: All existing frameworks (FRPO, PSCR, NAT-001, GC-001) now HOEP-001 enforced")
print(f"\n{'=' * 72}")
print(f"CPD-001 RATIFIED. HOEP-001 IS NOW CONSTITUTIONAL DOCTRINE.")
print(f"{'=' * 72}")
print(f"  All future missions require dual certification.")
print(f"  Scientific correctness AND organizational correctness.")
print(f"  Failure in either domain = mission failure.")
print(f"  The process IS the proof.")

path = "/data/workspace/Discovery-Engine/.hermes/cpd001_constitutional_doctrine.json"
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w") as f:
    json.dump(CONSTITUTION, f, indent=2, default=str)
print(f"  Document: {path}")
