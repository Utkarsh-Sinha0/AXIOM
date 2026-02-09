"""
Tests for Thoughts API Endpoint.

TASK-2.5 validation tests.
"""

import pytest
from datetime import datetime
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock
from uuid import uuid4

from app.main import app
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.reports import AgentThought
from app.infrastructure.database.session import get_db


class TestGetThoughtsEndpoint:
    """Tests for GET /api/v1/thoughts/{job_id} endpoint."""

    @pytest.mark.asyncio
    async def test_get_thoughts_empty(self, session):
        """
        Test getting thoughts for job with no thoughts.
        
        Acceptance Criteria:
        - [ ] Returns empty list for job with no thoughts
        """
        # Create a job first
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=500,
            input_params={"lat": 12.9172, "lon": 77.6412},
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
        
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(f"/api/v1/thoughts/{job.id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["job_id"] == str(job.id)
        assert data["thoughts"] == []
        assert data["total_count"] == 0

    @pytest.mark.asyncio
    async def test_get_thoughts_with_data(self, session):
        """
        Test getting thoughts for job with thoughts.
        
        Acceptance Criteria:
        - [ ] Returns thoughts ordered by step_number
        - [ ] Includes tool_input and tool_output as JSON
        """
        # Create job
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=500,
            input_params={"lat": 12.9172, "lon": 77.6412},
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
        
        # Add thoughts
        for i in range(5):
            thought = AgentThought(
                job_id=job.id,
                step_number=i,
                stage="PHYSICS_BASELINE",
                thought_text=f"Step {i} description",
                tool_name="calculate_lwr_shockwaves" if i > 0 else None,
                tool_input={"job_id": str(job.id)} if i > 0 else None,
                tool_output={"result": f"output_{i}"} if i > 0 else None,
                execution_time_ms=100 * i if i > 0 else None,
            )
            session.add(thought)
        await session.commit()
        
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(f"/api/v1/thoughts/{job.id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert len(data["thoughts"]) == 5
        assert data["total_count"] == 5
        
        # Check ordering
        steps = [t["step"] for t in data["thoughts"]]
        assert steps == [0, 1, 2, 3, 4]
        
        # Check first thought (INIT - no tool)
        assert data["thoughts"][0]["step"] == 0
        assert data["thoughts"][0]["thought_text"] == "Step 0 description"
        assert data["thoughts"][0]["tool_name"] is None
        
        # Check thought with tool
        assert data["thoughts"][1]["tool_name"] == "calculate_lwr_shockwaves"
        assert data["thoughts"][1]["tool_input"] == {"job_id": str(job.id)}
        assert data["thoughts"][1]["tool_output"]["result"] == "output_1"

    @pytest.mark.asyncio
    async def test_get_thoughts_not_found(self):
        """
        Test getting thoughts for non-existent job.
        
        Should return 404.
        """
        fake_id = "00000000-0000-0000-0000-000000000000"

        mock_session = AsyncMock()
        mock_session.get.return_value = None

        async def get_db_override():
            yield mock_session

        app.dependency_overrides[get_db] = get_db_override
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(f"/api/v1/thoughts/{fake_id}")
        app.dependency_overrides.clear()

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_thoughts_invalid_uuid(self):
        """Test getting thoughts with invalid UUID format."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/thoughts/not-a-uuid")
        
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_thoughts_include_timestamp(self, session):
        """Test that thoughts include timestamp."""
        # Create job
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=500,
            input_params={"lat": 12.9172, "lon": 77.6412},
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
        
        # Add a thought
        thought = AgentThought(
            job_id=job.id,
            step_number=0,
            stage="INIT",
            thought_text="Starting analysis",
        )
        session.add(thought)
        await session.commit()
        
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(f"/api/v1/thoughts/{job.id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "timestamp" in data["thoughts"][0]
        # Timestamp should be a valid ISO format string
        assert data["thoughts"][0]["timestamp"] is not None
