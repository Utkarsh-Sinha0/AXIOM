"""
AXIOM Urban V3.0 - Queue Service gRPC Implementation

Sprint 3 Task S3-T6: gRPC service for queue model calculations.
"""

import logging
from typing import Optional

from app.queue_model import QueueModel, QueueParameters, QueueingModel

logger = logging.getLogger(__name__)


class QueueServiceImpl:
    """
    gRPC service implementation for queue calculations.
    
    Exposes HCM-based queue length models via gRPC.
    """
    
    def __init__(self, spillback_threshold_m: float = 150.0):
        """
        Initialize queue service.
        
        Args:
            spillback_threshold_m: Default spillback threshold
        """
        self.queue_model = QueueModel(spillback_threshold_m=spillback_threshold_m)
        logger.info("QueueService initialized")
    
    def CalculateQueue(self, request, context):
        """
        Calculate queue metrics for a signalized intersection approach.
        
        Args:
            request: QueueRequest protobuf message
            context: gRPC context
            
        Returns:
            QueueResponse protobuf message
        """
        try:
            from app import physics_pb2
            
            # Parse model type
            model_str = request.model if request.model else "M_D_1"
            try:
                model = QueueingModel(model_str)
            except ValueError:
                model = QueueingModel.M_D_1
            
            # Create parameters
            params = QueueParameters(
                arrival_rate_vph=request.arrival_rate_vph,
                service_rate_vph=request.service_rate_vph,
                red_time_sec=request.red_time_sec,
                cycle_time_sec=request.cycle_time_sec,
                num_lanes=request.num_lanes or 1,
                avg_vehicle_length_m=request.avg_vehicle_length_m or 6.0,
            )
            
            # Calculate queue
            result = self.queue_model.calculate_queue(params, model)
            
            return physics_pb2.QueueResponse(
                v_c_ratio=result.v_c_ratio,
                max_queue_length_veh=result.max_queue_length_veh,
                max_queue_length_m=result.max_queue_length_m,
                avg_delay_sec=result.avg_delay_sec,
                los_grade=result.los_grade,
                spillback_risk=result.spillback_risk,
                model_used=result.model_used.value,
                error_message="",
            )
            
        except Exception as e:
            logger.error(f"Queue calculation failed: {e}")
            from app import physics_pb2
            return physics_pb2.QueueResponse(
                error_message=str(e),
            )
    
    def DetectSpillback(self, request, context):
        """
        Detect spillback risk for a queue.
        
        Args:
            request: SpillbackRequest protobuf message
            context: gRPC context
            
        Returns:
            SpillbackResponse protobuf message
        """
        try:
            from app import physics_pb2
            from app.queue_model import QueueResult
            
            # Create a minimal result for spillback detection
            class MinimalResult:
                max_queue_length_m = request.max_queue_length_m
            
            spillback = self.queue_model.detect_spillback(
                MinimalResult(),
                available_storage_m=request.available_storage_m,
            )
            
            return physics_pb2.SpillbackResponse(
                spillback_occurs=spillback["spillback_occurs"],
                overflow_m=spillback.get("overflow_m", 0.0),
                error_message="",
            )
            
        except Exception as e:
            logger.error(f"Spillback detection failed: {e}")
            from app import physics_pb2
            return physics_pb2.SpillbackResponse(
                spillback_occurs=False,
                overflow_m=0.0,
                error_message=str(e),
            )
