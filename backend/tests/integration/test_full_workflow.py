"""
AXIOM Urban V2.0 - Integration Tests

End-to-end tests covering the full analysis workflow.

Run with: pytest tests/integration/ -v --asyncio-mode=auto
"""

import asyncio
import json
import os
from datetime import datetime
from typing import Any, AsyncGenerator
from uuid import UUID

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.infrastructure.database.session import get_db
from app.infrastructure.database.models.base import Base
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.corridors import Corridor, CorridorJunction, CorridorLink
from app.infrastructure.database.models.physics import PhysicsResult
from app.infrastructure.database.models.reports import AgentThought, GeneratedReport


# Test database URL - uses a separate test database
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://axiom:axiom_secret@localhost:5432/axiom_test"
)

if os.getenv("AXIOM_RUN_DB_TESTS") != "1":
    pytest.skip("Database integration tests disabled (set AXIOM_RUN_DB_TESTS=1).", allow_module_level=True)


@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    """Create test database engine."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    # Drop all tables after tests
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest_asyncio.fixture
async def test_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    async_session = sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def test_client(test_session) -> AsyncGenerator[AsyncClient, None]:
    """Create test HTTP client with database override."""
    
    async def override_get_db():
        yield test_session
    
    app.dependency_overrides[get_db] = override_get_db
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    
    app.dependency_overrides.clear()


# ============================================================================
# Health Check Tests
# ============================================================================

class TestHealthEndpoints:
    """Tests for health check endpoints."""
    
    @pytest.mark.asyncio
    async def test_health_check_returns_status(self, test_client: AsyncClient):
        """Health endpoint returns system status."""
        response = await test_client.get("/api/v1/health")
        
        # May be 200 or 503 depending on Redis availability
        assert response.status_code in (200, 503)
        
        data = response.json()
        assert "status" in data
        assert "database" in data
        assert "version" in data
    
    @pytest.mark.asyncio
    async def test_liveness_probe(self, test_client: AsyncClient):
        """Liveness probe returns 200 when server is running."""
        response = await test_client.get("/api/v1/health/live")
        
        assert response.status_code == 200
        assert response.json()["status"] == "alive"
    
    @pytest.mark.asyncio
    async def test_readiness_probe(self, test_client: AsyncClient):
        """Readiness probe checks database connectivity."""
        response = await test_client.get("/api/v1/health/ready")
        
        # May be 200 or 503 depending on DB availability
        assert response.status_code in (200, 503)
        data = response.json()
        assert "status" in data


# ============================================================================
# Analysis Creation Tests
# ============================================================================

class TestAnalysisCreation:
    """Tests for creating analysis jobs."""
    
    @pytest.mark.asyncio
    async def test_create_analysis_returns_202(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Creating analysis returns 202 Accepted with job_id."""
        response = await test_client.post(
            "/api/v1/analysis",
            json={
                "lat": 12.9172,
                "lon": 77.6412,
                "radius_m": 1500
            }
        )
        
        assert response.status_code == 202
        data = response.json()
        
        assert "job_id" in data
        assert data["status"] == "pending"
        assert "created_at" in data
        assert "estimated_duration_sec" in data
        
        # Verify job was created in database
        job_id = UUID(data["job_id"])
        job = await test_session.get(AnalysisJob, job_id)
        assert job is not None
        assert job.status == "pending"
    
    @pytest.mark.asyncio
    async def test_create_analysis_validates_coordinates(
        self, test_client: AsyncClient
    ):
        """Invalid coordinates return 422 validation error."""
        response = await test_client.post(
            "/api/v1/analysis",
            json={
                "lat": 999,  # Invalid latitude
                "lon": 77.6412,
                "radius_m": 1500
            }
        )
        
        assert response.status_code == 422
        data = response.json()
        assert data["error_code"] == "VALIDATION_ERROR"
    
    @pytest.mark.asyncio
    async def test_create_analysis_validates_radius(
        self, test_client: AsyncClient
    ):
        """Invalid radius returns 422 validation error."""
        response = await test_client.post(
            "/api/v1/analysis",
            json={
                "lat": 12.9172,
                "lon": 77.6412,
                "radius_m": 100  # Too small (min 500)
            }
        )
        
        assert response.status_code == 422
    
    @pytest.mark.asyncio
    async def test_create_multiple_jobs(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Multiple jobs can be created concurrently."""
        responses = await asyncio.gather(*[
            test_client.post(
                "/api/v1/analysis",
                json={"lat": 12.9 + i * 0.01, "lon": 77.6, "radius_m": 1000}
            )
            for i in range(3)
        ])
        
        job_ids = set()
        for response in responses:
            assert response.status_code == 202
            job_ids.add(response.json()["job_id"])
        
        # All job IDs should be unique
        assert len(job_ids) == 3


# ============================================================================
# Analysis Status Tests
# ============================================================================

class TestAnalysisStatus:
    """Tests for checking analysis status."""
    
    @pytest.mark.asyncio
    async def test_get_job_status(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Can retrieve status of existing job."""
        # Create a job
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=1500,
            input_params={"lat": 12.9172, "lon": 77.6412, "radius_m": 1500},
            status="running",
            started_at=datetime.utcnow(),
        )
        test_session.add(job)
        await test_session.commit()
        await test_session.refresh(job)
        
        # Get status
        response = await test_client.get(f"/api/v1/analysis/{job.id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["job_id"] == str(job.id)
        assert data["status"] == "running"
        assert "progress_percent" in data
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_job_returns_404(
        self, test_client: AsyncClient
    ):
        """Non-existent job returns 404."""
        fake_id = "00000000-0000-0000-0000-000000000000"
        response = await test_client.get(f"/api/v1/analysis/{fake_id}")
        
        assert response.status_code == 404
        data = response.json()
        assert data["error_code"] == "ANALYSIS_NOT_FOUND"
    
    @pytest.mark.asyncio
    async def test_status_includes_progress(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Job status includes progress percentage from agent thoughts."""
        # Create a job
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=1500,
            input_params={},
            status="running",
            started_at=datetime.utcnow(),
        )
        test_session.add(job)
        await test_session.commit()
        await test_session.refresh(job)
        
        # Add an agent thought
        thought = AgentThought(
            job_id=job.id,
            step_number=0,
            stage="PHYSICS_BASELINE",
            thought_text="Running LWR analysis",
        )
        test_session.add(thought)
        await test_session.commit()
        
        # Get status
        response = await test_client.get(f"/api/v1/analysis/{job.id}")
        data = response.json()
        
        assert data["current_stage"] == "PHYSICS_BASELINE"
        assert data["progress_percent"] > 0


# ============================================================================
# Analysis Cancellation Tests
# ============================================================================

class TestAnalysisCancellation:
    """Tests for cancelling analysis jobs."""
    
    @pytest.mark.asyncio
    async def test_cancel_pending_job(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Can cancel a pending job."""
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=1500,
            input_params={},
            status="pending",
        )
        test_session.add(job)
        await test_session.commit()
        await test_session.refresh(job)
        
        response = await test_client.delete(f"/api/v1/analysis/{job.id}")
        assert response.status_code == 204
        
        # Verify job was cancelled
        await test_session.refresh(job)
        assert job.status == "failed"
        assert "Cancelled" in job.error_message
    
    @pytest.mark.asyncio
    async def test_cannot_cancel_completed_job(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Cannot cancel a completed job."""
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=1500,
            input_params={},
            status="completed",
            completed_at=datetime.utcnow(),
        )
        test_session.add(job)
        await test_session.commit()
        await test_session.refresh(job)
        
        response = await test_client.delete(f"/api/v1/analysis/{job.id}")
        assert response.status_code == 400


# ============================================================================
# Results Retrieval Tests
# ============================================================================

class TestResultsRetrieval:
    """Tests for retrieving analysis results."""
    
    @pytest.mark.asyncio
    async def test_get_completed_results(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Can retrieve results for completed job."""
        # Create completed job
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=1500,
            input_params={"lat": 12.9172, "lon": 77.6412, "radius_m": 1500},
            status="completed",
            started_at=datetime.utcnow(),
            completed_at=datetime.utcnow(),
        )
        test_session.add(job)
        await test_session.commit()
        await test_session.refresh(job)
        
        # Create corridor
        corridor = Corridor(
            job_id=job.id,
            node_count=10,
            edge_count=15,
            center="POINT(77.6412 12.9172)",
            raw_osm_json={},
        )
        test_session.add(corridor)
        
        # Create report
        report = GeneratedReport(
            job_id=job.id,
            compliance_score=85,
            summary_markdown="Analysis completed successfully.",
            geometry_svgs={"J1": "<svg>...</svg>"},
            recommendations=[
                {"category": "lane", "action": "Widen lane", "priority": "high"}
            ],
        )
        test_session.add(report)
        await test_session.commit()
        
        # Get results
        response = await test_client.get(f"/api/v1/results/{job.id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["job_id"] == str(job.id)
        assert data["compliance_score"] == 85
        assert "summary" in data
        assert "recommendations" in data
        assert "geometry_svgs" in data
    
    @pytest.mark.asyncio
    async def test_results_not_ready_returns_404(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Incomplete job returns 404 for results."""
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=1500,
            input_params={},
            status="running",
        )
        test_session.add(job)
        await test_session.commit()
        await test_session.refresh(job)
        
        response = await test_client.get(f"/api/v1/results/{job.id}")
        assert response.status_code == 404
        
        data = response.json()
        assert data["error_code"] == "RESULTS_NOT_READY"


# ============================================================================
# Agent Thoughts Tests
# ============================================================================

class TestAgentThoughts:
    """Tests for retrieving agent reasoning steps."""
    
    @pytest.mark.asyncio
    async def test_get_thoughts_for_job(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Can retrieve agent thoughts for a job."""
        # Create job
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=1500,
            input_params={},
            status="completed",
        )
        test_session.add(job)
        await test_session.commit()
        await test_session.refresh(job)
        
        # Create thoughts
        for i in range(3):
            thought = AgentThought(
                job_id=job.id,
                step_number=i,
                stage=["INIT", "OSM_FETCH", "PHYSICS_BASELINE"][i],
                thought_text=f"Step {i} reasoning",
                tool_name="test_tool" if i > 0 else None,
                execution_time_ms=100 * (i + 1) if i > 0 else None,
            )
            test_session.add(thought)
        await test_session.commit()
        
        # Get thoughts
        response = await test_client.get(f"/api/v1/thoughts/{job.id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "thoughts" in data
        assert len(data["thoughts"]) == 3
        # Should be ordered by step_number
        assert data["thoughts"][0]["step"] == 0
        assert data["thoughts"][2]["step"] == 2


# ============================================================================
# Error Handling Tests
# ============================================================================

class TestErrorHandling:
    """Tests for error response standardization."""
    
    @pytest.mark.asyncio
    async def test_error_response_format(self, test_client: AsyncClient):
        """All errors follow standard format."""
        # Trigger a 404 error
        response = await test_client.get(
            "/api/v1/analysis/00000000-0000-0000-0000-000000000000"
        )
        
        assert response.status_code == 404
        data = response.json()
        
        # Standard error fields
        assert "detail" in data
        assert "error_code" in data
        assert data["error_code"] == "ANALYSIS_NOT_FOUND"
    
    @pytest.mark.asyncio
    async def test_validation_error_format(self, test_client: AsyncClient):
        """Validation errors include field details."""
        response = await test_client.post(
            "/api/v1/analysis",
            json={"lat": "not-a-number", "lon": 77.6, "radius_m": 1000}
        )
        
        assert response.status_code == 422
        data = response.json()
        
        assert data["error_code"] == "VALIDATION_ERROR"
        assert "errors" in data
    
    @pytest.mark.asyncio
    async def test_invalid_json_returns_error(self, test_client: AsyncClient):
        """Invalid JSON in request returns error."""
        response = await test_client.post(
            "/api/v1/analysis",
            content="not valid json",
            headers={"Content-Type": "application/json"}
        )
        
        assert response.status_code == 422


# ============================================================================
# OpenAPI Documentation Tests
# ============================================================================

class TestOpenAPIDocumentation:
    """Tests for API documentation."""
    
    @pytest.mark.asyncio
    async def test_openapi_json_available(self, test_client: AsyncClient):
        """OpenAPI JSON spec is accessible."""
        response = await test_client.get("/api/openapi.json")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "openapi" in data
        assert "info" in data
        assert "paths" in data
    
    @pytest.mark.asyncio
    async def test_openapi_has_all_endpoints(self, test_client: AsyncClient):
        """OpenAPI spec documents all endpoints."""
        response = await test_client.get("/api/openapi.json")
        data = response.json()
        
        paths = data["paths"]
        
        # Key endpoints should be documented
        assert "/api/v1/analysis" in paths or "/analysis" in paths
        assert "/api/v1/health" in paths or "/health" in paths
    
    @pytest.mark.asyncio
    async def test_swagger_ui_available(self, test_client: AsyncClient):
        """Swagger UI is accessible."""
        response = await test_client.get("/api/docs")
        
        assert response.status_code == 200
        # Should return HTML
        assert "text/html" in response.headers.get("content-type", "")


# ============================================================================
# Performance / Concurrent Access Tests
# ============================================================================

class TestConcurrentAccess:
    """Tests for concurrent request handling."""
    
    @pytest.mark.asyncio
    async def test_concurrent_status_checks(
        self, test_client: AsyncClient, test_session: AsyncSession
    ):
        """Multiple concurrent status checks don't interfere."""
        # Create a job
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=1500,
            input_params={},
            status="running",
        )
        test_session.add(job)
        await test_session.commit()
        await test_session.refresh(job)
        
        # Make 10 concurrent requests
        responses = await asyncio.gather(*[
            test_client.get(f"/api/v1/analysis/{job.id}")
            for _ in range(10)
        ])
        
        # All should succeed
        for response in responses:
            assert response.status_code == 200
            assert response.json()["status"] == "running"
    
    @pytest.mark.asyncio
    async def test_concurrent_job_creation(
        self, test_client: AsyncClient
    ):
        """Multiple concurrent job creations don't conflict."""
        requests_data = [
            {"lat": 12.9 + i * 0.001, "lon": 77.6, "radius_m": 1000}
            for i in range(5)
        ]
        
        responses = await asyncio.gather(*[
            test_client.post("/api/v1/analysis", json=data)
            for data in requests_data
        ])
        
        job_ids = set()
        for response in responses:
            assert response.status_code == 202
            job_ids.add(response.json()["job_id"])
        
        # All should have unique IDs
        assert len(job_ids) == 5
