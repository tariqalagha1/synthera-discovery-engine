"""Dossier Builder — assembles reports from governed workflow artifacts.

Reads from scientific_state, portfolio_state, audit_state, and registry_state.
Produces structured DossierContent for each report type.

Governance: preserves contradictions, negative evidence, provenance.
No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from .types import ReportType, DossierContent, ReportMetadata


class DossierBuilder:
    """Assembles report dossiers from governed workflow state.

    Each build_* method reads from WorkflowState and returns DossierContent.
    All evidence is preserved — positive, negative, and contradictory.
    """

    def __init__(self):
        pass

    # ── Build Methods ──

    def build_executive_summary(self, state: dict[str, Any],
                                 metadata: ReportMetadata) -> DossierContent:
        """Build an executive summary report — board-ready overview."""
        sci = state.get("scientific_state", {})
        port = state.get("portfolio_state", {})
        ctrl = state.get("control_state", {})

        dossier = DossierContent(
            report_id=metadata.report_id,
            report_type=ReportType.EXECUTIVE_SUMMARY,
            title=f"Executive Summary — Workflow {metadata.workflow_id[:8]}",
        )

        # Executive summary text
        dossier.executive_summary = self._build_executive_text(sci, port, ctrl)

        # Key evidence summary (top 5 by confidence)
        all_evidence = self._collect_all_evidence(sci)
        dossier.evidence_items = sorted(
            all_evidence, key=lambda e: e.get("confidence", 0), reverse=True
        )[:10]

        # Portfolio assessment
        dossier.sections.append({
            "heading": "Portfolio Assessment",
            "content": self._format_portfolio(port),
        })

        # Confidence overview
        dossier.confidence_assessment = self._confidence_summary(sci, port)

        # Key findings
        dossier.sections.append({
            "heading": "Key Findings",
            "content": self._extract_key_findings(sci),
        })

        # Governance note
        dossier.sections.append({
            "heading": "Governance Statement",
            "content": (
                "This report was generated from governed Synthera artifacts. "
                "All confidence scores are computational estimates — not clinical validations. "
                "Human review is required before publication or decision-making. "
                "Contradictions and negative evidence are preserved in this dossier."
            ),
        })

        return dossier

    def build_scientific_dossier(self, state: dict[str, Any],
                                  metadata: ReportMetadata) -> DossierContent:
        """Build a complete scientific dossier — scientist-ready."""
        sci = state.get("scientific_state", {})
        port = state.get("portfolio_state", {})
        audit = state.get("audit_state", {})

        dossier = DossierContent(
            report_id=metadata.report_id,
            report_type=ReportType.SCIENTIFIC_DOSSIER,
            title=f"Scientific Dossier — Workflow {metadata.workflow_id[:8]}",
        )

        # Hypothesis details
        input_ctx = sci.get("input_context", {})
        if input_ctx:
            dossier.sections.append({
                "heading": "Hypothesis",
                "content": json.dumps(input_ctx, indent=2, default=str),
            })

        # Literature evidence section
        lit = sci.get("literature_evidence", [])
        if lit:
            dossier.sections.append({
                "heading": f"Literature Evidence ({len(lit)} items)",
                "content": self._summarize_evidence_domain(lit, "Literature"),
            })
            dossier.evidence_items.extend(lit)

        # Traditional/natural product evidence
        trad = sci.get("traditional_evidence", [])
        nat = sci.get("natural_product_evidence", [])
        if trad or nat:
            combined = trad + nat
            dossier.sections.append({
                "heading": f"Traditional & Natural Product Evidence ({len(combined)} items)",
                "content": self._summarize_evidence_domain(combined, "Traditional Knowledge"),
            })
            dossier.evidence_items.extend(combined)

        # RWE evidence section
        rwe = sci.get("rwe_evidence", [])
        if rwe:
            dossier.sections.append({
                "heading": f"Real-World Evidence ({len(rwe)} items)",
                "content": self._summarize_evidence_domain(rwe, "Real-World Evidence"),
            })
            dossier.evidence_items.extend(rwe)

        # Serendipity signals
        ser = sci.get("serendipity_signals", [])
        if ser:
            dossier.sections.append({
                "heading": f"Serendipity Signals ({len(ser)} items)",
                "content": self._summarize_evidence_domain(ser, "Serendipity"),
            })
            dossier.evidence_items.extend(ser)

        # Graph predictions
        graph = sci.get("graph_predictions", [])
        if graph:
            dossier.sections.append({
                "heading": f"Computational Predictions ({len(graph)} items)",
                "content": self._summarize_evidence_domain(graph, "Graph Predictions"),
            })

        # Mechanism analysis
        mech = sci.get("mechanism_dossiers", [])
        dossier.mechanism_analysis = {
            "mechanism_count": len(mech),
            "top_mechanisms": mech[:5] if mech else [],
            "summary": self._mechanism_summary(mech),
        }

        if mech:
            dossier.sections.append({
                "heading": f"Mechanism Analysis ({len(mech)} dossiers)",
                "content": self._mechanism_summary(mech),
            })

        # Portfolio assessment
        dossier.portfolio_assessment = {
            "priority": port.get("priority", ""),
            "scientific_value": port.get("scientific_value", 0),
            "feasibility": port.get("feasibility", 0),
            "safety_risk": port.get("safety_risk", 0),
            "commercial_relevance": port.get("commercial_relevance", 0),
            "strategic_fit": port.get("strategic_fit", ""),
            "portfolio_decision": port.get("portfolio_decision", ""),
        }

        # Rankings
        rankings = sci.get("rankings", [])
        if rankings:
            dossier.sections.append({
                "heading": "Candidate Rankings",
                "content": self._format_rankings(rankings),
            })

        # Confidence assessment
        dossier.confidence_assessment = self._confidence_summary(sci, port)

        # Contradictions (preserved per governance)
        contradictions = sci.get("contradictions", [])
        dossier.contradictions = contradictions
        dossier.sections.append({
            "heading": f"Contradictions ({len(contradictions)} preserved)",
            "content": str(contradictions) if contradictions else "No contradictions identified.",
        })

        # Negative evidence (preserved per governance)
        neg = sci.get("negative_evidence", [])
        dossier.negative_evidence = neg
        dossier.sections.append({
            "heading": f"Negative Evidence ({len(neg)} preserved)",
            "content": str(neg) if neg else "No negative evidence identified.",
        })

        # Model versions from audit state
        dossier.sections.append({
            "heading": "Model & Engine Versions",
            "content": json.dumps({
                "model_versions": audit.get("model_versions", {}),
                "engine_versions": audit.get("engine_versions", {}),
            }, indent=2),
        })

        # Audit references
        audit_events = audit.get("events", [])
        dossier.audit_references = [e.get("event_id", "") for e in audit_events[-20:]]

        return dossier

    def build_evidence_package(self, state: dict[str, Any],
                                metadata: ReportMetadata) -> DossierContent:
        """Build an evidence package — raw evidence with provenance."""
        sci = state.get("scientific_state", {})

        dossier = DossierContent(
            report_id=metadata.report_id,
            report_type=ReportType.EVIDENCE_PACKAGE,
            title=f"Evidence Package — Workflow {metadata.workflow_id[:8]}",
        )

        all_evidence = self._collect_all_evidence(sci)
        dossier.evidence_items = all_evidence
        dossier.sections.append({
            "heading": f"Evidence Inventory ({len(all_evidence)} items)",
            "content": self._evidence_inventory(all_evidence),
        })

        # Evidence by domain
        domains = {
            "Literature": sci.get("literature_evidence", []),
            "Traditional": sci.get("traditional_evidence", []),
            "Natural Products": sci.get("natural_product_evidence", []),
            "RWE": sci.get("rwe_evidence", []),
            "Serendipity": sci.get("serendipity_signals", []),
            "Computational": sci.get("graph_predictions", []),
            "Mechanism": sci.get("mechanism_dossiers", []),
        }
        for domain_name, items in domains.items():
            if items:
                dossier.sections.append({
                    "heading": f"{domain_name} Evidence ({len(items)} items)",
                    "content": self._summarize_evidence_domain(items, domain_name),
                })

        # Contradictions preserved
        dossier.contradictions = sci.get("contradictions", [])
        dossier.negative_evidence = sci.get("negative_evidence", [])

        return dossier

    def build_mechanism_report(self, state: dict[str, Any],
                                metadata: ReportMetadata) -> DossierContent:
        """Build a mechanism-focused report."""
        sci = state.get("scientific_state", {})

        dossier = DossierContent(
            report_id=metadata.report_id,
            report_type=ReportType.MECHANISM_REPORT,
            title=f"Mechanism Report — Workflow {metadata.workflow_id[:8]}",
        )

        mech = sci.get("mechanism_dossiers", [])
        dossier.mechanism_analysis = {
            "mechanism_count": len(mech),
            "detailed_mechanisms": mech,
            "summary": self._mechanism_summary(mech),
        }

        # Supporting molecular evidence
        mol = sci.get("molecular_safety_profiles", [])
        if mol:
            dossier.sections.append({
                "heading": f"Molecular Safety Profiles ({len(mol)})",
                "content": str(mol),
            })

        # Translational assessments
        trans = sci.get("translational_assessments", [])
        if trans:
            dossier.sections.append({
                "heading": f"Translational Assessments ({len(trans)})",
                "content": str(trans),
            })

        return dossier

    def build_portfolio_report(self, state: dict[str, Any],
                                metadata: ReportMetadata) -> DossierContent:
        """Build a portfolio/ranking report."""
        sci = state.get("scientific_state", {})
        port = state.get("portfolio_state", {})

        dossier = DossierContent(
            report_id=metadata.report_id,
            report_type=ReportType.PORTFOLIO_REPORT,
            title=f"Portfolio Report — Workflow {metadata.workflow_id[:8]}",
        )

        dossier.portfolio_assessment = {
            "priority": port.get("priority", ""),
            "scientific_value": port.get("scientific_value", 0),
            "feasibility": port.get("feasibility", 0),
            "safety_risk": port.get("safety_risk", 0),
            "commercial_relevance": port.get("commercial_relevance", 0),
            "resource_estimate": port.get("resource_estimate", ""),
            "strategic_fit": port.get("strategic_fit", ""),
            "dependencies": port.get("dependencies", []),
            "portfolio_decision": port.get("portfolio_decision", ""),
        }

        rankings = sci.get("rankings", [])
        dossier.sections.append({
            "heading": f"Rankings ({len(rankings)} candidates)",
            "content": self._format_rankings(rankings),
        })

        dossier.confidence_assessment = self._confidence_summary(sci, port)

        return dossier

    def build_regulatory_strategy(self, state: dict[str, Any],
                                   metadata: ReportMetadata) -> DossierContent:
        """Build a regulatory strategy report."""
        sci = state.get("scientific_state", {})
        port = state.get("portfolio_state", {})

        dossier = DossierContent(
            report_id=metadata.report_id,
            report_type=ReportType.REGULATORY_STRATEGY,
            title=f"Regulatory Strategy Report — Workflow {metadata.workflow_id[:8]}",
        )

        dossier.regulatory_context = {
            "portfolio_decision": port.get("portfolio_decision", ""),
            "safety_risk": port.get("safety_risk", 0),
            "evidence_count": len(self._collect_all_evidence(sci)),
            "mechanism_count": len(sci.get("mechanism_dossiers", [])),
        }

        dossier.sections.append({
            "heading": "Regulatory Considerations",
            "content": (
                "This report is generated from Synthera governed artifacts and does not "
                "constitute regulatory advice. All computational findings must be validated "
                "through appropriate regulatory channels. Evidence quality, strength, and "
                "completeness should be independently assessed."
            ),
        })

        return dossier

    def build_review_committee(self, state: dict[str, Any],
                                metadata: ReportMetadata) -> DossierContent:
        """Build a review committee report."""
        sci = state.get("scientific_state", {})
        port = state.get("portfolio_state", {})

        dossier = DossierContent(
            report_id=metadata.report_id,
            report_type=ReportType.REVIEW_COMMITTEE,
            title=f"Review Committee Report — Workflow {metadata.workflow_id[:8]}",
        )

        # Decision summary
        dossier.sections.append({
            "heading": "Decision Summary",
            "content": f"Portfolio Decision: {port.get('portfolio_decision', 'N/A')}",
        })

        # Evidence summary
        all_evidence = self._collect_all_evidence(sci)
        dossier.evidence_items = sorted(
            all_evidence, key=lambda e: e.get("confidence", 0), reverse=True
        )[:10]

        # Contradictions and negative evidence
        dossier.contradictions = sci.get("contradictions", [])
        dossier.negative_evidence = sci.get("negative_evidence", [])

        # Review history
        dossier.review_history = sci.get("reports", [])
        dossier.confidence_assessment = self._confidence_summary(sci, port)

        return dossier

    def build_audit_appendix(self, state: dict[str, Any],
                              metadata: ReportMetadata) -> DossierContent:
        """Build an audit appendix with full provenance and audit trail."""
        audit = state.get("audit_state", {})
        ctrl = state.get("control_state", {})

        dossier = DossierContent(
            report_id=metadata.report_id,
            report_type=ReportType.AUDIT_APPENDIX,
            title=f"Audit Appendix — Workflow {metadata.workflow_id[:8]}",
        )

        # Full audit trail
        events = audit.get("events", [])
        dossier.sections.append({
            "heading": f"Audit Trail ({len(events)} events)",
            "content": json.dumps(events[-50:], indent=2, default=str),
        })

        # Model and engine versions
        dossier.sections.append({
            "heading": "Model & Engine Versions",
            "content": json.dumps({
                "model_versions": audit.get("model_versions", {}),
                "engine_versions": audit.get("engine_versions", {}),
                "dataset_versions": audit.get("dataset_versions", {}),
                "policy_versions": audit.get("policy_versions", {}),
            }, indent=2),
        })

        # Provenance chain
        dossier.provenance_chain = list(audit.get("artifact_hashes", []))

        # Also collect any dict-type artifact hashes
        for h in audit.get("artifact_hashes", []):
            if isinstance(h, dict) and h.get("artifact_hash"):
                dossier.provenance_chain.append(h["artifact_hash"])
        dossier.sections.append({
            "heading": "Provenance Chain",
            "content": json.dumps(dossier.provenance_chain, indent=2),
        })

        # Input hashes
        input_hashes = audit.get("input_hashes", [])
        dossier.sections.append({
            "heading": f"Input Hashes ({len(input_hashes)})",
            "content": json.dumps(input_hashes, indent=2),
        })

        # Gate results
        gate_results = ctrl.get("gate_results", {})
        dossier.sections.append({
            "heading": "Quality Gate Results",
            "content": json.dumps(gate_results, indent=2),
        })

        # Human actions
        human_actions = audit.get("human_actions", [])
        dossier.sections.append({
            "heading": f"Human Review Actions ({len(human_actions)})",
            "content": json.dumps(human_actions, indent=2, default=str),
        })

        # Stop conditions / hold reasons
        stop = ctrl.get("stop_conditions", [])
        holds = ctrl.get("hold_reasons", [])
        if stop or holds:
            dossier.sections.append({
                "heading": "Stop Conditions & Holds",
                "content": json.dumps({
                    "stop_conditions": stop,
                    "hold_reasons": holds,
                }, indent=2),
            })

        # Governance statement
        dossier.sections.append({
            "heading": "Governance Statement",
            "content": (
                "This audit appendix is automatically generated from the Synthera "
                "append-only audit trail. Every workflow transition, gate evaluation, "
                "and human action is recorded with tamper-evident hashes. The provenance "
                "chain is preserved in its entirety."
            ),
        })

        return dossier

    # ── Helper Methods ──

    def _collect_all_evidence(self, sci: dict[str, Any]) -> list[dict]:
        """Collect all evidence from all scientific domains."""
        evidence = []
        for domain in [
            "literature_evidence",
            "traditional_evidence",
            "natural_product_evidence",
            "rwe_evidence",
            "serendipity_signals",
        ]:
            items = sci.get(domain, [])
            for item in items:
                if isinstance(item, dict):
                    evidence.append(item)
        return evidence

    def _summarize_evidence_domain(self, items: list[dict],
                                    domain_name: str) -> str:
        """Produce a summary of evidence from a domain."""
        if not items:
            return f"No {domain_name} evidence available."
        high = sum(1 for i in items if i.get("confidence", 0) >= 0.7)
        medium = sum(1 for i in items if 0.4 <= i.get("confidence", 0) < 0.7)
        low = sum(1 for i in items if i.get("confidence", 0) < 0.4)
        return (
            f"Total {domain_name} items: {len(items)}. "
            f"High confidence: {high}, Medium: {medium}, Low: {low}. "
            f"All evidence preserved including negative and contradictory findings."
        )

    def _evidence_inventory(self, items: list[dict]) -> str:
        """Create an evidence inventory with counts by domain and confidence."""
        by_domain: dict[str, int] = {}
        for item in items:
            domain = item.get("source_type", item.get("evidence_type", "Unknown"))
            by_domain[domain] = by_domain.get(domain, 0) + 1
        return "\n".join(f"  {domain}: {count}" for domain, count in sorted(by_domain.items()))

    def _extract_key_findings(self, sci: dict[str, Any]) -> str:
        """Extract key findings from scientific state."""
        findings = []
        literature = sci.get("literature_evidence", [])
        if literature:
            top = sorted(literature, key=lambda e: e.get("confidence", 0), reverse=True)[:3]
            findings.append(f"Top literature evidence items ({len(top)} of {len(literature)}) support the hypothesis.")

        mechanisms = sci.get("mechanism_dossiers", [])
        if mechanisms:
            findings.append(f"{len(mechanisms)} mechanism dossiers identified linking drug to disease pathways.")

        rwe = sci.get("rwe_evidence", [])
        if rwe:
            findings.append(f"{len(rwe)} real-world evidence signals detected.")

        serendipity = sci.get("serendipity_signals", [])
        if serendipity:
            findings.append(f"{len(serendipity)} serendipity signals identified from diverse sources.")

        contradictions = sci.get("contradictions", [])
        if contradictions:
            findings.append(f"{len(contradictions)} contradictions preserved.")

        neg = sci.get("negative_evidence", [])
        if neg:
            findings.append(f"{len(neg)} negative evidence items preserved per governance requirements.")

        return "\n".join(f"  - {f}" for f in findings) if findings else "No key findings extracted."

    def _format_portfolio(self, port: dict[str, Any]) -> str:
        """Format portfolio assessment."""
        return json.dumps({
            "priority": port.get("priority", "N/A"),
            "scientific_value": port.get("scientific_value", 0),
            "feasibility": port.get("feasibility", 0),
            "safety_risk": port.get("safety_risk", 0),
            "commercial_relevance": port.get("commercial_relevance", 0),
            "strategic_fit": port.get("strategic_fit", "N/A"),
            "portfolio_decision": port.get("portfolio_decision", "N/A"),
        }, indent=2)

    def _format_rankings(self, rankings: list[dict]) -> str:
        """Format candidate rankings."""
        lines = []
        for i, r in enumerate(sorted(rankings, key=lambda x: x.get("score", 0), reverse=True)[:10], 1):
            lines.append(f"  {i}. {r.get('candidate_id', 'Unknown')} — Score: {r.get('score', 0):.3f}")
        return "\n".join(lines) if lines else "No rankings available."

    def _confidence_summary(self, sci: dict[str, Any],
                            port: dict[str, Any]) -> dict:
        """Build a confidence assessment summary."""
        all_evidence = self._collect_all_evidence(sci)
        confidences = [e.get("confidence", 0) for e in all_evidence if isinstance(e.get("confidence"), (int, float))]

        return {
            "total_evidence_items": len(all_evidence),
            "mean_confidence": round(sum(confidences) / len(confidences), 3) if confidences else 0,
            "max_confidence": round(max(confidences), 3) if confidences else 0,
            "min_confidence": round(min(confidences), 3) if confidences else 0,
            "high_confidence_count": sum(1 for c in confidences if c >= 0.7),
            "medium_confidence_count": sum(1 for c in confidences if 0.4 <= c < 0.7),
            "low_confidence_count": sum(1 for c in confidences if c < 0.4),
            "contradictions_count": len(sci.get("contradictions", [])),
            "negative_evidence_count": len(sci.get("negative_evidence", [])),
            "portfolio_score": port.get("scientific_value", 0),
        }

    def _mechanism_summary(self, mechanisms: list[dict]) -> str:
        """Summarize mechanism dossiers."""
        if not mechanisms:
            return "No mechanism analyses available."
        targets = set()
        pathways = set()
        for m in mechanisms:
            targets.update(m.get("targets", []))
            pathways.update(m.get("pathways", []))
        return (
            f"{len(mechanisms)} mechanism dossiers. "
            f"Targets: {', '.join(sorted(targets)) if targets else 'None identified'}. "
            f"Pathways: {', '.join(sorted(pathways)) if pathways else 'None identified'}."
        )

    def _build_executive_text(self, sci: dict[str, Any],
                               port: dict[str, Any],
                               ctrl: dict[str, Any]) -> str:
        """Build the executive summary text block."""
        all_evidence = self._collect_all_evidence(sci)
        mech = sci.get("mechanism_dossiers", [])
        contradictions = sci.get("contradictions", [])
        neg = sci.get("negative_evidence", [])

        lines = [
            "EXECUTIVE SUMMARY",
            "==================",
            "",
            f"Workflow ID: {ctrl.get('workflow_id', 'N/A')}",
            f"Stage: {ctrl.get('stage', 'N/A')}",
            f"Generated: {datetime.now(timezone.utc).isoformat()}",
            "",
            "EVIDENCE OVERVIEW",
            "----------------",
            f"Total Evidence Items: {len(all_evidence)}",
            f"Mechanism Dossiers: {len(mech)}",
            f"Contradictions Preserved: {len(contradictions)}",
            f"Negative Evidence Preserved: {len(neg)}",
            "",
            "PORTFOLIO ASSESSMENT",
            "-------------------",
            f"Priority: {port.get('priority', 'N/A')}",
            f"Scientific Value: {port.get('scientific_value', 0):.2f}",
            f"Feasibility: {port.get('feasibility', 0):.2f}",
            f"Safety Risk: {port.get('safety_risk', 0):.2f}",
            f"Portfolio Decision: {port.get('portfolio_decision', 'N/A')}",
            "",
            "GOVERNANCE",
            "----------",
            "This report is automatically generated from governed Synthera artifacts.",
            "All confidence scores are computational estimates — not clinical validations.",
            "Human review is mandatory before any publication or decision.",
            "Contradictions and negative evidence are preserved in this dossier.",
        ]
        return "\n".join(lines)
