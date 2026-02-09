"""
AXIOM Urban V3.0 - Peak Load Stress Testing

Sprint 3 Task S3-T3: Run physics models with worst-case peak traffic volumes.
"""

# Prevent pytest from collecting this script as a test module.
__test__ = False

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional

from app.queue_model import QueueModel, QueueParameters, QueueResult, QueueingModel


class StressScenario(str, Enum):
    """Predefined stress test scenarios."""
    
    NORMAL = "normal"              # Baseline condition
    PEAK_HOUR = "peak_hour"        # PHF = 0.85
    EXTREME_PEAK = "extreme_peak"  # PHF = 0.75
    EVENT = "event"                # Sports/concert event (+50%)
    INCIDENT = "incident"          # Reduced capacity scenario
    FUTURE_GROWTH = "future_growth"  # 10-year projection


@dataclass
class StressTestConfig:
    """Configuration for stress test."""
    
    scenario: StressScenario
    volume_multiplier: float = 1.0
    capacity_reduction: float = 0.0  # 0-1, for incident scenarios
    peak_hour_factor: float = 0.92   # Default PHF
    analysis_period_min: int = 15    # HCM standard
    projection_years: int = 0        # For growth scenario


@dataclass
class StressTestResult:
    """Result of stress test."""
    
    scenario: StressScenario
    baseline_los: str
    stressed_los: str
    los_degradation: int  # Steps degraded (A-F = 0-5)
    
    baseline_delay_sec: float
    stressed_delay_sec: float
    delay_increase_pct: float
    
    baseline_queue_m: float
    stressed_queue_m: float
    queue_increase_pct: float
    
    capacity_breakdown: bool
    breakdown_threshold_pct: float  # Volume at which breakdown occurs
    
    recommendations: list[str]


# Stress scenario configurations
SCENARIO_CONFIGS = {
    StressScenario.NORMAL: StressTestConfig(
        scenario=StressScenario.NORMAL,
        volume_multiplier=1.0,
        peak_hour_factor=0.92,
    ),
    StressScenario.PEAK_HOUR: StressTestConfig(
        scenario=StressScenario.PEAK_HOUR,
        volume_multiplier=1.0,
        peak_hour_factor=0.85,
    ),
    StressScenario.EXTREME_PEAK: StressTestConfig(
        scenario=StressScenario.EXTREME_PEAK,
        volume_multiplier=1.0,
        peak_hour_factor=0.75,
    ),
    StressScenario.EVENT: StressTestConfig(
        scenario=StressScenario.EVENT,
        volume_multiplier=1.5,
        peak_hour_factor=0.80,
    ),
    StressScenario.INCIDENT: StressTestConfig(
        scenario=StressScenario.INCIDENT,
        volume_multiplier=1.0,
        capacity_reduction=0.33,  # One lane blocked
        peak_hour_factor=0.90,
    ),
    StressScenario.FUTURE_GROWTH: StressTestConfig(
        scenario=StressScenario.FUTURE_GROWTH,
        volume_multiplier=1.0,
        peak_hour_factor=0.88,
        projection_years=10,
    ),
}


class StressTestRunner:
    """
    Run stress tests on traffic models.
    
    Applies various stress scenarios to evaluate
    network resilience and identify failure points.
    """
    
    LOS_VALUES = ["A", "B", "C", "D", "E", "F"]
    
    def __init__(self, queue_model: Optional[QueueModel] = None):
        """
        Initialize stress test runner.
        
        Args:
            queue_model: Queue model to use (creates default if not provided)
        """
        self.queue_model = queue_model or QueueModel()
        self.annual_growth_rate = 0.035  # 3.5% default growth
    
    def run_stress_test(
        self,
        base_params: QueueParameters,
        scenario: StressScenario,
        custom_config: Optional[StressTestConfig] = None,
    ) -> StressTestResult:
        """
        Run stress test for a given scenario.
        
        Args:
            base_params: Baseline queue parameters
            scenario: Stress scenario to test
            custom_config: Optional custom configuration
            
        Returns:
            StressTestResult with comparison
        """
        # Get scenario config
        config = custom_config or SCENARIO_CONFIGS.get(
            scenario,
            SCENARIO_CONFIGS[StressScenario.NORMAL],
        )
        
        # Calculate baseline
        baseline_result = self.queue_model.calculate_queue(
            base_params,
            model=QueueingModel.M_D_1,
        )
        
        # Apply stress multipliers
        stressed_params = self._apply_stress(base_params, config)
        
        # Calculate stressed condition
        stressed_result = self.queue_model.calculate_queue(
            stressed_params,
            model=QueueingModel.M_D_1,
        )
        
        # Compare results
        return self._compare_results(
            baseline_result,
            stressed_result,
            config,
        )
    
    def _apply_stress(
        self,
        params: QueueParameters,
        config: StressTestConfig,
    ) -> QueueParameters:
        """Apply stress multipliers to parameters."""
        # Volume adjustment
        volume_mult = config.volume_multiplier
        
        # Peak hour factor adjustment (lower PHF = higher peak 15-min flow)
        phf_adjustment = 0.92 / max(config.peak_hour_factor, 0.5)
        
        # Growth projection
        if config.projection_years > 0:
            growth_mult = (1 + self.annual_growth_rate) ** config.projection_years
        else:
            growth_mult = 1.0
        
        # Total volume multiplier
        total_mult = volume_mult * phf_adjustment * growth_mult
        
        # Apply to arrival rate
        stressed_arrival = params.arrival_rate_vph * total_mult
        
        # Apply capacity reduction (incident scenario)
        stressed_lanes = params.num_lanes
        if config.capacity_reduction > 0:
            # Reduce effective lanes
            effective_lanes = params.num_lanes * (1 - config.capacity_reduction)
            stressed_lanes = max(1, int(round(effective_lanes)))
        
        return QueueParameters(
            arrival_rate_vph=stressed_arrival,
            service_rate_vph=params.service_rate_vph,
            red_time_sec=params.red_time_sec,
            cycle_time_sec=params.cycle_time_sec,
            num_lanes=stressed_lanes,
            avg_vehicle_length_m=params.avg_vehicle_length_m,
        )
    
    def _compare_results(
        self,
        baseline: QueueResult,
        stressed: QueueResult,
        config: StressTestConfig,
    ) -> StressTestResult:
        """Compare baseline and stressed results."""
        # LOS degradation
        baseline_los_idx = self.LOS_VALUES.index(baseline.los_grade)
        stressed_los_idx = self.LOS_VALUES.index(stressed.los_grade)
        los_degradation = stressed_los_idx - baseline_los_idx
        
        # Delay increase
        if baseline.avg_delay_sec > 0:
            delay_increase = (
                (stressed.avg_delay_sec - baseline.avg_delay_sec)
                / baseline.avg_delay_sec * 100
            )
        else:
            delay_increase = 100 if stressed.avg_delay_sec > 0 else 0
        
        # Queue increase
        if baseline.max_queue_length_m > 0:
            queue_increase = (
                (stressed.max_queue_length_m - baseline.max_queue_length_m)
                / baseline.max_queue_length_m * 100
            )
        else:
            queue_increase = 100 if stressed.max_queue_length_m > 0 else 0
        
        # Capacity breakdown detection
        breakdown = stressed.v_c_ratio >= 1.0
        breakdown_threshold = (1.0 / stressed.v_c_ratio) * 100 if stressed.v_c_ratio > 0 else 100
        
        # Generate recommendations
        recommendations = self._generate_recommendations(
            baseline, stressed, config, los_degradation
        )
        
        return StressTestResult(
            scenario=config.scenario,
            baseline_los=baseline.los_grade,
            stressed_los=stressed.los_grade,
            los_degradation=max(0, los_degradation),
            baseline_delay_sec=baseline.avg_delay_sec,
            stressed_delay_sec=stressed.avg_delay_sec,
            delay_increase_pct=delay_increase,
            baseline_queue_m=baseline.max_queue_length_m,
            stressed_queue_m=stressed.max_queue_length_m,
            queue_increase_pct=queue_increase,
            capacity_breakdown=breakdown,
            breakdown_threshold_pct=min(breakdown_threshold, 100),
            recommendations=recommendations,
        )
    
    def _generate_recommendations(
        self,
        baseline: QueueResult,
        stressed: QueueResult,
        config: StressTestConfig,
        los_degradation: int,
    ) -> list[str]:
        """Generate recommendations based on stress test results."""
        recommendations = []
        
        if los_degradation >= 2:
            recommendations.append(
                f"LOS drops by {los_degradation} grades under {config.scenario.value} - "
                "consider capacity improvements"
            )
        
        if stressed.v_c_ratio > 0.95:
            recommendations.append(
                f"Operating near capacity (v/c = {stressed.v_c_ratio:.2f}) - "
                "add turn lanes or signal optimization"
            )
        
        if stressed.spillback_risk:
            recommendations.append(
                f"Queue spillback likely ({stressed.max_queue_length_m:.0f}m) - "
                "coordinate with upstream signals"
            )
        
        if config.scenario == StressScenario.INCIDENT:
            if stressed.los_grade in ["E", "F"]:
                recommendations.append(
                    "Incident causes severe degradation - "
                    "develop incident management plan"
                )
        
        if config.scenario == StressScenario.FUTURE_GROWTH:
            if stressed.los_grade in ["D", "E", "F"]:
                recommendations.append(
                    f"LOS degrades to {stressed.los_grade} by year {config.projection_years} - "
                    "plan infrastructure upgrades"
                )
        
        if not recommendations:
            recommendations.append(
                f"Network handles {config.scenario.value} scenario adequately"
            )
        
        return recommendations
    
    def run_all_scenarios(
        self,
        base_params: QueueParameters,
    ) -> dict[StressScenario, StressTestResult]:
        """
        Run all predefined stress scenarios.
        
        Args:
            base_params: Baseline queue parameters
            
        Returns:
            Dict mapping scenarios to results
        """
        results = {}
        
        for scenario in StressScenario:
            results[scenario] = self.run_stress_test(base_params, scenario)
        
        return results
    
    def find_breakdown_point(
        self,
        base_params: QueueParameters,
        max_multiplier: float = 2.0,
        step: float = 0.1,
    ) -> float:
        """
        Find the volume multiplier at which capacity breaks down.
        
        Args:
            base_params: Baseline parameters
            max_multiplier: Maximum multiplier to test
            step: Step size for multiplier
            
        Returns:
            Multiplier at which v/c >= 1.0
        """
        multiplier = 1.0
        
        while multiplier <= max_multiplier:
            config = StressTestConfig(
                scenario=StressScenario.NORMAL,
                volume_multiplier=multiplier,
            )
            
            stressed_params = self._apply_stress(base_params, config)
            result = self.queue_model.calculate_queue(
                stressed_params,
                model=QueueingModel.M_D_1,
            )
            
            if result.v_c_ratio >= 1.0:
                return multiplier
            
            multiplier += step
        
        return max_multiplier  # No breakdown within range
