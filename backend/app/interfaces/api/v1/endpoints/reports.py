"""
AXIOM Urban V3.0 - Report Endpoints

Endpoints for generating and retrieving analysis reports.
"""

import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.report_service import ReportService
from app.application.services.report_storage import ReportStorage
from app.infrastructure.database.session import get_db

router = APIRouter()


class ReportResponse(BaseModel):
    """Response model for report generation."""
    
    job_id: UUID
    compliance_score: int
    html_url: str
    pdf_url: str
    message: str


@router.post("/generate/{job_id}", response_model=ReportResponse)
async def generate_report(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Generate a comprehensive analysis report for a completed job.
    """
    service = ReportService(db)
    
    try:
        report = await service.generate_report(job_id)
        storage = ReportStorage()
        pdf_url = storage.get_public_url(job_id)
        html_url = f"/static/reports/{job_id}.html"

        return ReportResponse(
            job_id=report.job_id,
            compliance_score=report.compliance_score,
            html_url=html_url,
            pdf_url=pdf_url,
            message="Report generated successfully"
        )
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/download/{job_id}")
async def download_report(
    job_id: UUID, 
    format: str = "html",
    db: AsyncSession = Depends(get_db)
):
    """
    Download the generated report.
    """
    storage = ReportStorage()

    if format.lower() == "pdf":
        file_path = await storage.get_report_path(job_id)
        filename = f"{job_id}.pdf"
        media_type = "application/pdf"
    else:
        file_path = os.path.join(storage.base_dir, f"{job_id}.html")
        filename = f"{job_id}.html"
        media_type = "text/html"

    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Report not found. Generate it first.")

    return FileResponse(
        path=file_path,
        filename=filename,
        media_type=media_type,
    )
