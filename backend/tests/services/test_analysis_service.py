"""
Tests for Analysis Service Layer.

TASK-2.2 validation tests.
"""

import pytest
from uuid import uuid4

from app.infrastructure.database.models.jobs import AnalysisJob
from app.application.services.analysis_service import AnalysisService


class TestAnalysisService:
    """Test AnalysisService class."""

    @pytest.mark.asyncio
    async def test_create_job(self, session):
        """
        Test creating an analysis job.
        
        Acceptance Criteria:
        - [ ] create_job returns AnalysisJob with UUID
        """
        service = AnalysisService(session)
        
        job = await service.create_job(
            lat=12.9172,
            lon=77.6412,
            radius_m=500,
        )
        
        assert job is not None
        assert job.id is not None
        assert job.status == "pending"
        assert job.radius_m == 2500

    @pytest.mark.asyncio
    async def test_create_job_with_improvement_link(self, session):
        """Test creating job with proposed improvement link."""
        service = AnalysisService(session)
        
        job = await service.create_job(
            lat=12.9172,
            lon=77.6412,
            radius_m=500,
            proposed_improvement_link_id=42,
        )
        
        assert job.input_params["proposed_improvement_link_id"] == 42

    @pytest.mark.asyncio
    async def test_get_job_by_id(self, session):
        """
        Test getting job by ID.
        
        Acceptance Criteria:
        - [ ] get_job returns job for valid ID
        """
        service = AnalysisService(session)
        
        # Create a job first
        created_job = await service.create_job(
            lat=12.9172,
            lon=77.6412,
            radius_m=500,
        )
        
        # Get the job
        job = await service.get_job(created_job.id)
        
        assert job is not None
        assert job.id == created_job.id

    @pytest.mark.asyncio
    async def test_get_job_not_found(self, session):
        """
        Test getting non-existent job.
        
        Acceptance Criteria:
        - [ ] get_job returns None for non-existent ID
        """
        service = AnalysisService(session)
        
        fake_id = uuid4()
        job = await service.get_job(fake_id)
        
        assert job is None

    @pytest.mark.asyncio
    async def test_update_status_to_running(self, session):
        """
        Test updating job status to running.
        
        Acceptance Criteria:
        - [ ] update_status changes status and sets started_at
        """
        service = AnalysisService(session)
        
        job = await service.create_job(lat=12.9172, lon=77.6412, radius_m=500)
        assert job.started_at is None
        
        updated_job = await service.update_status(job.id, "running")
        
        assert updated_job.status == "running"
        assert updated_job.started_at is not None

    @pytest.mark.asyncio
    async def test_update_status_to_completed(self, session):
        """Test updating job status to completed sets completed_at."""
        service = AnalysisService(session)
        
        job = await service.create_job(lat=12.9172, lon=77.6412, radius_m=500)
        await service.update_status(job.id, "running")
        
        updated_job = await service.update_status(job.id, "completed")
        
        assert updated_job.status == "completed"
        assert updated_job.completed_at is not None

    @pytest.mark.asyncio
    async def test_update_status_to_failed_with_error(self, session):
        """Test updating job status to failed with error message."""
        service = AnalysisService(session)
        
        job = await service.create_job(lat=12.9172, lon=77.6412, radius_m=500)
        
        updated_job = await service.update_status(
            job.id,
            "failed",
            error_message="gRPC timeout",
        )
        
        assert updated_job.status == "failed"
        assert updated_job.error_message == "gRPC timeout"
        assert updated_job.completed_at is not None

    @pytest.mark.asyncio
    async def test_update_status_not_found(self, session):
        """Test updating non-existent job returns None."""
        service = AnalysisService(session)
        
        fake_id = uuid4()
        result = await service.update_status(fake_id, "running")
        
        assert result is None

    @pytest.mark.asyncio
    async def test_list_jobs(self, session):
        """Test listing jobs."""
        service = AnalysisService(session)
        
        # Create multiple jobs
        await service.create_job(lat=12.9172, lon=77.6412, radius_m=500)
        await service.create_job(lat=13.0, lon=77.5, radius_m=1000)
        
        jobs = await service.list_jobs()
        
        assert len(jobs) >= 2

    @pytest.mark.asyncio
    async def test_list_jobs_with_status_filter(self, session):
        """Test listing jobs filtered by status."""
        service = AnalysisService(session)
        
        # Create a job and update its status
        job = await service.create_job(lat=12.9172, lon=77.6412, radius_m=500)
        await service.update_status(job.id, "running")
        
        running_jobs = await service.list_jobs(status="running")
        
        assert all(j.status == "running" for j in running_jobs)

    @pytest.mark.asyncio
    async def test_increment_retry_count(self, session):
        """Test incrementing retry count."""
        service = AnalysisService(session)
        
        job = await service.create_job(lat=12.9172, lon=77.6412, radius_m=500)
        assert job.retry_count == 0
        
        updated_job = await service.increment_retry_count(job.id)
        
        assert updated_job.retry_count == 1
        
        # Increment again
        updated_job = await service.increment_retry_count(job.id)
        assert updated_job.retry_count == 2

