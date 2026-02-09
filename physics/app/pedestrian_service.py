"""
AXIOM Urban V3.0 - Pedestrian Service gRPC Implementation

Sprint 3 Task S3-T6: gRPC service for pedestrian and NMT calculations.
"""

import logging
from typing import Optional

from app.pedestrian_model import PedestrianModel, PedestrianParameters

logger = logging.getLogger(__name__)


class PedestrianServiceImpl:
    """
    gRPC service implementation for pedestrian calculations.
    
    Exposes pedestrian crossing and LOS models via gRPC.
    """
    
    def __init__(self):
        """Initialize pedestrian service."""
        self.ped_model = PedestrianModel()
        logger.info("PedestrianService initialized")
    
    def CalculateCrossingTime(self, request, context):
        """
        Calculate pedestrian crossing requirements.
        
        Args:
            request: PedestrianRequest protobuf message
            context: gRPC context
            
        Returns:
            PedestrianResponse protobuf message
        """
        try:
            from app import physics_pb2
            
            # Create parameters
            params = PedestrianParameters(
                crossing_distance_m=request.crossing_distance_m,
                pedestrian_speed_m_s=request.pedestrian_speed_m_s or 1.2,
                startup_time_sec=request.startup_time_sec or 3.0,
                clearance_time_sec=request.clearance_time_sec or 0.0,
            )
            
            # Calculate crossing time
            result = self.ped_model.calculate_crossing_time(params)
            
            return physics_pb2.PedestrianResponse(
                min_green_time_sec=result.min_green_time_sec,
                flashing_dont_walk_sec=result.flashing_dont_walk_sec,
                total_ped_phase_sec=result.total_ped_phase_sec,
                error_message="",
            )
            
        except Exception as e:
            logger.error(f"Pedestrian crossing calculation failed: {e}")
            from app import physics_pb2
            return physics_pb2.PedestrianResponse(
                error_message=str(e),
            )
    
    def CalculatePedestrianLOS(self, request, context):
        """
        Calculate pedestrian Level of Service.
        
        Args:
            request: PedestrianLOSRequest protobuf message
            context: gRPC context
            
        Returns:
            PedestrianLOSResponse protobuf message
        """
        try:
            from app import physics_pb2
            
            # Calculate LOS based on flow rate or space per pedestrian
            if request.pedestrian_space_m2 > 0:
                los_result = self.ped_model.calculate_los_by_space(
                    request.pedestrian_space_m2
                )
            else:
                los_result = self.ped_model.calculate_los_by_flow(
                    request.flow_rate_ped_min_m,
                    request.walkway_width_m,
                )
            
            return physics_pb2.PedestrianLOSResponse(
                los_grade=los_result.los_grade,
                space_per_ped_m2=los_result.space_per_ped_m2,
                delay_sec=los_result.delay_sec,
                error_message="",
            )
            
        except Exception as e:
            logger.error(f"Pedestrian LOS calculation failed: {e}")
            from app import physics_pb2
            return physics_pb2.PedestrianLOSResponse(
                error_message=str(e),
            )
