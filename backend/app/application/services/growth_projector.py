"""
AXIOM Urban V3.0 - Vehicle Growth Projection Model

Sprint 3 Task S3-T4: Project future traffic volumes based on growth rates.
"""

import math
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class GrowthScenario(str, Enum):
    """Growth rate scenarios."""
    
    LOW = "low"          # Conservative growth
    MEDIUM = "medium"    # Expected growth
    HIGH = "high"        # Aggressive growth
    SATURATION = "saturation"  # Growth with capacity saturation


@dataclass
class GrowthParameters:
    """Parameters for growth projection."""
    
    base_volume_vph: float           # Current traffic volume
    base_year: int                   # Year of base measurement
    annual_growth_rate: float = 0.035  # 3.5% default
    saturation_volume_vph: Optional[float] = None  # Max capacity
    
    # Alternative data sources
    vehicle_registration_growth: Optional[float] = None
    gdp_elasticity: float = 1.2      # Traffic elasticity to GDP


@dataclass
class GrowthProjection:
    """Result of growth projection."""
    
    target_year: int
    projected_volume_vph: float
    growth_factor: float             # Multiplier from base year
    years_to_saturation: Optional[int]
    confidence_band_low: float       # 90% CI lower bound
    confidence_band_high: float      # 90% CI upper bound
    is_saturated: bool
    

@dataclass
class TimeSeriesProjection:
    """Year-by-year projection."""
    
    years: list[int]
    volumes: list[float]
    growth_rates: list[float]        # Effective rate each year
    saturation_year: Optional[int]


# Default growth rates by vehicle category (India-specific)
CATEGORY_GROWTH_RATES = {
    "two_wheeler": 0.08,      # 8% annual
    "car": 0.06,              # 6% annual
    "commercial": 0.04,       # 4% annual
    "bus": 0.02,              # 2% annual
    "overall": 0.035,         # 3.5% blended
}

# Growth scenario multipliers
SCENARIO_MULTIPLIERS = {
    GrowthScenario.LOW: 0.7,
    GrowthScenario.MEDIUM: 1.0,
    GrowthScenario.HIGH: 1.4,
    GrowthScenario.SATURATION: 1.0,
}


class GrowthProjector:
    """
    Traffic volume growth projection model.
    
    Projects future traffic based on historical growth rates,
    vehicle registration trends, and economic indicators.
    """
    
    def __init__(self):
        """Initialize growth projector."""
        self.current_year = datetime.now().year
    
    def project_volume(
        self,
        params: GrowthParameters,
        target_year: int,
        scenario: GrowthScenario = GrowthScenario.MEDIUM,
    ) -> GrowthProjection:
        """
        Project traffic volume to target year.
        
        Args:
            params: Growth parameters
            target_year: Year to project to
            scenario: Growth scenario
            
        Returns:
            GrowthProjection with projected volume
        """
        years_forward = target_year - params.base_year
        
        if years_forward < 0:
            return self._extrapolate_backward(params, target_year, years_forward)
        
        # Get effective growth rate
        base_rate = self._get_effective_rate(params)
        scenario_rate = base_rate * SCENARIO_MULTIPLIERS[scenario]
        
        if scenario == GrowthScenario.SATURATION and params.saturation_volume_vph:
            return self._project_with_saturation(
                params, target_year, years_forward, scenario_rate
            )
        
        # Compound growth
        growth_factor = (1 + scenario_rate) ** years_forward
        projected = params.base_volume_vph * growth_factor
        
        # Check if saturated
        is_saturated = False
        if params.saturation_volume_vph and projected > params.saturation_volume_vph:
            projected = params.saturation_volume_vph
            is_saturated = True
        
        # Confidence bands (wider for longer projections)
        uncertainty = 0.1 * math.sqrt(years_forward)  # 10% per sqrt(year)
        ci_low = projected * (1 - uncertainty)
        ci_high = projected * (1 + uncertainty)
        
        # Years to saturation
        years_to_sat = None
        if params.saturation_volume_vph and not is_saturated:
            years_to_sat = self._years_to_saturation(
                params.base_volume_vph,
                params.saturation_volume_vph,
                scenario_rate,
            )
        
        return GrowthProjection(
            target_year=target_year,
            projected_volume_vph=projected,
            growth_factor=growth_factor,
            years_to_saturation=years_to_sat,
            confidence_band_low=ci_low,
            confidence_band_high=ci_high,
            is_saturated=is_saturated,
        )
    
    def project_time_series(
        self,
        params: GrowthParameters,
        end_year: int,
        scenario: GrowthScenario = GrowthScenario.MEDIUM,
    ) -> TimeSeriesProjection:
        """
        Generate year-by-year projection.
        
        Args:
            params: Growth parameters
            end_year: Final year of projection
            scenario: Growth scenario
            
        Returns:
            TimeSeriesProjection with annual data
        """
        years = list(range(params.base_year, end_year + 1))
        volumes = []
        growth_rates = []
        saturation_year = None
        
        base_rate = self._get_effective_rate(params)
        scenario_rate = base_rate * SCENARIO_MULTIPLIERS[scenario]
        
        current_volume = params.base_volume_vph
        
        for i, year in enumerate(years):
            if i == 0:
                volumes.append(current_volume)
                growth_rates.append(0.0)
                continue
            
            # Check saturation
            if params.saturation_volume_vph and current_volume >= params.saturation_volume_vph:
                effective_rate = 0.0
                if saturation_year is None:
                    saturation_year = year - 1
            elif scenario == GrowthScenario.SATURATION and params.saturation_volume_vph:
                # Logistic growth reduction near saturation
                remaining_capacity = params.saturation_volume_vph - current_volume
                capacity_ratio = remaining_capacity / params.saturation_volume_vph
                effective_rate = scenario_rate * capacity_ratio
            else:
                effective_rate = scenario_rate
            
            current_volume = current_volume * (1 + effective_rate)
            
            # Cap at saturation
            if params.saturation_volume_vph:
                current_volume = min(current_volume, params.saturation_volume_vph)
            
            volumes.append(current_volume)
            growth_rates.append(effective_rate)
        
        return TimeSeriesProjection(
            years=years,
            volumes=volumes,
            growth_rates=growth_rates,
            saturation_year=saturation_year,
        )
    
    def _get_effective_rate(self, params: GrowthParameters) -> float:
        """
        Get effective growth rate from multiple sources.
        
        Combines user-specified rate with vehicle registration
        data if available.
        """
        rates = [params.annual_growth_rate]
        
        if params.vehicle_registration_growth is not None:
            # Weight vehicle registration data
            rates.append(params.vehicle_registration_growth * 0.8)
        
        return sum(rates) / len(rates)
    
    def _project_with_saturation(
        self,
        params: GrowthParameters,
        target_year: int,
        years_forward: int,
        rate: float,
    ) -> GrowthProjection:
        """Project with logistic saturation model."""
        K = params.saturation_volume_vph  # Carrying capacity
        P0 = params.base_volume_vph
        
        # Logistic growth parameter
        r = rate * 2  # Adjust for logistic model
        
        # Logistic formula: P(t) = K / (1 + ((K - P0) / P0) * e^(-rt))
        if P0 >= K:
            projected = K
        else:
            denominator = 1 + ((K - P0) / P0) * math.exp(-r * years_forward)
            projected = K / denominator
        
        growth_factor = projected / P0
        is_saturated = projected >= K * 0.95
        
        # Years to 90% saturation
        if not is_saturated:
            target_volume = K * 0.9
            years_to_sat = self._years_to_saturation(P0, target_volume, rate)
        else:
            years_to_sat = 0
        
        uncertainty = 0.08 * math.sqrt(years_forward)
        
        return GrowthProjection(
            target_year=target_year,
            projected_volume_vph=projected,
            growth_factor=growth_factor,
            years_to_saturation=years_to_sat,
            confidence_band_low=projected * (1 - uncertainty),
            confidence_band_high=min(projected * (1 + uncertainty), K),
            is_saturated=is_saturated,
        )
    
    def _years_to_saturation(
        self,
        current: float,
        saturation: float,
        rate: float,
    ) -> Optional[int]:
        """Calculate years until saturation volume reached."""
        if rate <= 0 or current >= saturation:
            return None
        
        # Compound growth: saturation = current * (1 + rate)^years
        # years = log(saturation/current) / log(1 + rate)
        try:
            years = math.log(saturation / current) / math.log(1 + rate)
            return int(math.ceil(years))
        except (ValueError, ZeroDivisionError):
            return None
    
    def _extrapolate_backward(
        self,
        params: GrowthParameters,
        target_year: int,
        years_back: int,
    ) -> GrowthProjection:
        """Extrapolate backward to estimate historical volume."""
        rate = self._get_effective_rate(params)
        
        # Reverse compound: past = current / (1 + rate)^years
        growth_factor = (1 + rate) ** years_back  # Negative years
        projected = params.base_volume_vph / ((1 + rate) ** abs(years_back))
        
        uncertainty = 0.15 * math.sqrt(abs(years_back))
        
        return GrowthProjection(
            target_year=target_year,
            projected_volume_vph=projected,
            growth_factor=growth_factor,
            years_to_saturation=None,
            confidence_band_low=projected * (1 - uncertainty),
            confidence_band_high=projected * (1 + uncertainty),
            is_saturated=False,
        )
    
    @staticmethod
    def calculate_required_rate(
        current_volume: float,
        target_volume: float,
        years: int,
    ) -> float:
        """
        Calculate growth rate needed to reach target volume.
        
        Args:
            current_volume: Current traffic volume
            target_volume: Desired future volume
            years: Number of years
            
        Returns:
            Required annual growth rate
        """
        if years <= 0 or current_volume <= 0:
            return 0.0
        
        return (target_volume / current_volume) ** (1 / years) - 1
