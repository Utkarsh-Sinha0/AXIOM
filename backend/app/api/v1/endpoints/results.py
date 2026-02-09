"""
Compatibility results endpoint for legacy app.api.v1 import paths.
"""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.schemas.results import AnalysisResultsResponse
from app.infrastructure.database.session import get_db
from app.interfaces.api.v1.endpoints import results as interface_results

router = APIRouter(tags=["results"])


@router.get(
    "/{job_id}",
    response_model=AnalysisResultsResponse,
    summary="Get analysis results",
)
async def get_results(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Proxy to the primary results implementation."""
    return await interface_results.get_results(job_id, db)


@router.get("/{job_id}/pdf")
async def get_pdf_info(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Proxy to the primary PDF info implementation."""
    return await interface_results.get_pdf_info(job_id, db)
