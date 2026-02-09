"""
AXIOM Urban V2.0 - Braess Paradox gRPC Service Implementation

Implements the BraessService defined in physics.proto.
"""

import logging
import time
from typing import Dict, Tuple

from app.config import get_config
from app.database import get_database
from app.braess_detector import BraessDetector, ParadoxResult

# Import generated protobuf classes
try:
    from app import physics_pb2
    from app import physics_pb2_grpc
except ImportError:
    physics_pb2 = None
    physics_pb2_grpc = None

logger = logging.getLogger(__name__)


class BraessServiceImpl:
    """
    gRPC service implementation for Braess's paradox detection.
    
    Uses Frank-Wolfe algorithm to compute user equilibrium and
    detect cases where capacity improvements worsen network performance.
    """
    
    def __init__(self):
        """Initialize service with configuration."""
        self.config = get_config()
        self.detector = BraessDetector(
            alpha=self.config.bpr_alpha,
            beta=self.config.bpr_beta,
            max_iterations=self.config.frank_wolfe_max_iterations,
            gap_threshold=self.config.frank_wolfe_gap_threshold,
        )
        self.db = get_database()
    
    def DetectParadox(self, request, context):
        """
        Detect Braess's paradox for a proposed capacity improvement.
        
        Args:
            request: ParadoxRequest with job_id and improvement_link_id
            context: gRPC context
        
        Returns:
            ParadoxResponse with analysis results
        """
        start_time = time.time()
        job_id = request.job_id
        improvement_link_id = request.improvement_link_id
        capacity_increase = float(request.capacity_increase or self.config.default_capacity_increase)
        
        logger.info(
            f"Starting Braess detection for job {job_id}, "
            f"link {improvement_link_id}, increase {capacity_increase}x"
        )
        
        try:
            # Get corridor data
            corridor = self.db.get_corridor_by_job(job_id)
            if not corridor:
                return self._create_error_response(
                    job_id, improvement_link_id, "Corridor not found for job"
                )
            
            corridor_id = str(corridor["id"])
            links = self.db.get_links_for_corridor(corridor_id)
            junctions = self.db.get_junctions_for_corridor(corridor_id)
            
            if not links or not junctions:
                return self._create_error_response(
                    job_id, improvement_link_id, "No links or junctions found"
                )
            
            # Verify improvement link exists
            if not any(l["id"] == improvement_link_id for l in links):
                return self._create_error_response(
                    job_id, improvement_link_id,
                    f"Link {improvement_link_id} not found in corridor"
                )
            
            # Generate synthetic demands (or use real OD data if available)
            demands = self.db.generate_synthetic_demands(junctions)
            
            if not demands:
                return self._create_error_response(
                    job_id, improvement_link_id,
                    "Could not generate demand matrix"
                )
            
            # Run paradox detection
            result = self.detector.detect_paradox(
                links=links,
                junctions=junctions,
                demands=demands,
                improvement_link_id=improvement_link_id,
                capacity_increase=capacity_increase,
            )
            
            # Save paradox result to database
            self.db.save_physics_results(job_id, [{
                "link_id": improvement_link_id,
                "paradox_risk": result.paradox_risk,
                "system_cost_delta_pct": result.system_cost_delta_pct,
                "model_version": "Braess-v1.0",
            }])
            
            execution_time = int((time.time() - start_time) * 1000)
            
            logger.info(
                f"Braess detection complete for job {job_id}: "
                f"risk={result.paradox_risk:.2f}, "
                f"recommendation={result.recommendation}, "
                f"{execution_time}ms"
            )
            
            return self._create_paradox_response(
                job_id=job_id,
                result=result,
                execution_time_ms=execution_time,
            )
            
        except Exception as e:
            logger.error(f"Braess detection failed for job {job_id}: {e}")
            return self._create_error_response(
                job_id, improvement_link_id, str(e)
            )
    
    def CalculateEquilibrium(self, request, context):
        """
        Calculate user equilibrium flows for a network.
        
        Args:
            request: EquilibriumRequest with job_id and demands
            context: gRPC context
        
        Returns:
            EquilibriumResponse with equilibrium flows
        """
        start_time = time.time()
        job_id = request.job_id
        
        logger.info(f"Starting equilibrium calculation for job {job_id}")
        
        try:
            # Get corridor data
            corridor = self.db.get_corridor_by_job(job_id)
            if not corridor:
                return self._create_equilibrium_error(
                    job_id, "Corridor not found for job"
                )
            
            corridor_id = str(corridor["id"])
            links = self.db.get_links_for_corridor(corridor_id)
            junctions = self.db.get_junctions_for_corridor(corridor_id)
            
            # Build demands from request or generate synthetic
            if request.demands:
                demands = {
                    (d.origin_junction_id, d.destination_junction_id): d.demand_vph
                    for d in request.demands
                }
            else:
                demands = self.db.generate_synthetic_demands(junctions)
            
            # Build graph and run Frank-Wolfe
            G = self.detector.build_graph_from_links(links, junctions)
            flows, iterations = self.detector.frank_wolfe(G, demands)
            total_cost = self.detector.calculate_system_cost(G)
            
            execution_time = int((time.time() - start_time) * 1000)
            
            return self._create_equilibrium_response(
                job_id=job_id,
                G=G,
                flows=flows,
                total_cost=total_cost,
                iterations=iterations,
                execution_time_ms=execution_time,
            )
            
        except Exception as e:
            logger.error(f"Equilibrium calculation failed for job {job_id}: {e}")
            return self._create_equilibrium_error(job_id, str(e))
    
    def _create_paradox_response(
        self,
        job_id: str,
        result: ParadoxResult,
        execution_time_ms: int,
        error: str = "",
    ):
        """Create ParadoxResponse protobuf message."""
        if physics_pb2 is None:
            return {
                "job_id": job_id,
                "improvement_link_id": result.improvement_link_id,
                "baseline_system_cost": result.baseline_system_cost,
                "improved_system_cost": result.improved_system_cost,
                "system_cost_delta_pct": result.system_cost_delta_pct,
                "paradox_risk": result.paradox_risk,
                "recommendation": result.recommendation,
                "iterations": result.iterations,
                "execution_time_ms": execution_time_ms,
                "error_message": error,
            }
        
        return physics_pb2.ParadoxResponse(
            job_id=job_id,
            improvement_link_id=result.improvement_link_id,
            baseline_system_cost=result.baseline_system_cost,
            improved_system_cost=result.improved_system_cost,
            system_cost_delta_pct=result.system_cost_delta_pct,
            paradox_risk=result.paradox_risk,
            recommendation=result.recommendation,
            iterations=result.iterations,
            execution_time_ms=execution_time_ms,
            error_message=error,
        )
    
    def _create_error_response(
        self,
        job_id: str,
        improvement_link_id: int,
        error: str,
    ):
        """Create error response for paradox detection."""
        if physics_pb2 is None:
            return {
                "job_id": job_id,
                "improvement_link_id": improvement_link_id,
                "error_message": error,
            }
        
        return physics_pb2.ParadoxResponse(
            job_id=job_id,
            improvement_link_id=improvement_link_id,
            error_message=error,
        )
    
    def _create_equilibrium_response(
        self,
        job_id: str,
        G,
        flows: Dict[Tuple[int, int], float],
        total_cost: float,
        iterations: int,
        execution_time_ms: int,
    ):
        """Create EquilibriumResponse protobuf message."""
        link_flows = []
        for (u, v), flow in flows.items():
            if (u, v) in G.edges():
                data = G.edges[u, v]
                link_flows.append({
                    "link_id": data.get("link_id", 0),
                    "flow_vph": flow,
                    "travel_time_min": data.get("weight", 0),
                    "volume_capacity_ratio": flow / max(1, data.get("capacity", 1)),
                })
        
        if physics_pb2 is None:
            return {
                "job_id": job_id,
                "flows": link_flows,
                "total_system_cost": total_cost,
                "iterations": iterations,
                "execution_time_ms": execution_time_ms,
            }
        
        response = physics_pb2.EquilibriumResponse(
            job_id=job_id,
            total_system_cost=total_cost,
            iterations=iterations,
            execution_time_ms=execution_time_ms,
        )
        
        for lf in link_flows:
            response.flows.append(physics_pb2.LinkFlow(
                link_id=lf["link_id"],
                flow_vph=lf["flow_vph"],
                travel_time_min=lf["travel_time_min"],
                volume_capacity_ratio=lf["volume_capacity_ratio"],
            ))
        
        return response
    
    def _create_equilibrium_error(self, job_id: str, error: str):
        """Create error response for equilibrium calculation."""
        if physics_pb2 is None:
            return {"job_id": job_id, "error_message": error}
        
        return physics_pb2.EquilibriumResponse(
            job_id=job_id,
            error_message=error,
        )
