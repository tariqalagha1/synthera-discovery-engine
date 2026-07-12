"""ROI Calculator — quantified value demonstration engine.

Calculates prospective and actual ROI for Synthera customers using
industry benchmark data, customer-specific inputs, and evidence-based
savings projections. Produces board-ready ROI reports.

No architecture redesign. No schema modifications. No control plane changes.
"""

from __future__ import annotations
from datetime import datetime, timezone

from .commercial_types import ROICalculation, PricingTier


# ── Industry Benchmarks ──

INDUSTRY_BENCHMARKS = {
    "Pharmaceutical": {
        "avg_discovery_cycle_months": 60.0,
        "avg_cost_per_candidate_usd": 2500000.0,
        "r_and_d_pct_of_revenue": 18.0,
        "avg_candidates_per_year": 15,
    },
    "Biotechnology": {
        "avg_discovery_cycle_months": 36.0,
        "avg_cost_per_candidate_usd": 1200000.0,
        "r_and_d_pct_of_revenue": 40.0,
        "avg_candidates_per_year": 8,
    },
    "Academic_Medical_Center": {
        "avg_discovery_cycle_months": 24.0,
        "avg_cost_per_candidate_usd": 350000.0,
        "r_and_d_pct_of_revenue": 25.0,
        "avg_candidates_per_year": 25,
    },
    "CRO": {
        "avg_discovery_cycle_months": 12.0,
        "avg_cost_per_candidate_usd": 200000.0,
        "r_and_d_pct_of_revenue": 60.0,
        "avg_candidates_per_year": 50,
    },
}

PRICING = {
    PricingTier.TRIAL: {"annual_cost_usd": 0, "workflow_units": 500, "users": 3},
    PricingTier.ACADEMIC: {"annual_cost_usd": 2500, "workflow_units": 5000, "users": 10},
    PricingTier.PROFESSIONAL: {"annual_cost_usd": 50000, "workflow_units": 10000, "users": 25},
    PricingTier.ENTERPRISE: {"annual_cost_usd": 200000, "workflow_units": 50000, "users": 100},
}

SYNTHERA_EFFICIENCY_GAINS = {
    "drug_repurposing": {
        "time_reduction_pct": 70.0,
        "cost_reduction_pct": 65.0,
        "throughput_increase_pct": 300.0,
    },
    "mechanism_discovery": {
        "time_reduction_pct": 60.0,
        "cost_reduction_pct": 50.0,
        "throughput_increase_pct": 200.0,
    },
    "portfolio_prioritization": {
        "time_reduction_pct": 80.0,
        "cost_reduction_pct": 55.0,
        "throughput_increase_pct": 400.0,
    },
    "evidence_synthesis": {
        "time_reduction_pct": 75.0,
        "cost_reduction_pct": 60.0,
        "throughput_increase_pct": 250.0,
    },
    "regulatory_strategy": {
        "time_reduction_pct": 50.0,
        "cost_reduction_pct": 40.0,
        "throughput_increase_pct": 150.0,
    },
    "competitive_intelligence": {
        "time_reduction_pct": 65.0,
        "cost_reduction_pct": 45.0,
        "throughput_increase_pct": 200.0,
    },
}


class ROICalculator:
    """ROI quantification engine for Synthera prospects and customers.

    Calculates: cost savings, time-to-market acceleration,
    revenue impact, NPV, and payback period. Uses industry benchmarks
    and customer-specific inputs.
    """

    def __init__(self):
        self._calculations: list[ROICalculation] = []

    # ── ROI Calculation ──

    def calculate_roi(
        self,
        organization_name: str,
        industry: str = "Pharmaceutical",
        annual_r_and_d_spend_usd: float | None = None,
        avg_discovery_cycle_months: float | None = None,
        avg_cost_per_candidate_usd: float | None = None,
        candidates_per_year: int | None = None,
        use_case: str = "drug_repurposing",
        pricing_tier: PricingTier = PricingTier.PROFESSIONAL,
        annual_revenue_usd: float = 0.0,
        discount_rate: float = 0.10,
    ) -> ROICalculation:
        """Calculate prospective ROI for a customer.

        Uses industry benchmarks as defaults when customer data isn't available.

        Args:
            organization_name: Customer organization name
            industry: Industry vertical
            annual_r_and_d_spend_usd: Annual R&D spend (or use benchmark)
            avg_discovery_cycle_months: Average discovery cycle length
            avg_cost_per_candidate_usd: Average cost per drug candidate
            candidates_per_year: Candidates evaluated per year
            use_case: Primary Synthera use case
            pricing_tier: Target pricing tier
            annual_revenue_usd: Annual revenue (for revenue acceleration calc)
            discount_rate: Discount rate for NPV calculation

        Returns:
            ROICalculation with full financial projections
        """
        benchmarks = INDUSTRY_BENCHMARKS.get(industry, INDUSTRY_BENCHMARKS["Pharmaceutical"])
        gains = SYNTHERA_EFFICIENCY_GAINS.get(use_case, SYNTHERA_EFFICIENCY_GAINS["drug_repurposing"])
        pricing = PRICING.get(pricing_tier, PRICING[PricingTier.PROFESSIONAL])

        # Use provided values or benchmarks
        r_and_d = annual_r_and_d_spend_usd or 50000000.0
        cycle_months = avg_discovery_cycle_months or benchmarks["avg_discovery_cycle_months"]
        cost_per_candidate = avg_cost_per_candidate_usd or benchmarks["avg_cost_per_candidate_usd"]
        n_candidates = candidates_per_year or benchmarks["avg_candidates_per_year"]
        annual_sub = pricing["annual_cost_usd"]

        # Efficiency calculations
        time_reduction_months = cycle_months * (gains["time_reduction_pct"] / 100.0)
        cost_reduction_per_candidate = cost_per_candidate * (gains["cost_reduction_pct"] / 100.0)

        # Annual savings
        time_value_per_month = r_and_d / 12.0
        time_savings_usd = time_value_per_month * time_reduction_months
        cost_savings_usd = cost_reduction_per_candidate * n_candidates

        total_cost_savings = time_savings_usd + cost_savings_usd

        # Revenue acceleration
        # Faster time to market = earlier revenue
        revenue_per_month = annual_revenue_usd / 12.0 if annual_revenue_usd > 0 else r_and_d * 0.15 / 12.0
        revenue_acceleration = revenue_per_month * time_reduction_months

        # Net benefit
        net_annual = total_cost_savings + revenue_acceleration - annual_sub

        # ROI multiple
        roi_multiple = (total_cost_savings + revenue_acceleration) / annual_sub if annual_sub > 0 else float("inf")

        # Payback period (months)
        monthly_benefit = (total_cost_savings + revenue_acceleration) / 12.0
        if annual_sub > 0 and monthly_benefit > 0:
            payback_months = annual_sub / monthly_benefit
        else:
            payback_months = 0.0

        # 5-year NPV
        five_year_npv = 0.0
        for year in range(1, 6):
            five_year_npv += (total_cost_savings + revenue_acceleration - annual_sub) / (
                (1.0 + discount_rate) ** year
            )

        calc = ROICalculation(
            organization_name=organization_name,
            annual_r_and_d_spend_usd=r_and_d,
            avg_discovery_cycle_months=cycle_months,
            avg_cost_per_candidate_usd=cost_per_candidate,
            candidates_per_year=n_candidates,
            expected_efficiency_gain_pct=gains["time_reduction_pct"],
            expected_time_reduction_months=time_reduction_months,
            expected_cost_savings_usd=total_cost_savings,
            expected_revenue_acceleration_usd=revenue_acceleration,
            annual_subscription_cost_usd=annual_sub,
            net_annual_benefit_usd=net_annual,
            roi_multiple=roi_multiple if roi_multiple != float("inf") else 999.0,
            payback_months=payback_months,
            five_year_npv_usd=five_year_npv,
        )

        self._calculations.append(calc)
        return calc

    def calculate_actual_roi(
        self,
        organization_name: str,
        pre_synthera_cycle_months: float,
        post_synthera_cycle_months: float,
        pre_synthera_cost_per_candidate: float,
        post_synthera_cost_per_candidate: float,
        candidates_analyzed: int,
        annual_sub_cost: float,
    ) -> ROICalculation:
        """Calculate actual ROI from real usage data (post-pilot).

        Uses measured before/after metrics rather than projections.
        """
        time_saved = pre_synthera_cycle_months - post_synthera_cycle_months
        cost_saved = pre_synthera_cost_per_candidate - post_synthera_cost_per_candidate

        time_value_per_month = post_synthera_cost_per_candidate * candidates_analyzed / pre_synthera_cycle_months
        time_savings_usd = time_value_per_month * time_saved if time_saved > 0 else 0
        cost_savings_usd = cost_saved * candidates_analyzed if cost_saved > 0 else 0

        total_savings = time_savings_usd + cost_savings_usd
        net_benefit = total_savings - annual_sub_cost
        roi = total_savings / annual_sub_cost if annual_sub_cost > 0 else 999.0

        calc = ROICalculation(
            organization_name=organization_name,
            avg_discovery_cycle_months=pre_synthera_cycle_months,
            avg_cost_per_candidate_usd=pre_synthera_cost_per_candidate,
            candidates_per_year=candidates_analyzed,
            expected_time_reduction_months=time_saved,
            expected_cost_savings_usd=total_savings,
            annual_subscription_cost_usd=annual_sub_cost,
            net_annual_benefit_usd=net_benefit,
            roi_multiple=roi if roi != float("inf") else 999.0,
            payback_months=(annual_sub_cost / (total_savings / 12.0)) if total_savings > 0 else 0.0,
            five_year_npv_usd=net_benefit * 5.0 * 0.75,  # Simplified NPV
        )

        self._calculations.append(calc)
        return calc

    # ── ROI Reports ──

    def generate_roi_report(self, calc_id: str) -> dict:
        """Generate a board-ready ROI report."""
        for calc in self._calculations:
            if calc.calc_id == calc_id:
                return {
                    "report_type": "ROI_ANALYSIS",
                    "organization": calc.organization_name,
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "summary": {
                        "annual_net_benefit": f"${calc.net_annual_benefit_usd:,.0f}",
                        "roi_multiple": f"{calc.roi_multiple:.1f}x",
                        "payback_period": f"{calc.payback_months:.1f} months",
                        "five_year_npv": f"${calc.five_year_npv_usd:,.0f}",
                        "time_saved": f"{calc.expected_time_reduction_months:.1f} months per cycle",
                    },
                    "detail": calc.to_dict(),
                }
        raise KeyError(f"ROI calculation '{calc_id}' not found")

    def generate_executive_roi_slide(self, calc_id: str) -> str:
        """Generate an executive-ready ROI summary slide (markdown)."""
        for calc in self._calculations:
            if calc.calc_id == calc_id:
                return f"""# Synthera ROI: {calc.organization_name}

## Financial Impact

| Metric | Value |
|--------|-------|
| Annual R&D Spend | ${calc.annual_r_and_d_spend_usd:,.0f} |
| Annual Synthera Cost | ${calc.annual_subscription_cost_usd:,.0f} |
| Annual Savings | ${calc.expected_cost_savings_usd:,.0f} |
| Revenue Acceleration | ${calc.expected_revenue_acceleration_usd:,.0f} |
| **Net Annual Benefit** | **${calc.net_annual_benefit_usd:,.0f}** |

## Returns

| Metric | Value |
|--------|-------|
| ROI Multiple | **{calc.roi_multiple:.1f}x** |
| Payback Period | {calc.payback_months:.1f} months |
| 5-Year NPV | ${calc.five_year_npv_usd:,.0f} |
| Time Saved | {calc.expected_time_reduction_months:.1f} months/cycle |

*Analysis based on {calc.organization_name}'s {calc.candidates_per_year} candidates/year across a {calc.avg_discovery_cycle_months:.0f}-month average discovery cycle.*
"""
        raise KeyError(f"ROI calculation '{calc_id}' not found")

    def comparison_roi(
        self,
        organization_name: str,
        annual_r_and_d: float = 50000000.0,
    ) -> list[ROICalculation]:
        """Generate ROI comparisons across all pricing tiers."""
        calcs: list[ROICalculation] = []
        for tier in PricingTier:
            calc = self.calculate_roi(
                organization_name=organization_name,
                annual_r_and_d_spend_usd=annual_r_and_d,
                pricing_tier=tier,
            )
            calcs.append(calc)
        return calcs

    # ── History ──

    def get_calculations(self) -> list[dict]:
        return [c.to_dict() for c in self._calculations]

    @staticmethod
    def get_industry_benchmarks() -> dict:
        """Get all industry benchmarks for reference."""
        return {
            industry: {
                "avg_discovery_cycle_months": b["avg_discovery_cycle_months"],
                "avg_cost_per_candidate": f"${b['avg_cost_per_candidate_usd']:,.0f}",
                "avg_candidates_per_year": b["avg_candidates_per_year"],
            }
            for industry, b in INDUSTRY_BENCHMARKS.items()
        }

    @staticmethod
    def get_efficiency_gains(use_case: str) -> dict:
        """Get expected efficiency gains for a use case."""
        return SYNTHERA_EFFICIENCY_GAINS.get(
            use_case, SYNTHERA_EFFICIENCY_GAINS["drug_repurposing"]
        )

    @staticmethod
    def get_pricing() -> dict:
        """Get all pricing tier details."""
        return {
            tier.value: {
                "annual_cost_usd": p["annual_cost_usd"],
                "workflow_units": p["workflow_units"],
                "users": p["users"],
                "cost_per_unit_usd": round(p["annual_cost_usd"] / p["workflow_units"], 2) if p["workflow_units"] > 0 else 0,
            }
            for tier, p in PRICING.items()
        }
