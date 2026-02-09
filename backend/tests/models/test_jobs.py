"""
AXIOM Urban V2.0 - Analysis Jobs Model Tests

Tests for TASK-1.3: AnalysisJob Model
"""

import pytest
from sqlalchemy import select

from app.infrastructure.database.models import AnalysisJob, JobStatus


class TestAnalysisJobModel:
    """Tests for AnalysisJob model."""

    @pytest.mark.asyncio
    async def test_create_analysis_job(self, session):
        """Test creating an analysis job with factory method."""
        job = AnalysisJob.create(
            lat=12.9172,
            lon=77.6412,
            radius_m=500,
        )
        
        session.add(job)
        await session.commit()
        
        assert job.id is not None
        assert job.status == JobStatus.PENDING.value
        assert job.radius_m == 2500
        assert job.input_params["lat"] == 12.9172
        assert job.input_params["lon"] == 77.6412

    @pytest.mark.asyncio
    async def test_job_status_transitions(self, session):
        """Test job status lifecycle methods."""
        job = AnalysisJob.create(lat=12.9, lon=77.6)
        session.add(job)
        await session.commit()
        
        # Start job
        job.start()
        await session.commit()
        assert job.status == JobStatus.RUNNING.value
        assert job.started_at is not None
        
        # Complete job
        job.complete()
        await session.commit()
        assert job.status == JobStatus.COMPLETED.value
        assert job.completed_at is not None
        assert job.duration_seconds is not None
        assert job.duration_seconds >= 0

    @pytest.mark.asyncio
    async def test_job_failure(self, session):
        """Test marking a job as failed."""
        job = AnalysisJob.create(lat=12.9, lon=77.6)
        session.add(job)
        await session.commit()
        
        job.start()
        job.fail("Test error message")
        await session.commit()
        
        assert job.status == JobStatus.FAILED.value
        assert job.error_message == "Test error message"
        assert job.completed_at is not None

    @pytest.mark.asyncio
    async def test_query_by_status(self, session):
        """Test querying jobs by status."""
        # Create jobs with different statuses
        job1 = AnalysisJob.create(lat=12.9, lon=77.6)
        job2 = AnalysisJob.create(lat=12.8, lon=77.5)
        
        session.add_all([job1, job2])
        await session.commit()
        
        job1.start()
        await session.commit()
        
        # Query pending jobs
        result = await session.execute(
            select(AnalysisJob).where(AnalysisJob.status == JobStatus.PENDING.value)
        )
        pending_jobs = result.scalars().all()
        
        assert len(pending_jobs) == 1
        assert pending_jobs[0].id == job2.id

    @pytest.mark.asyncio
    async def test_job_with_improvement_link(self, session):
        """Test job with proposed improvement link ID."""
        job = AnalysisJob.create(
            lat=12.9172,
            lon=77.6412,
            proposed_improvement_link_id=42,
        )
        
        session.add(job)
        await session.commit()
        
        assert job.input_params["proposed_improvement_link_id"] == 42
