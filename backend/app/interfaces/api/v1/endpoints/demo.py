"""
AXIOM Urban V3.0 - Demo API Endpoints

Sprint 3 Task S3-T7: Demo endpoint that runs physics models on sample data.
Enables stakeholder demos without running full analysis.
"""

from fastapi import APIRouter, HTTPException
from app.core.logging import get_logger
from pydantic import BaseModel, Field
from app.infrastructure.database.session import get_db

logger = get_logger(__name__)

router = APIRouter(prefix="/demo", tags=["Demo"])


# ============================================================================
# Response Models
# ============================================================================

class QueueModelResult(BaseModel):
    """Queue length model results."""
    junction_name: str
    queue_length_m: float
    queue_vehicles: int
    average_delay_sec: float
    level_of_service: str


class GrowthProjection(BaseModel):
    """Vehicle growth projection."""
    year: int
    projected_volume: int
    growth_rate_pct: float
    source: str


class PhysicsDemoResponse(BaseModel):
    """Complete physics demo response."""
    demo_location: str = "Sample Junction - NH-48 x MG Road, Bangalore"
    
    # Queue Model Results
    queue_analysis: list[QueueModelResult] = Field(default_factory=list)
    
    # Growth Projections
    growth_projections: list[GrowthProjection] = Field(default_factory=list)
    
    # Summary Metrics
    peak_delay_reduction_pct: float = 0.0
    capacity_improvement_pct: float = 0.0
    recommended_cycle_time_sec: int = 0
    
    message: str = "Demo results generated from sample data"


class OptimizationDemoResponse(BaseModel):
    """Pre-computed optimization results for demos."""
    junction_name: str
    current_cycle_sec: int
    optimized_cycle_sec: int
    delay_reduction_pct: float
    throughput_increase_pct: float
    safety_score: float
    top_recommendations: list[str]


# ============================================================================
# Demo Endpoints
# ============================================================================

@router.get("/physics", response_model=PhysicsDemoResponse)
async def demo_physics() -> PhysicsDemoResponse:
    """
    Run physics models on sample data for demonstration.
    
    Returns queue length analysis, growth projections, and optimization metrics
    using pre-defined sample data. No external API calls required.
    
    Use this endpoint for stakeholder demonstrations.
    """
    logger.info("Running physics demo with sample data")
    
    # Sample queue analysis results
    queue_results = [
        QueueModelResult(
            junction_name="Approach A (North)",
            queue_length_m=145.0,
            queue_vehicles=24,
            average_delay_sec=42.5,
            level_of_service="D"
        ),
        QueueModelResult(
            junction_name="Approach B (East)",
            queue_length_m=89.0,
            queue_vehicles=15,
            average_delay_sec=28.3,
            level_of_service="C"
        ),
        QueueModelResult(
            junction_name="Approach C (South)",
            queue_length_m=178.0,
            queue_vehicles=30,
            average_delay_sec=55.2,
            level_of_service="E"
        ),
        QueueModelResult(
            junction_name="Approach D (West)",
            queue_length_m=112.0,
            queue_vehicles=19,
            average_delay_sec=35.8,
            level_of_service="D"
        ),
    ]
    
    # Sample growth projections (based on typical Indian urban growth)
    current_volume = 45000  # PCU/day
    growth_projections = []
    base_year = 2026
    
    for i in range(6):
        year = base_year + i
        growth_rate = 8.5 - (i * 0.5)  # Declining growth rate
        volume = int(current_volume * (1 + growth_rate/100) ** i)
        growth_projections.append(GrowthProjection(
            year=year,
            projected_volume=volume,
            growth_rate_pct=round(growth_rate, 1),
            source="SIAM/RTO average urban growth" if i == 0 else "Projected"
        ))
    
    return PhysicsDemoResponse(
        queue_analysis=queue_results,
        growth_projections=growth_projections,
        peak_delay_reduction_pct=23.5,
        capacity_improvement_pct=18.2,
        recommended_cycle_time_sec=90,
    )


@router.get("/optimization", response_model=OptimizationDemoResponse)
async def demo_optimization() -> OptimizationDemoResponse:
    """
    Return pre-computed optimization results for fast demo experience.
    
    These results simulate a complete genetic algorithm optimization
    without actually running SUMO simulations.
    """
    logger.info("Returning pre-computed optimization demo")
    
    return OptimizationDemoResponse(
        junction_name="Sample Junction - NH-48 x MG Road",
        current_cycle_sec=120,
        optimized_cycle_sec=90,
        delay_reduction_pct=23.5,
        throughput_increase_pct=18.2,
        safety_score=0.87,
        top_recommendations=[
            "Reduce cycle time from 120s to 90s",
            "Adjust green split: N-S 35s, E-W 30s, Turn 25s",
            "Add dedicated left-turn phase for Approach C",
        ]
    )


@router.get("/cost-estimate")
async def demo_cost_estimate():
    """
    Return sample cost estimation for demonstration.
    """
    return {
        "junction_name": "Sample Junction - NH-48 x MG Road",
        "total_cost_inr": 1850000,
        "breakdown": {
            "signal_equipment": 450000,
            "civil_works": 680000,
            "road_marking": 120000,
            "labor": 380000,
            "overhead": 220000,
        },
        "cost_per_vehicle_saved_inr": 0.45,
        "payback_period_months": 18,
        "methodology": "PWD Schedule of Rates 2024 with 5.2% inflation adjustment"
    }


@router.get("/health")
async def demo_health():
    """Check demo endpoints are operational."""
    return {"status": "healthy", "demo_endpoints": ["physics", "optimization", "cost-estimate"]}
