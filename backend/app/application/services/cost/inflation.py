"""
AXIOM Urban V3.0 - Inflation Adjustment Module

Adjusts historical costs to current values using RBI WPI/CPI data.
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class InflationResult:
    """Result of inflation adjustment calculation."""
    original_amount: float
    adjusted_amount: float
    base_year: int
    target_year: int
    cumulative_inflation: float
    index_used: str
    note: str


class InflationAdjuster:
    """
    Adjusts monetary values for inflation using RBI data.
    
    Uses Wholesale Price Index (WPI) for construction materials
    and Consumer Price Index (CPI) for labor costs.
    
    Data source: Reserve Bank of India (RBI) Handbook of Statistics
    """
    
    # WPI Index for construction materials (Base: 2011-12 = 100)
    # Source: RBI Handbook of Statistics on Indian Economy
    WPI_CONSTRUCTION = {
        2015: 103.4,
        2016: 105.1,
        2017: 108.2,
        2018: 112.6,
        2019: 115.8,
        2020: 114.2,  # COVID dip
        2021: 121.5,
        2022: 135.8,  # Post-COVID spike
        2023: 142.3,
        2024: 148.5,
        2025: 154.2,
        2026: 160.1,  # Projected
    }
    
    # CPI Index for labor (Base: 2012 = 100)
    # Source: RBI, Labour Bureau
    CPI_LABOR = {
        2015: 125.4,
        2016: 131.8,
        2017: 137.2,
        2018: 143.6,
        2019: 151.2,
        2020: 160.5,
        2021: 167.8,
        2022: 178.4,
        2023: 188.2,
        2024: 197.8,
        2025: 206.5,
        2026: 215.0,  # Projected
    }
    
    # Year-on-year inflation rates (%)
    INFLATION_RATES = {
        2015: 4.9,
        2016: 4.5,
        2017: 3.6,
        2018: 3.4,
        2019: 4.8,
        2020: 6.2,
        2021: 5.1,
        2022: 6.7,
        2023: 5.4,
        2024: 4.8,
        2025: 4.4,  # Projected
        2026: 4.2,  # Projected
    }
    
    def __init__(self, default_target_year: Optional[int] = None):
        """
        Initialize the inflation adjuster.
        
        Args:
            default_target_year: Default year to adjust to (default: current year)
        """
        self.default_target_year = default_target_year or datetime.now().year
        
    def adjust_to_current(
        self,
        amount: float,
        base_year: int,
        target_year: Optional[int] = None,
        use_wpi: bool = True,
    ) -> InflationResult:
        """
        Adjust an amount from base year to target year.
        
        Args:
            amount: Original amount in INR
            base_year: Year of the original amount
            target_year: Year to adjust to (default: current year)
            use_wpi: Use WPI for construction (True) or CPI for labor (False)
            
        Returns:
            InflationResult with adjusted amount and metadata
        """
        target = target_year or self.default_target_year
        
        # Select appropriate index
        if use_wpi:
            index = self.WPI_CONSTRUCTION
            index_name = "WPI (Construction Materials)"
        else:
            index = self.CPI_LABOR
            index_name = "CPI (Labor)"
            
        # Get index values
        base_index = self._get_index_value(base_year, index)
        target_index = self._get_index_value(target, index)
        
        # Calculate adjustment factor
        if base_index > 0:
            factor = target_index / base_index
        else:
            factor = 1.0
            
        adjusted = amount * factor
        cumulative_inflation = (factor - 1) * 100
        
        # Generate note
        note = (
            f"Adjusted from {base_year} to {target_year} using {index_name}. "
            f"Index: {base_index:.1f} → {target_index:.1f} ({cumulative_inflation:+.1f}%)"
        )
        
        logger.debug(f"Inflation adjustment: {amount:.2f} → {adjusted:.2f} ({note})")
        
        return InflationResult(
            original_amount=amount,
            adjusted_amount=round(adjusted, 2),
            base_year=base_year,
            target_year=target,
            cumulative_inflation=round(cumulative_inflation, 2),
            index_used=index_name,
            note=note,
        )
    
    def adjust_material_cost(
        self,
        amount: float,
        base_year: int,
        target_year: Optional[int] = None,
    ) -> float:
        """
        Adjust material cost using WPI.
        
        Args:
            amount: Original material cost in INR
            base_year: Year of the original cost
            target_year: Year to adjust to
            
        Returns:
            Adjusted amount in INR
        """
        result = self.adjust_to_current(amount, base_year, target_year, use_wpi=True)
        return result.adjusted_amount
    
    def adjust_labor_cost(
        self,
        amount: float,
        base_year: int,
        target_year: Optional[int] = None,
    ) -> float:
        """
        Adjust labor cost using CPI.
        
        Args:
            amount: Original labor cost in INR
            base_year: Year of the original cost
            target_year: Year to adjust to
            
        Returns:
            Adjusted amount in INR
        """
        result = self.adjust_to_current(amount, base_year, target_year, use_wpi=False)
        return result.adjusted_amount
    
    def get_inflation_rate(self, year: int) -> float:
        """
        Get the inflation rate for a specific year.
        
        Args:
            year: The year to get inflation rate for
            
        Returns:
            Inflation rate as percentage
        """
        if year in self.INFLATION_RATES:
            return self.INFLATION_RATES[year]
        
        # Extrapolate for future years
        if year > max(self.INFLATION_RATES.keys()):
            return 4.0  # Long-term average assumption
        
        # Interpolate for missing years
        years = sorted(self.INFLATION_RATES.keys())
        for i, y in enumerate(years[:-1]):
            if years[i] < year < years[i + 1]:
                # Linear interpolation
                rate1 = self.INFLATION_RATES[years[i]]
                rate2 = self.INFLATION_RATES[years[i + 1]]
                proportion = (year - years[i]) / (years[i + 1] - years[i])
                return rate1 + (rate2 - rate1) * proportion
                
        return 4.5  # Default fallback
    
    def get_cumulative_inflation(
        self,
        from_year: int,
        to_year: int,
    ) -> float:
        """
        Calculate cumulative inflation between two years.
        
        Args:
            from_year: Start year
            to_year: End year
            
        Returns:
            Cumulative inflation as percentage
        """
        if from_year >= to_year:
            return 0.0
            
        cumulative = 1.0
        for year in range(from_year + 1, to_year + 1):
            rate = self.get_inflation_rate(year)
            cumulative *= (1 + rate / 100)
            
        return round((cumulative - 1) * 100, 2)
    
    def _get_index_value(self, year: int, index: dict[int, float]) -> float:
        """Get index value for a year, with extrapolation if needed."""
        if year in index:
            return index[year]
            
        years = sorted(index.keys())
        
        # Extrapolate forward
        if year > max(years):
            last_year = max(years)
            last_value = index[last_year]
            years_ahead = year - last_year
            # Assume 4.5% annual growth
            return last_value * (1.045 ** years_ahead)
            
        # Extrapolate backward
        if year < min(years):
            first_year = min(years)
            first_value = index[first_year]
            years_back = first_year - year
            # Assume 4.5% deflation going back
            return first_value / (1.045 ** years_back)
            
        # Interpolate
        for i, y in enumerate(years[:-1]):
            if years[i] < year < years[i + 1]:
                v1, v2 = index[years[i]], index[years[i + 1]]
                proportion = (year - years[i]) / (years[i + 1] - years[i])
                return v1 + (v2 - v1) * proportion
                
        return 100.0  # Fallback to base
    
    def get_methodology_text(self) -> str:
        """Get methodology explanation for reports."""
        return (
            "**Inflation Adjustment Methodology**\n\n"
            "Cost estimates are adjusted for inflation using official Government of India indices:\n\n"
            "- **Material Costs**: Wholesale Price Index (WPI) for construction materials, "
            "sourced from RBI Handbook of Statistics on Indian Economy.\n"
            "- **Labor Costs**: Consumer Price Index (CPI) for industrial workers, "
            "sourced from Labour Bureau and RBI.\n\n"
            f"All costs are adjusted to {self.default_target_year} prices. "
            "The adjustment formula is: Adjusted Cost = Original Cost × (Target Index / Base Index).\n\n"
            "For projected years, an average annual inflation rate of 4.5% is assumed "
            "based on RBI monetary policy targets."
        )
