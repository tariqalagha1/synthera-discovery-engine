"""Synthera Commercial Enablement — MISSION-M4.

Customer-ready business layer: demo environments, pilot execution,
ROI calculation, sales enablement, customer success, and commercial
readiness certification.

All Pattern I: no control plane changes, no schema modifications,
no governance modifications.
"""

from .commercial_types import (
    PilotStage, PilotHealth, DemoScenario, PricingTier,
    DemoConfig, DemoSession,
    PilotCustomer, PilotChecklist,
    ROICalculation,
    BattleCard, SalesFAQ,
    CustomerHealthScore, QBRTemplate,
    CommercialReadinessCertification,
)
from .demo_builder import DemoBuilder
from .pilot_kit import PilotKit
from .roi_calculator import ROICalculator
from .sales_enablement import SalesEnablement
from .customer_success import CustomerSuccess
from .commercial_service import CommercialService

__all__ = [
    # Types
    "PilotStage", "PilotHealth", "DemoScenario", "PricingTier",
    "DemoConfig", "DemoSession",
    "PilotCustomer", "PilotChecklist",
    "ROICalculation",
    "BattleCard", "SalesFAQ",
    "CustomerHealthScore", "QBRTemplate",
    "CommercialReadinessCertification",
    # Modules
    "DemoBuilder",
    "PilotKit",
    "ROICalculator",
    "SalesEnablement",
    "CustomerSuccess",
    # Service
    "CommercialService",
]
