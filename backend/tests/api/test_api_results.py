"""
AXIOM Urban V2.0 - Results API Tests

Tests for the results API endpoint.
"""

import uuid
from datetime import datetime

import pytest
from httpx import AsyncClient, ASGITransport
import pytest_asyncio
from unittest.mock import AsyncMock, Mock

from app.main import app
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.reports import GeneratedReport
from app.infrastructure.database.session import get_db


@pytest.fixture
def mock_session() -> AsyncMock:
    """Provide an async mock session for dependency overrides."""
    return AsyncMock()


@pytest_asyncio.fixture
async def client(mock_session: AsyncMock) -> AsyncClient:
    """Async test client with database dependency override."""
    async def get_db_override():
        yield mock_session

    app.dependency_overrides[get_db] = get_db_override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


class TestResultsEndpoint:
    """Tests for GET /api/v1/results/{job_id} endpoint."""
    
    @pytest.fixture
    def mock_completed_job(self):
        """Create a mock completed job."""
        job = Mock(spec=AnalysisJob)
        job.id = uuid.uuid4()
        job.status = "completed"
        job.input_params = {"lat": 12.9172, "lon": 77.6412, "radius_m": 500}
        job.started_at = datetime.utcnow()
        job.completed_at = datetime.utcnow()
        return job
    
    @pytest.fixture
    def mock_report(self, mock_completed_job):
        """Create a mock generated report."""
        report = Mock(spec=GeneratedReport)
        report.id = uuid.uuid4()
        report.job_id = mock_completed_job.id
        report.compliance_score = 87
        report.summary_markdown = "Test summary for the analysis."
        report.recommendations = [
            {"priority": "high", "category": "IRC:106", "rule": "lane_width", 
             "issue": "Lane too narrow", "action": "Widen lane"}
        ]
        report.geometry_svgs = {"J1": "<svg>test</svg>"}
        report.pdf_path = "/var/lib/axiom/reports/test.pdf"
        report.created_at = datetime.utcnow()
        return report
    
    @pytest.mark.asyncio
    async def test_get_results_success(self, client, mock_session, mock_completed_job, mock_report):
        """Test successful results retrieval."""
        mock_session.get.return_value = mock_completed_job

        report_result = Mock()
        report_result.scalar_one_or_none = Mock(return_value=mock_report)

        corridor_result = Mock()
        corridor_result.scalar_one_or_none = Mock(return_value=None)

        critical_result = Mock()
        critical_result.scalars.return_value.all.return_value = []
        critical_result.scalar_one_or_none = Mock(return_value=None)

        links_result = Mock()
        links_result.scalars.return_value.all.return_value = []

        braess_result = Mock()
        braess_result.scalar_one_or_none = Mock(return_value=None)

        mock_session.execute.side_effect = [
            report_result,
            corridor_result,
            critical_result,
            links_result,
            braess_result,
        ]

        response = await client.get(f"/api/v1/results/{mock_completed_job.id}")

        assert response.status_code == 200
        data = response.json()
        assert data["job_id"] == str(mock_completed_job.id)
        assert data["compliance_score"] == mock_report.compliance_score
        assert data["pdf_url"].endswith(".pdf")
    
    @pytest.mark.asyncio
    async def test_get_results_job_not_found(self, client, mock_session):
        """Test 404 for non-existent job."""
        mock_session.get.return_value = None
        mock_session.execute = AsyncMock()

        fake_id = uuid.uuid4()
        response = await client.get(f"/api/v1/results/{fake_id}")
        
        assert response.status_code == 404
    
    @pytest.mark.asyncio
    async def test_get_results_invalid_uuid(self, client):
        """Test 422 for invalid UUID."""
        response = await client.get("/api/v1/results/not-a-uuid")
        
        assert response.status_code == 422


class TestResultsResponseFormat:
    """Tests for results response format."""
    
    def test_critical_link_model(self):
        """Test CriticalLink response model."""
        from app.application.schemas.results import CriticalLink
        
        link = CriticalLink(
            link_id=1,
            highway_type="primary",
            shockwave_speed=-20.5,
            cascade_time_min=2.5,
            geojson={"type": "LineString", "coordinates": [[77.6, 12.9], [77.7, 13.0]]}
        )
        
        assert link.link_id == 1
        assert link.shockwave_speed == -20.5
        assert link.geojson["type"] == "LineString"
    
    def test_braess_analysis_model(self):
        """Test BraessAnalysis response model."""
        from app.application.schemas.results import BraessAnalysis
        
        analysis = BraessAnalysis(
            improvement_link_id=5,
            paradox_risk=0.75,
            system_cost_delta_pct=5.2,
            recommendation="ABORT"
        )
        
        assert analysis.paradox_risk == 0.75
        assert analysis.recommendation == "ABORT"
    
    def test_braess_analysis_validation(self):
        """Test BraessAnalysis validation."""
        from app.application.schemas.results import BraessAnalysis
        from pydantic import ValidationError
        
        # Valid range
        analysis = BraessAnalysis(
            improvement_link_id=1,
            paradox_risk=0.5,
            system_cost_delta_pct=0.0,
            recommendation="CAUTION"
        )
        assert analysis.paradox_risk == 0.5
        
        # Invalid range should fail
        with pytest.raises(ValidationError):
            BraessAnalysis(
                improvement_link_id=1,
                paradox_risk=1.5,  # > 1
                system_cost_delta_pct=0.0,
                recommendation="PROCEED"
            )
    
    def test_recommendation_model(self):
        """Test Recommendation response model."""
        from app.application.schemas.results import Recommendation
        
        rec = Recommendation(
            type="signal_optimization",
            severity="high",
            description="Install coordinated signals",
            irc_clause="IRC:119 Section 4.2"
        )
        
        assert rec.type == "signal_optimization"
        assert rec.irc_clause == "IRC:119 Section 4.2"
    
    def test_analysis_results_response(self):
        """Test full AnalysisResultsResponse model."""
        from app.application.schemas.results import AnalysisResultsResponse, CriticalLink
        
        response = AnalysisResultsResponse(
            job_id=uuid.uuid4(),
            summary="Test analysis summary.",
            compliance_score=85,
            critical_links=[
                CriticalLink(
                    link_id=1,
                    highway_type="primary",
                    shockwave_speed=-22.0,
                    cascade_time_min=3.0,
                    geojson={"type": "LineString", "coordinates": []}
                )
            ],
            recommendations=[],
            geometry_svgs={},
            pdf_url="/static/reports/test.pdf",
            created_at=datetime.utcnow()
        )
        
        assert response.compliance_score == 85
        assert len(response.critical_links) == 1
        assert response.pdf_url.endswith(".pdf")


class TestPDFInfoEndpoint:
    """Tests for PDF info endpoint."""
    
    @pytest.mark.asyncio
    async def test_get_pdf_info_not_found(self, client, mock_session):
        """Test 404 for non-existent PDF."""
        mock_job = Mock(spec=AnalysisJob)
        mock_job.id = uuid.uuid4()
        mock_session.get.return_value = mock_job

        report_result = Mock()
        report_result.scalar_one_or_none = Mock(return_value=None)
        mock_session.execute.return_value = report_result

        response = await client.get(f"/api/v1/results/{mock_job.id}/pdf")

        assert response.status_code == 404


class TestSVGDownloadEndpoint:
    """Tests for geometry SVG download endpoint."""

    @pytest.mark.asyncio
    async def test_download_svg_success(self, client, mock_session):
        job_id = uuid.uuid4()
        mock_job = Mock(spec=AnalysisJob)
        mock_job.id = job_id
        mock_session.get.return_value = mock_job

        mock_report = Mock(spec=GeneratedReport)
        mock_report.geometry_svgs = {"J1_existing": "<svg><rect width='10' height='10'/></svg>"}

        report_result = Mock()
        report_result.scalar_one_or_none = Mock(return_value=mock_report)
        mock_session.execute.return_value = report_result

        response = await client.get(f"/api/v1/results/{job_id}/svg/J1_existing")

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("image/svg+xml")
        assert "attachment;" in response.headers.get("content-disposition", "")
        assert "<svg>" in response.text

    @pytest.mark.asyncio
    async def test_download_svg_not_found(self, client, mock_session):
        job_id = uuid.uuid4()
        mock_job = Mock(spec=AnalysisJob)
        mock_job.id = job_id
        mock_session.get.return_value = mock_job

        mock_report = Mock(spec=GeneratedReport)
        mock_report.geometry_svgs = {"J1_existing": "<svg />"}

        report_result = Mock()
        report_result.scalar_one_or_none = Mock(return_value=mock_report)
        mock_session.execute.return_value = report_result

        response = await client.get(f"/api/v1/results/{job_id}/svg/missing_key")

        assert response.status_code == 404
