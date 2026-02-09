"""
AXIOM Urban V3.0 - Baseline Analysis Endpoints

Endpoints for defining and managing baseline traffic analysis jobs.
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.analysis_service import AnalysisService
from app.infrastructure.database.session import get_db

router = APIRouter()


class CreateBaselineRequest(BaseModel):
    """Request model for creating a baseline."""
    
    lat: float = Field(..., ge=-90, le=90, description="Center latitude")
    lon: float = Field(..., ge=-180, le=180, description="Center longitude")
    radius_m: int = Field(500, ge=50, le=1500, description="Search radius in meters")
    document_ids: Optional[list[UUID]] = Field(None, description="List of document UUIDs to fuse")


class BaselineResponse(BaseModel):
    """Response model for baseline creation."""
    
    job_id: UUID
    status: str
    message: str


@router.post("/create", response_model=BaselineResponse)
async def create_baseline(
    request: CreateBaselineRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new baseline analysis job.
    
    Fetches OSM data for the location and optionally fuses extracts
    from provided documents.
    """
    service = AnalysisService(db)
    
    try:
        job = await service.create_baseline(
            lat=request.lat,
            lon=request.lon,
            radius_m=request.radius_m,
            document_ids=request.document_ids
        )
        
        return BaselineResponse(
            job_id=job.id,
            status=job.status,
            message="Baseline analysis initialized successfully"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/run/{job_id}", response_model=BaselineResponse)
async def run_simulation(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Trigger physics simulation for a baseline job.
    """
    service = AnalysisService(db)
    
    try:
        job = await service.run_simulation(job_id)
        
        return BaselineResponse(
            job_id=job.id,
            status=job.status,
            message="Simulation completed successfully"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
