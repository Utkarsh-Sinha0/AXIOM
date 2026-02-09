"""
AXIOM Urban V3.0 - Optimization Endpoints

Endpoints for retrieving optimization recommendations.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.optimization_service import OptimizationService
from app.infrastructure.database.session import get_db

router = APIRouter()


class DesignMatchResponse(BaseModel):
    """Response model for a design recommendation."""
    
    design_id: str
    design_name: str
    match_score: float
    reasons: List[str]
    modifications_needed: List[str]


@router.post("/recommend/{junction_id}", response_model=List[DesignMatchResponse])
async def recommend_junction_designs(
    junction_id: int,
    top_n: int = 3,
    db: AsyncSession = Depends(get_db),
):
    """
    Get recommended designs for a specific junction based on traffic data.
    """
    service = OptimizationService(db)
    
    try:
        matches = await service.recommend_designs(junction_id, top_n)
        
        response = []
        for match in matches:
            response.append(DesignMatchResponse(
                design_id=match.design.id,
                design_name=match.design.name,
                match_score=match.match_score,
                reasons=match.match_reasons,
                modifications_needed=match.modifications_needed
            ))
            
        return response
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
