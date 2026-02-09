"""AXIOM Urban V3.0 - Report Service

Canonical report generation service (delegates to ReportGenerationTool).
"""

import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools.report import ReportGenerationTool
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.reports import GeneratedReport

logger = logging.getLogger(__name__)


class ReportService:
    """
    Service to generate and retrieve analysis reports.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def generate_report(self, job_id: UUID) -> GeneratedReport:
        """
        Generate a full report for an analysis job using the agent report tool.
        """
        # Ensure job exists
        job = await self.session.get(AnalysisJob, job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        tool = ReportGenerationTool(self.session)
        result = await tool.execute(job_id=str(job_id), include_html=True)
        if not result.get("success"):
            raise RuntimeError(result.get("error") or "Report generation failed")

        report_result = await self.session.execute(
            select(GeneratedReport).where(GeneratedReport.job_id == job_id)
        )
        report = report_result.scalar_one_or_none()
        if not report:
            raise RuntimeError("Report record not found after generation")

        return report
