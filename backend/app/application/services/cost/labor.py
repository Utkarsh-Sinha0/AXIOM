"""
AXIOM Urban V3.0 - Labor Cost Calculator

Calculates labor costs for road construction based on regional rates.
"""

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from app.application.services.cost.inflation import InflationAdjuster

logger = logging.getLogger(__name__)

# Avoid repeating the same "rates file missing" message for every request/job.
_labor_rates_missing_logged = False


@dataclass
class LaborItem:
    """Single labor item in a cost estimate."""
    work_type: str
    description: str
    quantity: float
    unit: str
    skilled_days: float
    semi_skilled_days: float
    unskilled_days: float
    labor_cost: float


@dataclass
class LaborEstimate:
    """Complete labor cost estimate."""
    items: list[LaborItem] = field(default_factory=list)
    skilled_rate: float = 750.0
    semi_skilled_rate: float = 550.0
    unskilled_rate: float = 450.0
    subtotal_skilled: float = 0.0
    subtotal_semi_skilled: float = 0.0
    subtotal_unskilled: float = 0.0
    total_cost: float = 0.0
    state_code: str = "MH"
    city_tier: int = 1
    tier_multiplier: float = 1.0
    dsr_source: str = ""
    inflation_adjusted: bool = False
    
    def add_item(self, item: LaborItem) -> None:
        """Add a labor item to the estimate."""
        self.items.append(item)
        self.subtotal_skilled += item.skilled_days * self.skilled_rate
        self.subtotal_semi_skilled += item.semi_skilled_days * self.semi_skilled_rate
        self.subtotal_unskilled += item.unskilled_days * self.unskilled_rate
        self.total_cost = (
            self.subtotal_skilled +
            self.subtotal_semi_skilled +
            self.subtotal_unskilled
        ) * self.tier_multiplier


class LaborCalculator:
    """
    Calculates labor costs for road construction.
    
    Uses PWD labor rates with city tier adjustments.
    
    City Tiers (as per Ministry of Finance):
    - Tier 1: Metro cities (Mumbai, Delhi, Bangalore, etc.)
    - Tier 2: State capitals and major cities
    - Tier 3: Smaller cities and towns
    """
    
    # City tier definitions with multipliers
    CITY_TIERS = {
        1: {
            "name": "Tier 1 - Metro",
            "multiplier": 1.25,
            "examples": ["Mumbai", "Delhi", "Bangalore", "Chennai", "Kolkata", "Hyderabad", "Pune", "Ahmedabad"],
        },
        2: {
            "name": "Tier 2 - Major Cities",
            "multiplier": 1.10,
            "examples": ["Lucknow", "Jaipur", "Bhopal", "Patna", "Chandigarh", "Coimbatore", "Visakhapatnam"],
        },
        3: {
            "name": "Tier 3 - Other Towns",
            "multiplier": 1.00,
            "examples": ["District headquarters", "Taluka towns", "Rural areas"],
        },
    }
    
    # Labor productivity factors (man-days per unit)
    PRODUCTIVITY = {
        "earthwork_excavation": {
            "unit": "cum",
            "skilled": 0.0,
            "semi_skilled": 0.1,
            "unskilled": 0.5,
        },
        "earthwork_filling": {
            "unit": "cum",
            "skilled": 0.0,
            "semi_skilled": 0.15,
            "unskilled": 0.4,
        },
        "pavement_gsb": {
            "unit": "sqm",
            "skilled": 0.01,
            "semi_skilled": 0.02,
            "unskilled": 0.05,
        },
        "pavement_wmm": {
            "unit": "sqm",
            "skilled": 0.01,
            "semi_skilled": 0.025,
            "unskilled": 0.06,
        },
        "pavement_bituminous": {
            "unit": "sqm",
            "skilled": 0.02,
            "semi_skilled": 0.03,
            "unskilled": 0.04,
        },
        "pavement_concrete": {
            "unit": "sqm",
            "skilled": 0.03,
            "semi_skilled": 0.04,
            "unskilled": 0.08,
        },
        "signal_installation": {
            "unit": "no",
            "skilled": 2.0,
            "semi_skilled": 3.0,
            "unskilled": 4.0,
        },
        "controller_installation": {
            "unit": "no",
            "skilled": 3.0,
            "semi_skilled": 2.0,
            "unskilled": 2.0,
        },
        "cable_laying": {
            "unit": "m",
            "skilled": 0.02,
            "semi_skilled": 0.03,
            "unskilled": 0.05,
        },
        "marking_thermoplastic": {
            "unit": "sqm",
            "skilled": 0.02,
            "semi_skilled": 0.02,
            "unskilled": 0.01,
        },
        "marking_paint": {
            "unit": "sqm",
            "skilled": 0.01,
            "semi_skilled": 0.02,
            "unskilled": 0.02,
        },
        "kerb_stone": {
            "unit": "m",
            "skilled": 0.1,
            "semi_skilled": 0.15,
            "unskilled": 0.25,
        },
        "median_barrier": {
            "unit": "m",
            "skilled": 0.2,
            "semi_skilled": 0.3,
            "unskilled": 0.5,
        },
        "traffic_island": {
            "unit": "no",
            "skilled": 4.0,
            "semi_skilled": 6.0,
            "unskilled": 10.0,
        },
        "street_light": {
            "unit": "no",
            "skilled": 1.0,
            "semi_skilled": 1.5,
            "unskilled": 2.0,
        },
        "sign_post": {
            "unit": "no",
            "skilled": 0.5,
            "semi_skilled": 0.5,
            "unskilled": 1.0,
        },
    }
    
    def __init__(
        self,
        rates_file: Optional[str] = None,
        inflation_adjuster: Optional[InflationAdjuster] = None,
    ):
        """
        Initialize the labor calculator.
        
        Args:
            rates_file: Path to PWD rates JSON for base labor rates
            inflation_adjuster: Optional inflation adjuster
        """
        self.rates_file = rates_file or self._default_rates_file()
        self.inflation = inflation_adjuster or InflationAdjuster()
        self.rates_data = self._load_rates()
        
    def _default_rates_file(self) -> str:
        """Get default rates file path."""
        env_path = (os.getenv("PWD_RATES_PATH") or "").strip()
        if env_path:
            return env_path
        base_dir = Path(__file__).resolve().parents[4]
        return str(base_dir / "data" / "pwd_rates.json")
    
    def _load_rates(self) -> dict[str, Any]:
        """Load PWD rates from JSON file."""
        candidates: list[str] = []
        if self.rates_file:
            candidates.append(self.rates_file)
        candidates.append("/app/data/pwd_rates.json")
        try:
            base_dir = Path(__file__).resolve().parents[4]
            candidates.append(str(base_dir / "data" / "pwd_rates.json"))
        except Exception:
            pass

        seen: set[str] = set()
        for path in candidates:
            if not path:
                continue
            norm = str(path)
            if norm in seen:
                continue
            seen.add(norm)
            try:
                with open(norm, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.rates_file = norm
                return data if isinstance(data, dict) else {"labor_rates": {}}
            except FileNotFoundError:
                continue
            except json.JSONDecodeError as exc:
                logger.error("Invalid JSON in rates file %s: %s", norm, exc)
                return {"labor_rates": {}}

        global _labor_rates_missing_logged
        if not _labor_rates_missing_logged:
            logger.warning("Labor rates file not found; using built-in defaults.")
            _labor_rates_missing_logged = True
        return {"labor_rates": {}}
    
    def get_base_rates(self, state_code: str = "MH") -> dict[str, float]:
        """
        Get base labor rates for a state.
        
        Args:
            state_code: Two-letter state code
            
        Returns:
            Dict with skilled, semi_skilled, unskilled rates
        """
        labor_rates = self.rates_data.get("labor_rates", {})
        states = self.rates_data.get("states", {})
        
        # Get state multiplier
        state_info = states.get(state_code, {"multiplier": 1.0})
        multiplier = state_info.get("multiplier", 1.0)
        
        return {
            "skilled": labor_rates.get("skilled_per_day", 750.0) * multiplier,
            "semi_skilled": labor_rates.get("semi_skilled_per_day", 550.0) * multiplier,
            "unskilled": labor_rates.get("unskilled_per_day", 450.0) * multiplier,
        }
    
    def get_tier_info(self, tier: int) -> dict[str, Any]:
        """Get city tier information."""
        return self.CITY_TIERS.get(tier, self.CITY_TIERS[3])
    
    def get_tier_for_city(self, city_name: str) -> int:
        """
        Determine tier for a city name.
        
        Args:
            city_name: Name of the city
            
        Returns:
            City tier (1, 2, or 3)
        """
        city_lower = city_name.lower()
        
        for tier, info in self.CITY_TIERS.items():
            for example in info["examples"]:
                if example.lower() in city_lower or city_lower in example.lower():
                    return tier
                    
        return 3  # Default to Tier 3
    
    def calculate_labor(
        self,
        work_type: str,
        quantity: float,
        state_code: str = "MH",
        city_tier: int = 2,
        adjust_inflation: bool = True,
        target_year: Optional[int] = None,
    ) -> Optional[LaborItem]:
        """
        Calculate labor cost for a work type.
        
        Args:
            work_type: Type of work (from PRODUCTIVITY dict)
            quantity: Quantity of work
            state_code: State code for base rates
            city_tier: City tier (1, 2, or 3)
            adjust_inflation: Whether to adjust for inflation
            target_year: Target year for adjustment
            
        Returns:
            LaborItem or None if work_type not found
        """
        if work_type not in self.PRODUCTIVITY:
            logger.warning(f"Unknown work type: {work_type}")
            return None
            
        prod = self.PRODUCTIVITY[work_type]
        base_rates = self.get_base_rates(state_code)
        tier_info = self.get_tier_info(city_tier)
        tier_mult = tier_info["multiplier"]
        
        # Calculate man-days
        skilled_days = quantity * prod["skilled"]
        semi_skilled_days = quantity * prod["semi_skilled"]
        unskilled_days = quantity * prod["unskilled"]
        
        # Get rates
        skilled_rate = base_rates["skilled"]
        semi_rate = base_rates["semi_skilled"]
        unskilled_rate = base_rates["unskilled"]
        
        # Apply inflation if requested
        if adjust_inflation:
            base_year = self.rates_data.get("states", {}).get(state_code, {}).get("dsr_year", 2024)
            skilled_rate = self.inflation.adjust_labor_cost(skilled_rate, base_year, target_year)
            semi_rate = self.inflation.adjust_labor_cost(semi_rate, base_year, target_year)
            unskilled_rate = self.inflation.adjust_labor_cost(unskilled_rate, base_year, target_year)
        
        # Calculate total labor cost with tier multiplier
        labor_cost = (
            skilled_days * skilled_rate +
            semi_skilled_days * semi_rate +
            unskilled_days * unskilled_rate
        ) * tier_mult
        
        return LaborItem(
            work_type=work_type,
            description=work_type.replace("_", " ").title(),
            quantity=quantity,
            unit=prod["unit"],
            skilled_days=round(skilled_days, 2),
            semi_skilled_days=round(semi_skilled_days, 2),
            unskilled_days=round(unskilled_days, 2),
            labor_cost=round(labor_cost, 2),
        )
    
    def estimate_pavement_labor(
        self,
        area_sqm: float,
        pavement_type: str = "flexible",
        state_code: str = "MH",
        city_tier: int = 2,
        adjust_inflation: bool = True,
    ) -> LaborEstimate:
        """
        Estimate labor costs for pavement work.
        
        Args:
            area_sqm: Pavement area in square meters
            pavement_type: 'flexible' or 'rigid'
            state_code: State code
            city_tier: City tier
            adjust_inflation: Whether to adjust for inflation
            
        Returns:
            LaborEstimate with itemized labor costs
        """
        base_rates = self.get_base_rates(state_code)
        tier_info = self.get_tier_info(city_tier)
        
        estimate = LaborEstimate(
            skilled_rate=base_rates["skilled"],
            semi_skilled_rate=base_rates["semi_skilled"],
            unskilled_rate=base_rates["unskilled"],
            state_code=state_code,
            city_tier=city_tier,
            tier_multiplier=tier_info["multiplier"],
            inflation_adjusted=adjust_inflation,
        )
        
        # Calculate earthwork volume (assume 0.5m depth)
        earthwork_vol = area_sqm * 0.5
        
        work_items = [
            ("earthwork_excavation", earthwork_vol),
            ("earthwork_filling", earthwork_vol * 0.5),
        ]
        
        if pavement_type == "flexible":
            work_items.extend([
                ("pavement_gsb", area_sqm),
                ("pavement_wmm", area_sqm),
                ("pavement_bituminous", area_sqm),
            ])
        else:
            work_items.extend([
                ("pavement_gsb", area_sqm),
                ("pavement_concrete", area_sqm),
            ])
        
        for work_type, qty in work_items:
            item = self.calculate_labor(work_type, qty, state_code, city_tier, adjust_inflation)
            if item:
                estimate.add_item(item)
                
        return estimate
    
    def estimate_signal_labor(
        self,
        num_signals: int = 8,
        num_controllers: int = 1,
        cable_length_m: float = 200.0,
        state_code: str = "MH",
        city_tier: int = 2,
        adjust_inflation: bool = True,
    ) -> LaborEstimate:
        """
        Estimate labor costs for signalization work.
        
        Args:
            num_signals: Number of signal heads
            num_controllers: Number of controllers
            cable_length_m: Length of cable
            state_code: State code
            city_tier: City tier
            adjust_inflation: Whether to adjust for inflation
            
        Returns:
            LaborEstimate with itemized labor costs
        """
        base_rates = self.get_base_rates(state_code)
        tier_info = self.get_tier_info(city_tier)
        
        estimate = LaborEstimate(
            skilled_rate=base_rates["skilled"],
            semi_skilled_rate=base_rates["semi_skilled"],
            unskilled_rate=base_rates["unskilled"],
            state_code=state_code,
            city_tier=city_tier,
            tier_multiplier=tier_info["multiplier"],
            inflation_adjusted=adjust_inflation,
        )
        
        work_items = [
            ("signal_installation", num_signals),
            ("controller_installation", num_controllers),
            ("cable_laying", cable_length_m),
        ]
        
        for work_type, qty in work_items:
            item = self.calculate_labor(work_type, qty, state_code, city_tier, adjust_inflation)
            if item:
                estimate.add_item(item)
                
        return estimate
    
    def estimate_marking_labor(
        self,
        marking_sqm: float,
        use_thermoplastic: bool = True,
        state_code: str = "MH",
        city_tier: int = 2,
        adjust_inflation: bool = True,
    ) -> LaborEstimate:
        """
        Estimate labor costs for road marking work.
        
        Args:
            marking_sqm: Total marking area
            use_thermoplastic: Use thermoplastic (True) or paint (False)
            state_code: State code
            city_tier: City tier
            adjust_inflation: Whether to adjust for inflation
            
        Returns:
            LaborEstimate with itemized labor costs
        """
        base_rates = self.get_base_rates(state_code)
        tier_info = self.get_tier_info(city_tier)
        
        estimate = LaborEstimate(
            skilled_rate=base_rates["skilled"],
            semi_skilled_rate=base_rates["semi_skilled"],
            unskilled_rate=base_rates["unskilled"],
            state_code=state_code,
            city_tier=city_tier,
            tier_multiplier=tier_info["multiplier"],
            inflation_adjusted=adjust_inflation,
        )
        
        work_type = "marking_thermoplastic" if use_thermoplastic else "marking_paint"
        item = self.calculate_labor(work_type, marking_sqm, state_code, city_tier, adjust_inflation)
        if item:
            estimate.add_item(item)
            
        return estimate
    
    def estimate_structure_labor(
        self,
        kerb_length_m: float = 100.0,
        median_length_m: float = 50.0,
        num_islands: int = 1,
        num_lights: int = 4,
        num_signs: int = 8,
        state_code: str = "MH",
        city_tier: int = 2,
        adjust_inflation: bool = True,
    ) -> LaborEstimate:
        """
        Estimate labor costs for structure work.
        
        Args:
            kerb_length_m: Kerb length in meters
            median_length_m: Median barrier length
            num_islands: Number of traffic islands
            num_lights: Number of street lights
            num_signs: Number of sign posts
            state_code: State code
            city_tier: City tier
            adjust_inflation: Whether to adjust for inflation
            
        Returns:
            LaborEstimate with itemized labor costs
        """
        base_rates = self.get_base_rates(state_code)
        tier_info = self.get_tier_info(city_tier)
        
        estimate = LaborEstimate(
            skilled_rate=base_rates["skilled"],
            semi_skilled_rate=base_rates["semi_skilled"],
            unskilled_rate=base_rates["unskilled"],
            state_code=state_code,
            city_tier=city_tier,
            tier_multiplier=tier_info["multiplier"],
            inflation_adjusted=adjust_inflation,
        )
        
        work_items = [
            ("kerb_stone", kerb_length_m),
            ("median_barrier", median_length_m),
            ("traffic_island", num_islands),
            ("street_light", num_lights),
            ("sign_post", num_signs),
        ]
        
        for work_type, qty in work_items:
            item = self.calculate_labor(work_type, qty, state_code, city_tier, adjust_inflation)
            if item:
                estimate.add_item(item)
                
        return estimate
    
    def get_methodology_text(self, state_code: str = "MH", city_tier: int = 2) -> str:
        """Get methodology explanation for reports."""
        tier_info = self.get_tier_info(city_tier)
        base_rates = self.get_base_rates(state_code)
        
        return (
            f"**Labor Cost Calculation Methodology**\n\n"
            f"Labor costs are calculated using PWD-prescribed productivity norms "
            f"and daily wage rates.\n\n"
            f"**Base Daily Rates** (adjusted for {state_code}):\n"
            f"- Skilled labor: INR {base_rates['skilled']:.0f}/day\n"
            f"- Semi-skilled labor: INR {base_rates['semi_skilled']:.0f}/day\n"
            f"- Unskilled labor: INR {base_rates['unskilled']:.0f}/day\n\n"
            f"**City Tier Adjustment**: {tier_info['name']} (x{tier_info['multiplier']:.2f})\n\n"
            f"Labor productivity factors are based on Schedule of Rates for road works, "
            f"adjusted for mechanized construction methods where applicable."
        )
