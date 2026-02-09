"""
AXIOM Urban V3.0 - Cost Estimation Aggregator

Combines material, labor, and overhead costs into total project estimates.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from app.application.services.cost.inflation import InflationAdjuster
from app.application.services.cost.material import MaterialCalculator, MaterialEstimate
from app.application.services.cost.labor import LaborCalculator, LaborEstimate

logger = logging.getLogger(__name__)


@dataclass
class CostBreakdown:
    """Breakdown of a cost component."""
    category: str
    description: str
    material_cost: float = 0.0
    labor_cost: float = 0.0
    subtotal: float = 0.0
    percentage: float = 0.0
    

@dataclass
class CostEstimate:
    """Complete cost estimate for a project."""
    # Project identification
    job_id: Optional[str] = None
    junction_id: Optional[str] = None
    design_type: str = ""
    
    # Location
    state_code: str = "MH"
    state_name: str = "Maharashtra"
    city_name: str = ""
    city_tier: int = 2
    
    # Cost components
    material_total: float = 0.0
    labor_total: float = 0.0
    subtotal: float = 0.0
    overhead_amount: float = 0.0
    overhead_percentage: float = 15.0
    contingency_amount: float = 0.0
    contingency_percentage: float = 5.0
    grand_total: float = 0.0
    
    # Breakdown
    breakdown: list[CostBreakdown] = field(default_factory=list)
    
    # Metadata
    dsr_source: str = ""
    dsr_year: int = 2024
    estimate_date: str = ""
    inflation_adjusted: bool = True
    target_year: int = 2026
    confidence_level: str = "Medium"
    confidence_note: str = ""
    
    # Material and labor estimates
    material_estimate: Optional[MaterialEstimate] = None
    labor_estimate: Optional[LaborEstimate] = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "job_id": self.job_id,
            "junction_id": self.junction_id,
            "design_type": self.design_type,
            "location": {
                "state_code": self.state_code,
                "state_name": self.state_name,
                "city_name": self.city_name,
                "city_tier": self.city_tier,
            },
            "costs": {
                "material": self.material_total,
                "labor": self.labor_total,
                "subtotal": self.subtotal,
                "overhead": {
                    "percentage": self.overhead_percentage,
                    "amount": self.overhead_amount,
                },
                "contingency": {
                    "percentage": self.contingency_percentage,
                    "amount": self.contingency_amount,
                },
                "grand_total": self.grand_total,
            },
            "breakdown": [
                {
                    "category": b.category,
                    "description": b.description,
                    "material": b.material_cost,
                    "labor": b.labor_cost,
                    "subtotal": b.subtotal,
                    "percentage": b.percentage,
                }
                for b in self.breakdown
            ],
            "metadata": {
                "dsr_source": self.dsr_source,
                "dsr_year": self.dsr_year,
                "estimate_date": self.estimate_date,
                "inflation_adjusted": self.inflation_adjusted,
                "target_year": self.target_year,
                "confidence_level": self.confidence_level,
                "confidence_note": self.confidence_note,
            },
        }
    
    def to_summary_text(self) -> str:
        """Generate summary text for reports."""
        lines = [
            f"**Cost Estimate Summary**\n",
            f"- Design Type: {self.design_type}",
            f"- Location: {self.city_name}, {self.state_name}",
            f"- Estimate Date: {self.estimate_date}\n",
            f"**Cost Breakdown (₹)**",
            f"- Material: ₹{self.material_total:,.0f}",
            f"- Labor: ₹{self.labor_total:,.0f}",
            f"- Subtotal: ₹{self.subtotal:,.0f}",
            f"- Overhead ({self.overhead_percentage:.0f}%): ₹{self.overhead_amount:,.0f}",
            f"- Contingency ({self.contingency_percentage:.0f}%): ₹{self.contingency_amount:,.0f}",
            f"\n**Grand Total: ₹{self.grand_total:,.0f}**",
            f"\n*{self.confidence_note}*",
        ]
        return "\n".join(lines)


class CostEstimator:
    """
    Main cost estimation service.
    
    Aggregates material and labor costs with overhead and contingency.
    """
    
    # Default overhead and contingency percentages
    DEFAULT_OVERHEAD = 15.0  # Contractor overhead + profit
    DEFAULT_CONTINGENCY = 5.0  # Unforeseen works
    
    def __init__(
        self,
        material_calc: Optional[MaterialCalculator] = None,
        labor_calc: Optional[LaborCalculator] = None,
        inflation_adj: Optional[InflationAdjuster] = None,
        overhead_pct: float = DEFAULT_OVERHEAD,
        contingency_pct: float = DEFAULT_CONTINGENCY,
    ):
        """
        Initialize the cost estimator.
        
        Args:
            material_calc: Material cost calculator
            labor_calc: Labor cost calculator
            inflation_adj: Inflation adjuster
            overhead_pct: Overhead percentage
            contingency_pct: Contingency percentage
        """
        self.inflation = inflation_adj or InflationAdjuster()
        self.material = material_calc or MaterialCalculator(inflation_adjuster=self.inflation)
        self.labor = labor_calc or LaborCalculator(inflation_adjuster=self.inflation)
        self.overhead_pct = overhead_pct
        self.contingency_pct = contingency_pct
        
    def estimate_junction_redesign(
        self,
        design_type: str,
        area_sqm: float,
        num_approaches: int = 4,
        state_code: str = "MH",
        city_name: str = "",
        city_tier: int = 2,
        include_signals: bool = True,
        include_markings: bool = True,
        job_id: Optional[str] = None,
        junction_id: Optional[str] = None,
    ) -> CostEstimate:
        """
        Estimate costs for a junction redesign project.
        
        Args:
            design_type: Type of junction (DDI, Turbo, Signal, etc.)
            area_sqm: Junction area in square meters
            num_approaches: Number of approaches
            state_code: State code for pricing
            city_name: City name for tier determination
            city_tier: City tier if known
            include_signals: Include signalization costs
            include_markings: Include marking costs
            job_id: Analysis job ID
            junction_id: Junction identifier
            
        Returns:
            CostEstimate with full breakdown
        """
        # Determine city tier if city name provided
        if city_name and city_tier == 2:
            city_tier = self.labor.get_tier_for_city(city_name)
        
        # Get state info
        state_info = self.material.get_state_info(state_code)
        
        # Create estimate
        estimate = CostEstimate(
            job_id=job_id,
            junction_id=junction_id,
            design_type=design_type,
            state_code=state_code,
            state_name=state_info.get("name", "Unknown"),
            city_name=city_name,
            city_tier=city_tier,
            dsr_source=state_info.get("source", ""),
            dsr_year=state_info.get("dsr_year", 2024),
            estimate_date=datetime.now().strftime("%Y-%m-%d"),
            overhead_percentage=self.overhead_pct,
            contingency_percentage=self.contingency_pct,
        )
        
        # Determine pavement type based on design
        pavement_type = "rigid" if design_type in ["DDI", "Turbo Roundabout"] else "flexible"
        
        # Calculate pavement costs
        pavement_mat = self.material.estimate_pavement(area_sqm, pavement_type, state_code)
        pavement_lab = self.labor.estimate_pavement_labor(area_sqm, pavement_type, state_code, city_tier)
        
        estimate.breakdown.append(CostBreakdown(
            category="Pavement",
            description=f"{pavement_type.title()} pavement ({area_sqm:.0f} sqm)",
            material_cost=pavement_mat.adjusted_total,
            labor_cost=pavement_lab.total_cost,
            subtotal=pavement_mat.adjusted_total + pavement_lab.total_cost,
        ))
        
        # Calculate structure costs
        structure_mat = self.material.estimate_junction_structures(
            num_islands=1,
            median_length_m=area_sqm ** 0.5,  # Estimate median length from area
            kerb_length_m=area_sqm ** 0.5 * 4,  # Perimeter estimate
            num_bollards=num_approaches * 2,
            state_code=state_code,
        )
        structure_lab = self.labor.estimate_structure_labor(
            kerb_length_m=area_sqm ** 0.5 * 4,
            median_length_m=area_sqm ** 0.5,
            num_islands=1,
            num_lights=num_approaches,
            num_signs=num_approaches * 2,
            state_code=state_code,
            city_tier=city_tier,
        )
        
        estimate.breakdown.append(CostBreakdown(
            category="Structures",
            description="Islands, medians, kerbs, lighting, signs",
            material_cost=structure_mat.adjusted_total,
            labor_cost=structure_lab.total_cost,
            subtotal=structure_mat.adjusted_total + structure_lab.total_cost,
        ))
        
        # Calculate signalization costs if included
        if include_signals:
            signal_mat = self.material.estimate_signalization(
                num_approaches=num_approaches,
                controller_phases=8 if design_type == "DDI" else 4,
                state_code=state_code,
                include_countdown=True,
                include_loops=design_type in ["DDI", "Signal"],
            )
            signal_lab = self.labor.estimate_signal_labor(
                num_signals=num_approaches * 3,  # Vehicle + pedestrian
                num_controllers=1,
                cable_length_m=num_approaches * 50,
                state_code=state_code,
                city_tier=city_tier,
            )
            
            estimate.breakdown.append(CostBreakdown(
                category="Signalization",
                description=f"{num_approaches}-approach traffic signals",
                material_cost=signal_mat.adjusted_total,
                labor_cost=signal_lab.total_cost,
                subtotal=signal_mat.adjusted_total + signal_lab.total_cost,
            ))
        
        # Calculate marking costs if included
        if include_markings:
            lane_km = (area_sqm ** 0.5) * num_approaches / 1000
            marking_mat = self.material.estimate_markings(
                lane_km=lane_km,
                num_zebras=num_approaches,
                num_arrows=num_approaches * 2,
                state_code=state_code,
                use_thermoplastic=True,
            )
            marking_sqm = sum(item.quantity for item in marking_mat.items if item.unit == "sqm")
            marking_lab = self.labor.estimate_marking_labor(
                marking_sqm=marking_sqm or 100,
                use_thermoplastic=True,
                state_code=state_code,
                city_tier=city_tier,
            )
            
            estimate.breakdown.append(CostBreakdown(
                category="Road Markings",
                description="Thermoplastic markings, zebras, arrows",
                material_cost=marking_mat.adjusted_total,
                labor_cost=marking_lab.total_cost,
                subtotal=marking_mat.adjusted_total + marking_lab.total_cost,
            ))
        
        # Calculate totals
        estimate.material_total = sum(b.material_cost for b in estimate.breakdown)
        estimate.labor_total = sum(b.labor_cost for b in estimate.breakdown)
        estimate.subtotal = estimate.material_total + estimate.labor_total
        
        # Calculate percentages
        for breakdown in estimate.breakdown:
            breakdown.percentage = (breakdown.subtotal / estimate.subtotal * 100) if estimate.subtotal > 0 else 0
        
        # Add overhead and contingency
        estimate.overhead_amount = estimate.subtotal * (self.overhead_pct / 100)
        estimate.contingency_amount = estimate.subtotal * (self.contingency_pct / 100)
        estimate.grand_total = estimate.subtotal + estimate.overhead_amount + estimate.contingency_amount
        
        # Set confidence
        estimate.confidence_level = self._determine_confidence(design_type, area_sqm)
        estimate.confidence_note = self._generate_confidence_note(estimate)
        
        logger.info(
            f"Cost estimate generated: {design_type} at {city_name}, {state_code} "
            f"= ₹{estimate.grand_total:,.0f}"
        )
        
        return estimate
    
    def estimate_from_design_specs(
        self,
        specs: dict[str, Any],
        state_code: str = "MH",
        city_name: str = "",
    ) -> CostEstimate:
        """
        Estimate costs from design specifications dictionary.
        
        Args:
            specs: Design specifications
            state_code: State code
            city_name: City name
            
        Returns:
            CostEstimate
        """
        return self.estimate_junction_redesign(
            design_type=specs.get("design_type", "Signal"),
            area_sqm=specs.get("area_sqm", 1000),
            num_approaches=specs.get("approaches", 4),
            state_code=state_code,
            city_name=city_name,
            include_signals=specs.get("signalized", True),
            include_markings=specs.get("markings", True),
            job_id=specs.get("job_id"),
            junction_id=specs.get("junction_id"),
        )
    
    def _determine_confidence(self, design_type: str, area_sqm: float) -> str:
        """Determine confidence level based on design complexity."""
        # Standard designs have higher confidence
        if design_type in ["Signal", "Roundabout"] and 500 <= area_sqm <= 2000:
            return "High"
        elif design_type in ["DDI", "Turbo Roundabout"]:
            return "Medium"  # Complex designs
        elif area_sqm > 5000:
            return "Low"  # Very large projects need detailed estimates
        return "Medium"
    
    def _generate_confidence_note(self, estimate: CostEstimate) -> str:
        """Generate confidence note for the estimate."""
        if estimate.confidence_level == "High":
            return (
                f"This estimate is based on standard {estimate.design_type} design parameters "
                f"and {estimate.dsr_source}. Actual costs may vary ±10%."
            )
        elif estimate.confidence_level == "Medium":
            return (
                f"This is a preliminary estimate for {estimate.design_type} design. "
                f"Detailed design may reveal additional requirements. Variance ±20% expected."
            )
        else:
            return (
                f"This is a rough order of magnitude estimate. "
                f"A detailed feasibility study is recommended. Variance ±30-50% possible."
            )
    
    def get_methodology_text(self, state_code: str = "MH", city_tier: int = 2) -> str:
        """Get complete methodology text for reports."""
        material_method = self.material.get_methodology_text(state_code)
        labor_method = self.labor.get_methodology_text(state_code, city_tier)
        inflation_method = self.inflation.get_methodology_text()
        
        return (
            f"# Cost Estimation Methodology\n\n"
            f"{material_method}\n\n"
            f"---\n\n"
            f"{labor_method}\n\n"
            f"---\n\n"
            f"{inflation_method}\n\n"
            f"---\n\n"
            f"**Overhead & Contingency**\n\n"
            f"- Contractor Overhead & Profit: {self.overhead_pct:.0f}%\n"
            f"- Contingency for unforeseen works: {self.contingency_pct:.0f}%\n\n"
            f"These percentages are standard for government road works projects "
            f"as per CPWD/PWD guidelines."
        )
