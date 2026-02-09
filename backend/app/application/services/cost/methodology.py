"""
AXIOM Urban V3.0 - Cost Methodology Documentation Generator

Generates human-readable methodology explanations for cost estimates.
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from app.application.services.cost.estimator import CostEstimate

logger = logging.getLogger(__name__)


@dataclass
class MethodologySection:
    """A section of the methodology document."""
    title: str
    content: str
    order: int = 0


class MethodologyGenerator:
    """
    Generates methodology documentation for cost estimates.
    
    Creates clear, professional explanations of cost calculation
    methods for inclusion in analysis reports.
    """
    
    def __init__(self):
        """Initialize the methodology generator."""
        pass
    
    def generate(self, estimate: CostEstimate) -> str:
        """
        Generate complete methodology document.
        
        Args:
            estimate: The cost estimate to document
            
        Returns:
            Formatted methodology text (Markdown)
        """
        sections = [
            self._overview_section(estimate),
            self._data_sources_section(estimate),
            self._material_cost_section(estimate),
            self._labor_cost_section(estimate),
            self._adjustments_section(estimate),
            self._assumptions_section(estimate),
            self._disclaimer_section(estimate),
        ]
        
        # Sort by order and join
        sections.sort(key=lambda s: s.order)
        text = "\n\n".join([f"## {s.title}\n\n{s.content}" for s in sections])
        
        return f"# Cost Estimation Methodology\n\n{text}"
    
    def generate_summary(self, estimate: CostEstimate) -> str:
        """
        Generate a brief methodology summary for executive sections.
        
        Args:
            estimate: The cost estimate
            
        Returns:
            Brief summary text
        """
        return (
            f"Cost estimates are based on {estimate.dsr_source} (base year: {estimate.dsr_year}), "
            f"adjusted for inflation to {estimate.target_year} using RBI WPI/CPI indices. "
            f"Labor rates reflect {self._tier_name(estimate.city_tier)} city classification. "
            f"Overhead ({estimate.overhead_percentage:.0f}%) and contingency "
            f"({estimate.contingency_percentage:.0f}%) are included per PWD guidelines. "
            f"Confidence level: {estimate.confidence_level}."
        )
    
    def generate_for_report(self, estimate: CostEstimate) -> dict[str, Any]:
        """
        Generate methodology content structured for report templates.
        
        Args:
            estimate: The cost estimate
            
        Returns:
            Dict with sections for template use
        """
        return {
            "title": "Cost Estimation Methodology",
            "summary": self.generate_summary(estimate),
            "dsr_source": estimate.dsr_source,
            "dsr_year": estimate.dsr_year,
            "state_name": estimate.state_name,
            "city_tier": self._tier_name(estimate.city_tier),
            "inflation_adjusted": estimate.inflation_adjusted,
            "target_year": estimate.target_year,
            "overhead_pct": estimate.overhead_percentage,
            "contingency_pct": estimate.contingency_percentage,
            "confidence_level": estimate.confidence_level,
            "confidence_note": estimate.confidence_note,
            "full_text": self.generate(estimate),
        }
    
    def _overview_section(self, estimate: CostEstimate) -> MethodologySection:
        """Generate overview section."""
        content = (
            f"This cost estimate has been prepared for the proposed **{estimate.design_type}** "
            f"junction redesign at **{estimate.city_name}, {estimate.state_name}**.\n\n"
            f"**Estimate Date**: {estimate.estimate_date}\n\n"
            f"**Total Estimated Cost**: ₹{estimate.grand_total:,.0f}\n\n"
            f"The estimate includes:\n"
            f"- Material costs (₹{estimate.material_total:,.0f})\n"
            f"- Labor costs (₹{estimate.labor_total:,.0f})\n"
            f"- Contractor overhead @ {estimate.overhead_percentage:.0f}%\n"
            f"- Contingency @ {estimate.contingency_percentage:.0f}%"
        )
        return MethodologySection("Overview", content, order=1)
    
    def _data_sources_section(self, estimate: CostEstimate) -> MethodologySection:
        """Generate data sources section."""
        content = (
            f"### Primary Rate Source\n\n"
            f"**{estimate.dsr_source}**\n\n"
            f"The District Schedule of Rates (DSR) published by the Public Works Department (PWD) "
            f"of {estimate.state_name} is the primary source for material and labor rates. "
            f"The {estimate.dsr_year} edition has been used as the base.\n\n"
            f"### Secondary Sources\n\n"
            f"- **Inflation Indices**: RBI Wholesale Price Index (WPI) for construction materials, "
            f"Consumer Price Index (CPI) for labor costs.\n"
            f"- **Productivity Norms**: PWD standard productivity factors for road construction.\n"
            f"- **City Classification**: Ministry of Finance tier classification for labor rates."
        )
        return MethodologySection("Data Sources", content, order=2)
    
    def _material_cost_section(self, estimate: CostEstimate) -> MethodologySection:
        """Generate material cost methodology section."""
        breakdown_lines = []
        for b in estimate.breakdown:
            if b.material_cost > 0:
                breakdown_lines.append(
                    f"- **{b.category}**: ₹{b.material_cost:,.0f} ({b.description})"
                )
        
        breakdown_text = "\n".join(breakdown_lines) if breakdown_lines else "- No itemized breakdown available"
        
        content = (
            f"Material costs are calculated using the PWD Schedule of Rates with the following approach:\n\n"
            f"1. **Base Rates**: {estimate.dsr_source} provides unit rates for all construction items.\n\n"
            f"2. **State Multiplier**: A regional adjustment factor is applied to account for "
            f"local cost variations in {estimate.state_name}.\n\n"
            f"3. **Quantity Estimation**: Quantities are derived from the proposed design geometry.\n\n"
            f"### Material Cost Breakdown\n\n{breakdown_text}\n\n"
            f"**Total Material Cost**: ₹{estimate.material_total:,.0f}"
        )
        return MethodologySection("Material Cost Calculation", content, order=3)
    
    def _labor_cost_section(self, estimate: CostEstimate) -> MethodologySection:
        """Generate labor cost methodology section."""
        tier_info = self._tier_description(estimate.city_tier)
        
        breakdown_lines = []
        for b in estimate.breakdown:
            if b.labor_cost > 0:
                breakdown_lines.append(
                    f"- **{b.category}**: ₹{b.labor_cost:,.0f}"
                )
        
        breakdown_text = "\n".join(breakdown_lines) if breakdown_lines else "- No itemized breakdown available"
        
        content = (
            f"Labor costs are calculated using PWD-prescribed productivity norms:\n\n"
            f"### Wage Rates\n\n"
            f"Daily wage rates are based on {estimate.dsr_source} and adjusted for city tier:\n\n"
            f"- **Location**: {estimate.city_name or estimate.state_name}\n"
            f"- **City Tier**: {tier_info}\n\n"
            f"### Productivity Factors\n\n"
            f"Labor requirements are calculated using standard man-day norms for:\n"
            f"- Earthwork operations\n"
            f"- Pavement construction\n"
            f"- Signal installation\n"
            f"- Marking application\n"
            f"- Structure construction\n\n"
            f"### Labor Cost Breakdown\n\n{breakdown_text}\n\n"
            f"**Total Labor Cost**: ₹{estimate.labor_total:,.0f}"
        )
        return MethodologySection("Labor Cost Calculation", content, order=4)
    
    def _adjustments_section(self, estimate: CostEstimate) -> MethodologySection:
        """Generate adjustments section."""
        inflation_note = ""
        if estimate.inflation_adjusted:
            inflation_note = (
                f"### Inflation Adjustment\n\n"
                f"All rates have been adjusted from {estimate.dsr_year} to {estimate.target_year} prices:\n\n"
                f"- **Material costs**: Adjusted using WPI (Wholesale Price Index) for construction materials.\n"
                f"- **Labor costs**: Adjusted using CPI (Consumer Price Index) for industrial workers.\n\n"
            )
        
        content = (
            f"{inflation_note}"
            f"### Overhead & Profit\n\n"
            f"**{estimate.overhead_percentage:.0f}%** is added for contractor overhead and profit, "
            f"which includes:\n"
            f"- Site establishment and supervision\n"
            f"- Equipment mobilization\n"
            f"- Quality control and testing\n"
            f"- Insurance and bonds\n"
            f"- Contractor's profit margin\n\n"
            f"**Overhead Amount**: ₹{estimate.overhead_amount:,.0f}\n\n"
            f"### Contingency\n\n"
            f"**{estimate.contingency_percentage:.0f}%** is included for:\n"
            f"- Unforeseen ground conditions\n"
            f"- Design variations during construction\n"
            f"- Market rate fluctuations\n\n"
            f"**Contingency Amount**: ₹{estimate.contingency_amount:,.0f}"
        )
        return MethodologySection("Cost Adjustments", content, order=5)
    
    def _assumptions_section(self, estimate: CostEstimate) -> MethodologySection:
        """Generate assumptions section."""
        content = (
            f"This estimate is based on the following assumptions:\n\n"
            f"1. **Site Conditions**: Normal ground conditions with no unexpected soil issues.\n"
            f"2. **Access**: Adequate access for construction equipment and material delivery.\n"
            f"3. **Utilities**: Existing utilities can be relocated/protected at standard costs.\n"
            f"4. **Traffic Management**: Standard traffic management arrangements during construction.\n"
            f"5. **Timelines**: Work executed during normal working hours (no premium for night work).\n"
            f"6. **Approvals**: All statutory approvals obtained before commencement.\n"
            f"7. **Design**: Estimates based on preliminary design; detailed design may vary.\n\n"
            f"**Confidence Level**: {estimate.confidence_level}\n\n"
            f"_{estimate.confidence_note}_"
        )
        return MethodologySection("Assumptions", content, order=6)
    
    def _disclaimer_section(self, estimate: CostEstimate) -> MethodologySection:
        """Generate disclaimer section."""
        content = (
            f"> **Disclaimer**\n>\n"
            f"> This cost estimate is prepared for preliminary planning purposes only. "
            f"Actual costs may vary based on detailed design, site conditions, market rates, "
            f"and procurement method. A detailed estimate based on finalized designs and "
            f"site investigations is recommended before budgetary allocation.\n>\n"
            f"> The estimate is valid for a period of 6 months from the estimate date. "
            f"For projects executed beyond this period, rates should be updated for current pricing.\n>\n"
            f"> **Source**: {estimate.dsr_source}\n>\n"
            f"> **Prepared on**: {estimate.estimate_date}"
        )
        return MethodologySection("Disclaimer", content, order=7)
    
    def _tier_name(self, tier: int) -> str:
        """Get tier name from number."""
        names = {1: "Tier 1 (Metro)", 2: "Tier 2 (Major City)", 3: "Tier 3 (Town)"}
        return names.get(tier, "Tier 2 (Major City)")
    
    def _tier_description(self, tier: int) -> str:
        """Get detailed tier description."""
        descriptions = {
            1: "Tier 1 Metro City (×1.25 labor multiplier) - Major metropolitan areas with highest labor costs",
            2: "Tier 2 Major City (×1.10 labor multiplier) - State capitals and larger cities",
            3: "Tier 3 Town (×1.00 labor multiplier) - District headquarters and smaller towns",
        }
        return descriptions.get(tier, descriptions[2])
    
    def format_cost_table(self, estimate: CostEstimate) -> str:
        """
        Format cost breakdown as Markdown table.
        
        Args:
            estimate: The cost estimate
            
        Returns:
            Markdown table string
        """
        lines = [
            "| Category | Material (₹) | Labor (₹) | Total (₹) | % |",
            "|----------|-------------|-----------|-----------|-----|",
        ]
        
        for b in estimate.breakdown:
            lines.append(
                f"| {b.category} | {b.material_cost:,.0f} | {b.labor_cost:,.0f} | "
                f"{b.subtotal:,.0f} | {b.percentage:.1f}% |"
            )
        
        lines.extend([
            f"| **Subtotal** | **{estimate.material_total:,.0f}** | **{estimate.labor_total:,.0f}** | "
            f"**{estimate.subtotal:,.0f}** | 100% |",
            f"| Overhead ({estimate.overhead_percentage:.0f}%) | | | {estimate.overhead_amount:,.0f} | |",
            f"| Contingency ({estimate.contingency_percentage:.0f}%) | | | {estimate.contingency_amount:,.0f} | |",
            f"| **Grand Total** | | | **{estimate.grand_total:,.0f}** | |",
        ])
        
        return "\n".join(lines)
