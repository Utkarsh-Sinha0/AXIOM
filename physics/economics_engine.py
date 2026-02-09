from dataclasses import dataclass
from typing import Dict, List, Optional

@dataclass
class CostItem:
    item_name: str
    quantity: float
    unit: str
    unit_rate: float
    total_cost: float

@dataclass
class EconomicBenefit:
    benefit_type: str
    annual_savings_amount: float
    description: str

@dataclass
class CostBenefitResult:
    construction_cost: float
    annual_benefits: float
    roi_percent: float
    payback_period_years: float
    breakdown_costs: List[CostItem]
    breakdown_benefits: List[EconomicBenefit]
    
    # Trial Specifics
    is_trial: bool = False
    reversion_cost: float = 0.0
    feedback_score: Optional[float] = None

class EconomicsEngine:
    """
    Calculates construction costs and economic benefits of traffic designs.
    """
    
    def __init__(self, knowledge_base):
        self.kb = knowledge_base
        
        # Economic Parameters (Indian Context - rough estimates)
        self.value_of_time_pcu_per_hour = 150.0  # INR
        self.cost_of_fatal_accident = 5000000.0  # INR (50 Lakhs)
        self.cost_of_grievous_accident = 500000.0 # INR (5 Lakhs)
        self.fuel_cost_per_liter = 100.0
        self.avg_fuel_consumption_l_per_hr = 1.5 # Idling/Slow traffic

    def calculate_roi(
        self,
        design_changes: List[Dict], # e.g., [{"type": "add_lane", "length": 100}]
        simulation_delta: Dict, # {"delay_reduction_hours_per_day": 50, "safety_improvement_percent": 10}
        design_type: Optional[str] = None,
    ) -> CostBenefitResult:
        
        # 1. Calculate Construction Cost
        cost_breakdown = []
        total_cost = 0.0

        if design_type:
            design_items, design_total = self.calculate_design_costs(design_type)
            cost_breakdown.extend(design_items)
            total_cost += design_total
        
        for change in design_changes:
            item_cost = 0.0
            if change["type"] == "add_lane":
                # Area = length * width (3.5m)
                area = change.get("length", 0) * 3.5
                rate = self.kb.get_cost_estimate("pavement_asphalt_sqm")
                item_cost = area * rate
                cost_breakdown.append(CostItem(
                    "Asphalt Pavement", area, "sqm", rate, item_cost
                ))
                
            elif change["type"] == "new_signal":
                count = change.get("count", 1)
                rate = self.kb.get_cost_estimate("traffic_signal_pole_unit")
                item_cost = count * rate
                cost_breakdown.append(CostItem(
                    "Signal Equipment", count, "unit", rate, item_cost
                ))
            
            total_cost += item_cost
            
        # Add 20% Contingency/Labor/Engineering if simple items
        contingency = total_cost * 0.2
        cost_breakdown.append(CostItem("Contingency & Engineering", 1, "LS", contingency, contingency))
        total_cost += contingency

        # 2. Calculate Benefits
        benefits = []
        
        # Time Savings
        daily_hours_saved = simulation_delta.get("delay_reduction_hours_per_day", 0)
        annual_hours = daily_hours_saved * 300 # 300 effective days
        time_savings = annual_hours * self.value_of_time_pcu_per_hour
        if time_savings > 0:
            benefits.append(EconomicBenefit(
                "Value of Time Savings", time_savings, 
                f"Based on {daily_hours_saved:.1f} hours reduced daily delay"
            ))
            
        # Fuel Savings (Proxy from time)
        fuel_savings = annual_hours * self.avg_fuel_consumption_l_per_hr * self.fuel_cost_per_liter * 0.5 # Conservative
        if fuel_savings > 0:
            benefits.append(EconomicBenefit(
                "Fuel Savings", fuel_savings,
                "Reduced idling/congestion fuel consumption"
            ))
            
        total_annual_benefits = sum(b.annual_savings_amount for b in benefits)
        
        # 3. ROI Metrics
        payback = total_cost / total_annual_benefits if total_annual_benefits > 0 else 99.9
        roi = ((total_annual_benefits * 5 - total_cost) / total_cost) * 100 if total_cost > 0 else 0 
        # ROI over 5 years horizon
        
        return CostBenefitResult(
            construction_cost=total_cost,
            annual_benefits=total_annual_benefits,
            roi_percent=roi,
            payback_period_years=payback,
            breakdown_costs=cost_breakdown,
            breakdown_benefits=benefits
        )

    def calculate_design_costs(self, design_type: str) -> tuple[List[CostItem], float]:
        items: List[CostItem] = []
        total = 0.0
        normalized = design_type.lower()
        if "ddi" in normalized:
            qty = 1
            rate = self.kb.get_cost_estimate("ddi_bridge_lump_sum")
            total = qty * rate
            items.append(CostItem("DDI Bridge Works", qty, "LS", rate, total))
        elif "turbo" in normalized:
            qty = 800
            rate = self.kb.get_cost_estimate("roundabout_curb_sqm")
            total = qty * rate
            items.append(CostItem("Turbo Roundabout Curbing", qty, "sqm", rate, total))
        elif "spui" in normalized:
            qty = 1
            rate = self.kb.get_cost_estimate("spui_foundation_lump_sum")
            total = qty * rate
            items.append(CostItem("SPUI Foundation Works", qty, "LS", rate, total))
        elif "roundabout" in normalized:
            qty = 600
            rate = self.kb.get_cost_estimate("roundabout_curb_sqm")
            total = qty * rate
            items.append(CostItem("Roundabout Curbing", qty, "sqm", rate, total))
        elif "grade" in normalized:
            qty = 1
            rate = self.kb.get_cost_estimate("grade_separated_structure_lump_sum")
            total = qty * rate
            items.append(CostItem("Grade-Separated Structure", qty, "LS", rate, total))

        row_cost = self.kb.get_cost_estimate("row_acquisition_lump_sum")
        if row_cost:
            items.append(CostItem("ROW Acquisition", 1, "LS", row_cost, row_cost))
            total += row_cost
        utility_cost = self.kb.get_cost_estimate("utility_relocation_lump_sum")
        if utility_cost:
            items.append(CostItem("Utility Relocation", 1, "LS", utility_cost, utility_cost))
            total += utility_cost
        return items, total

    def calculate_trial_cost(
        self,
        design_changes: List[Dict],
        simulation_delta: Dict
    ) -> CostBenefitResult:
        """
        Calculates cost for a 'Paint & Plastic' trial of the design.
        """
        trial_cost_breakdown = []
        total_trial_cost = 0.0
        total_reversion_cost = 0.0
        
        for change in design_changes:
            item_cost = 0.0
            revert_cost = 0.0
            
            if change["type"] == "add_lane" or change["type"] == "widen":
                # Trial: Use Paint & Bollards instead of Concrete
                area = change.get("length", 0) * 3.5
                
                # Bollards every 2 meters
                bollard_count = change.get("length", 0) / 2.0
                
                # Cost: Removable Paint + Spring Posts
                paint_rate = self.kb.get_cost_estimate("paint_thermoplastic_removable_sqm")
                bollard_rate = self.kb.get_cost_estimate("bollard_spring_post_unit")
                
                item_cost = (area * paint_rate) + (bollard_count * bollard_rate)
                
                trial_cost_breakdown.append(CostItem(
                    "Trial: Removable Paint & Spring Posts", area, "sqm/unit", 0, item_cost
                ))
                
                # Reversion estimate
                revert_rate_paint = self.kb.get_cost_estimate("paint_removal_labour_sqm")
                revert_rate_bollard = self.kb.get_cost_estimate("bollard_removal_labour_unit")
                revert_cost = (area * revert_rate_paint) + (bollard_count * revert_rate_bollard)
                
            elif change["type"] == "new_signal":
                # Trial: Use Traffic Marshals + Temporary Portable Lights
                # Assuming 1 month trial
                item_cost = 50000.0 # Lump sum for portable lights rental
                trial_cost_breakdown.append(CostItem(
                    "Trial: Portable Signal Rental (1 Mo)", 1, "LS", 50000, item_cost
                ))
                revert_cost = 5000.0 # Logistics to remove
            
            total_trial_cost += item_cost
            total_reversion_cost += revert_cost
            
        # Calculate benefits (assume 80% effectiveness of permanent solution)
        # ... (simplified logic reusing calculate_roi benefits * 0.8)
        perm_result = self.calculate_roi(design_changes, simulation_delta)
        trial_benefits = perm_result.annual_benefits * 0.8 
        
        # Trial payback is usually weeks
        payback = total_trial_cost / trial_benefits if trial_benefits > 0 else 99.9
        
        return CostBenefitResult(
            construction_cost=total_trial_cost,
            annual_benefits=trial_benefits,
            roi_percent=0.0, # Not relevant for short trial
            payback_period_years=payback,
            breakdown_costs=trial_cost_breakdown,
            breakdown_benefits=perm_result.breakdown_benefits,
            is_trial=True,
            reversion_cost=total_reversion_cost
        )
