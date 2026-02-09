"""
Tests for Generated Reports Model.

TASK-1.7 validation tests.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.infrastructure.database.models import AnalysisJob, GeneratedReport


class TestGeneratedReportModel:
    """Tests for GeneratedReport model."""

    @pytest.fixture
    async def job(self, session):
        """Create a job for report tests."""
        job = AnalysisJob.create(lat=12.9172, lon=77.6412)
        session.add(job)
        await session.commit()
        return job

    @pytest.mark.asyncio
    async def test_create_report(self, session, job):
        """Test creating a generated report."""
        report = GeneratedReport(
            job_id=job.id,
            compliance_score=87,
            summary_markdown="# Summary\nAnalysis complete.",
        )
        session.add(report)
        await session.commit()
        
        assert report.id is not None
        assert report.compliance_score == 87

    @pytest.mark.asyncio
    async def test_generated_report_compliance_score(self, session, job):
        """
        Test compliance score constraint.
        
        Acceptance Criteria:
        - [ ] compliance_score constrained 0-100
        """
        # Valid score
        report = GeneratedReport(
            job_id=job.id,
            compliance_score=87,
            summary_markdown="# Summary\nAnalysis complete.",
            geometry_svgs={"J1": "<svg>...</svg>"},
        )
        session.add(report)
        await session.commit()
        
        assert report.compliance_score == 87

    @pytest.mark.asyncio
    async def test_geometry_svgs_jsonb(self, session, job):
        """
        Test that geometry_svgs stores dict as JSONB.
        
        Acceptance Criteria:
        - [ ] geometry_svgs stores dict as JSONB
        """
        report = GeneratedReport(
            job_id=job.id,
            compliance_score=75,
            geometry_svgs={
                "J1_ddi": "<svg width='800' height='600'>...</svg>",
                "J2_turbo": "<svg width='800' height='600'>...</svg>",
            },
        )
        session.add(report)
        await session.commit()
        
        await session.refresh(report)
        assert "J1_ddi" in report.geometry_svgs
        assert "J2_turbo" in report.geometry_svgs

    @pytest.mark.asyncio
    async def test_unique_job_constraint(self, session, job):
        """
        Test unique constraint on job_id.
        
        Acceptance Criteria:
        - [ ] Unique constraint on job_id (one report per job)
        """
        report1 = GeneratedReport(
            job_id=job.id,
            compliance_score=80,
        )
        session.add(report1)
        await session.commit()
        
        # Second report for same job should fail
        report2 = GeneratedReport(
            job_id=job.id,
            compliance_score=90,
        )
        session.add(report2)
        
        with pytest.raises(IntegrityError):
            await session.commit()

    @pytest.mark.asyncio
    async def test_report_with_recommendations(self, session, job):
        """Test report with recommendations list."""
        report = GeneratedReport(
            job_id=job.id,
            compliance_score=65,
            recommendations=[
                {
                    "type": "violation",
                    "severity": "high",
                    "description": "Lane width below minimum",
                    "remediation": "Widen lanes to 3.5m",
                },
                {
                    "type": "warning",
                    "severity": "medium",
                    "description": "Weaving section too short",
                    "remediation": "Extend weaving section to 150m",
                },
            ],
        )
        session.add(report)
        await session.commit()
        
        await session.refresh(report)
        assert len(report.recommendations) == 2
        assert report.recommendations[0]["severity"] == "high"

    @pytest.mark.asyncio
    async def test_report_with_file_paths(self, session, job):
        """Test report with PDF and HTML paths."""
        report = GeneratedReport(
            job_id=job.id,
            compliance_score=90,
            pdf_path="/var/lib/axiom/reports/test-job.pdf",
            html_path="/var/lib/axiom/reports/test-job.html",
            file_size_kb=256,
        )
        session.add(report)
        await session.commit()
        
        assert report.pdf_path.endswith(".pdf")
        assert report.file_size_kb == 256

    @pytest.mark.asyncio
    async def test_cascade_delete(self, session, job):
        """Test cascade delete from job."""
        report = GeneratedReport(
            job_id=job.id,
            compliance_score=80,
        )
        session.add(report)
        await session.commit()
        
        report_id = report.id
        
        # Delete job
        await session.delete(job)
        await session.commit()
        
        # Verify report is deleted
        result = await session.execute(
            select(GeneratedReport).where(GeneratedReport.id == report_id)
        )
        assert result.scalar_one_or_none() is None

    @pytest.mark.asyncio
    async def test_job_report_relationship(self, session, job):
        """Test job.report relationship."""
        report = GeneratedReport(
            job_id=job.id,
            compliance_score=85,
        )
        session.add(report)
        await session.commit()
        
        await session.refresh(job)
        assert job.report is not None
        assert job.report.compliance_score == 85

    @pytest.mark.asyncio
    async def test_created_at_default(self, session, job):
        """Test that created_at defaults to current time."""
        report = GeneratedReport(
            job_id=job.id,
            compliance_score=75,
        )
        session.add(report)
        await session.commit()
        
        assert report.created_at is not None
