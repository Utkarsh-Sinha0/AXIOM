"""
AXIOM Urban V2.0 - LWR gRPC Service Implementation

Implements the LWRService defined in physics.proto.
"""

import logging
import time
from typing import List

from app.config import get_config
from app.database import get_database
from app.lwr_model import LWRModel, LinkAnalysisResult

# Import generated protobuf classes (will be generated from proto)
try:
    from app import physics_pb2
    from app import physics_pb2_grpc
except ImportError:
    # Stubs not yet generated - provide mock for development
    physics_pb2 = None
    physics_pb2_grpc = None

logger = logging.getLogger(__name__)


class LWRServiceImpl:
    """
    gRPC service implementation for LWR shockwave calculations.
    
    Calculates traffic shockwaves using the Lighthill-Whitham-Richards
    model with Greenshields fundamental diagram.
    """
    
    def __init__(self):
        """Initialize service with configuration."""
        self.config = get_config()
        self.model = LWRModel(
            u_f=self.config.default_free_flow_speed,
            k_jam=self.config.default_jam_density,
            critical_threshold=self.config.critical_shockwave_threshold,
        )
        self.db = get_database()
    
    def CalculateShockwaveBatch(self, request, context):
        """
        Calculate shockwave metrics for all links in a job's corridor.
        
        Args:
            request: JobRequest with job_id
            context: gRPC context
        
        Returns:
            LWRBatchResponse with results
        """
        start_time = time.time()
        job_id = request.job_id
        
        logger.info(f"Starting LWR batch calculation for job {job_id}")
        
        try:
            # Get corridor data
            corridor = self.db.get_corridor_by_job(job_id)
            if not corridor:
                return self._create_error_response(
                    job_id, "Corridor not found for job"
                )
            
            corridor_id = str(corridor["id"])
            links = self.db.get_links_for_corridor(corridor_id)
            
            if not links:
                return self._create_error_response(
                    job_id, "No links found for corridor"
                )
            
            # Prepare link data for analysis
            link_data = []
            for link in links:
                # Estimate flow from AADT or use default
                aadt = link.get("current_aadt") or 10000
                # Convert AADT to peak hour flow (typically 10% of daily)
                flow_in = aadt * 0.1
                
                # Capacity based on lanes and highway type
                lane_count = link.get("lane_count") or 2
                capacity = link.get("capacity_vph") or (lane_count * 1800)
                
                link_data.append({
                    "link_id": link["id"],
                    "flow_in_vph": flow_in,
                    "flow_out_vph": capacity * 0.9,  # Assume 90% of capacity downstream
                    "length_m": link.get("length_m") or 500,
                    "lane_count": lane_count,
                })
            
            # Run LWR analysis
            results = self.model.analyze_batch(link_data)
            critical_ids = self.model.get_critical_links(results)
            
            # Save results to database
            db_results = [
                {
                    "link_id": r.link_id,
                    "wave_speed": r.wave_speed,
                    "density_crit": r.density_critical,
                    "queue_length_m": r.queue_length_m,
                    "cascade_time_min": r.cascade_time_min,
                    "model_version": "LWR-v1.0",
                }
                for r in results
            ]
            self.db.save_physics_results(job_id, db_results)
            
            execution_time = int((time.time() - start_time) * 1000)
            
            logger.info(
                f"LWR analysis complete for job {job_id}: "
                f"{len(results)} links, {len(critical_ids)} critical, "
                f"{execution_time}ms"
            )
            
            # Build response
            return self._create_batch_response(
                job_id=job_id,
                results=results,
                critical_ids=critical_ids,
                execution_time_ms=execution_time,
            )
            
        except Exception as e:
            logger.error(f"LWR calculation failed for job {job_id}: {e}")
            return self._create_error_response(job_id, str(e))
    
    def CalculateShockwave(self, request, context):
        """
        Calculate shockwave for a single link (for testing).
        
        Args:
            request: LinkRequest with link parameters
            context: gRPC context
        
        Returns:
            LinkResult with shockwave metrics
        """
        result = self.model.analyze_link(
            link_id=request.link_id,
            q_in=request.flow_in_vph,
            q_out=request.flow_out_vph,
            length_m=request.length_m,
            lane_count=request.lane_count or 2,
        )
        
        return self._create_link_result(result)
    
    def _create_batch_response(
        self,
        job_id: str,
        results: List[LinkAnalysisResult],
        critical_ids: List[int],
        execution_time_ms: int,
        error: str = "",
    ):
        """Create LWRBatchResponse protobuf message."""
        if physics_pb2 is None:
            # Return dict for testing without protobuf
            return {
                "job_id": job_id,
                "total_links_analyzed": len(results),
                "critical_link_ids": critical_ids,
                "results": [self._result_to_dict(r) for r in results],
                "execution_time_ms": execution_time_ms,
                "error_message": error,
            }
        
        response = physics_pb2.LWRBatchResponse(
            job_id=job_id,
            total_links_analyzed=len(results),
            critical_link_ids=critical_ids,
            execution_time_ms=execution_time_ms,
            error_message=error,
        )
        
        for r in results:
            response.results.append(self._create_link_result(r))
        
        return response
    
    def _create_link_result(self, result: LinkAnalysisResult):
        """Create LinkResult protobuf message."""
        if physics_pb2 is None:
            return self._result_to_dict(result)
        
        return physics_pb2.LinkResult(
            link_id=result.link_id,
            wave_speed=result.wave_speed,
            density_critical=result.density_critical,
            queue_length_m=result.queue_length_m,
            cascade_time_min=result.cascade_time_min,
            is_critical=result.is_critical,
        )
    
    def _create_error_response(self, job_id: str, error: str):
        """Create error response."""
        if physics_pb2 is None:
            return {
                "job_id": job_id,
                "total_links_analyzed": 0,
                "critical_link_ids": [],
                "results": [],
                "execution_time_ms": 0,
                "error_message": error,
            }
        
        return physics_pb2.LWRBatchResponse(
            job_id=job_id,
            total_links_analyzed=0,
            execution_time_ms=0,
            error_message=error,
        )
    
    def _result_to_dict(self, result: LinkAnalysisResult) -> dict:
        """Convert result to dictionary."""
        return {
            "link_id": result.link_id,
            "wave_speed": result.wave_speed,
            "density_critical": result.density_critical,
            "queue_length_m": result.queue_length_m,
            "cascade_time_min": result.cascade_time_min,
            "is_critical": result.is_critical,
        }
