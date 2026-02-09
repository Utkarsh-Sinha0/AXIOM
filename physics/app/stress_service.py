"""
AXIOM Urban V3.0 - Stress Test Service gRPC Implementation

Sprint 3 Task S3-T6: gRPC service for stress testing calculations.
"""

import logging
from typing import Optional

from app.stress_test import (
    StressTestRunner,
    StressScenario,
    StressTestConfig,
)
from app.queue_model import QueueParameters

logger = logging.getLogger(__name__)


# Mapping from proto enum to Python enum
PROTO_SCENARIO_MAP = {
    0: StressScenario.NORMAL,
    1: StressScenario.PEAK_HOUR,
    2: StressScenario.EXTREME_PEAK,
    3: StressScenario.EVENT,
    4: StressScenario.INCIDENT,
    5: StressScenario.FUTURE_GROWTH,
}


class StressTestServiceImpl:
    """
    gRPC service implementation for stress testing.
    
    Exposes peak load stress testing via gRPC.
    """
    
    def __init__(self):
        """Initialize stress test service."""
        self.runner = StressTestRunner()
        logger.info("StressTestService initialized")
    
    def _params_from_request(self, request) -> QueueParameters:
        """Convert request to QueueParameters."""
        return QueueParameters(
            arrival_rate_vph=request.arrival_rate_vph,
            service_rate_vph=request.service_rate_vph,
            red_time_sec=request.red_time_sec,
            cycle_time_sec=request.cycle_time_sec,
            num_lanes=request.num_lanes or 1,
        )
    
    def _scenario_from_proto(self, proto_scenario: int) -> StressScenario:
        """Convert proto enum to Python enum."""
        return PROTO_SCENARIO_MAP.get(proto_scenario, StressScenario.NORMAL)
    
    def _result_to_proto(self, result, physics_pb2):
        """Convert StressTestResult to proto response."""
        # Map scenario back to proto enum
        scenario_map_reverse = {v: k for k, v in PROTO_SCENARIO_MAP.items()}
        proto_scenario = scenario_map_reverse.get(result.scenario, 0)
        
        return physics_pb2.StressTestResponse(
            scenario=proto_scenario,
            baseline_los=result.baseline_los,
            stressed_los=result.stressed_los,
            los_degradation=result.los_degradation,
            baseline_delay_sec=result.baseline_delay_sec,
            stressed_delay_sec=result.stressed_delay_sec,
            delay_increase_pct=result.delay_increase_pct,
            baseline_queue_m=result.baseline_queue_m,
            stressed_queue_m=result.stressed_queue_m,
            queue_increase_pct=result.queue_increase_pct,
            capacity_breakdown=result.capacity_breakdown,
            breakdown_threshold_pct=result.breakdown_threshold_pct,
            recommendations=result.recommendations,
            error_message="",
        )
    
    def RunStressTest(self, request, context):
        """
        Run stress test for a specific scenario.
        
        Args:
            request: StressTestRequest protobuf message
            context: gRPC context
            
        Returns:
            StressTestResponse protobuf message
        """
        try:
            from app import physics_pb2
            
            # Parse parameters
            params = self._params_from_request(request)
            scenario = self._scenario_from_proto(request.scenario)
            
            # Check for custom config
            custom_config = None
            if request.volume_multiplier > 0 or request.capacity_reduction > 0:
                custom_config = StressTestConfig(
                    scenario=scenario,
                    volume_multiplier=request.volume_multiplier or 1.0,
                    capacity_reduction=request.capacity_reduction or 0.0,
                    peak_hour_factor=request.peak_hour_factor or 0.92,
                    projection_years=request.projection_years or 0,
                )
            
            # Run stress test
            result = self.runner.run_stress_test(
                params,
                scenario,
                custom_config=custom_config,
            )
            
            return self._result_to_proto(result, physics_pb2)
            
        except Exception as e:
            logger.error(f"Stress test failed: {e}")
            from app import physics_pb2
            return physics_pb2.StressTestResponse(
                error_message=str(e),
            )
    
    def RunAllScenarios(self, request, context):
        """
        Run all predefined stress scenarios.
        
        Args:
            request: StressAllRequest protobuf message
            context: gRPC context
            
        Returns:
            StressAllResponse protobuf message
        """
        try:
            from app import physics_pb2
            
            # Parse parameters
            params = self._params_from_request(request)
            
            # Run all scenarios
            results = self.runner.run_all_scenarios(params)
            
            # Convert to proto
            proto_results = [
                self._result_to_proto(result, physics_pb2)
                for result in results.values()
            ]
            
            return physics_pb2.StressAllResponse(
                results=proto_results,
                error_message="",
            )
            
        except Exception as e:
            logger.error(f"Run all scenarios failed: {e}")
            from app import physics_pb2
            return physics_pb2.StressAllResponse(
                error_message=str(e),
            )
    
    def FindBreakdownPoint(self, request, context):
        """
        Find the capacity breakdown point.
        
        Args:
            request: BreakdownRequest protobuf message
            context: gRPC context
            
        Returns:
            BreakdownResponse protobuf message
        """
        try:
            from app import physics_pb2
            
            # Parse parameters
            params = self._params_from_request(request)
            
            # Find breakdown point
            breakdown_mult = self.runner.find_breakdown_point(
                params,
                max_multiplier=request.max_multiplier or 2.0,
                step=request.step or 0.1,
            )
            
            return physics_pb2.BreakdownResponse(
                breakdown_multiplier=breakdown_mult,
                error_message="",
            )
            
        except Exception as e:
            logger.error(f"Find breakdown point failed: {e}")
            from app import physics_pb2
            return physics_pb2.BreakdownResponse(
                breakdown_multiplier=0.0,
                error_message=str(e),
            )
