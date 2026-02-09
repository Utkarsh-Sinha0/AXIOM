"""
AXIOM Urban V2.0 - LWR Service Tests

Tests for the LWR gRPC service implementation (TASK-3.4).
Uses mocked database for isolated testing.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from dataclasses import dataclass

from app.lwr_service import LWRServiceImpl
from app.lwr_model import LinkAnalysisResult


@dataclass
class MockRequest:
    """Mock gRPC request."""
    job_id: str = "test-job-123"
    link_id: int = 1
    flow_in_vph: float = 1500
    flow_out_vph: float = 1200
    length_m: float = 500
    lane_count: int = 2


def get_field(result, name, default=None):
    """Access dict/proto fields consistently."""
    if isinstance(result, dict):
        return result.get(name, default)
    return getattr(result, name, default)


@pytest.fixture
def mock_db():
    """Create mock database."""
    db = MagicMock()
    
    # Mock corridor
    db.get_corridor_by_job.return_value = {
        "id": "corridor-123",
        "job_id": "test-job-123",
        "node_count": 5,
        "edge_count": 6,
    }
    
    # Mock links
    db.get_links_for_corridor.return_value = [
        {
            "id": 1,
            "from_junction_id": 1,
            "to_junction_id": 2,
            "length_m": 500,
            "lane_count": 2,
            "capacity_vph": 3600,
            "current_aadt": 15000,
        },
        {
            "id": 2,
            "from_junction_id": 2,
            "to_junction_id": 3,
            "length_m": 600,
            "lane_count": 2,
            "capacity_vph": 3600,
            "current_aadt": 18000,
        },
    ]
    
    db.save_physics_results.return_value = 2
    
    return db


@pytest.fixture
def service(mock_db):
    """Create service with mocked dependencies."""
    with patch('app.lwr_service.get_database', return_value=mock_db):
        svc = LWRServiceImpl()
        svc.db = mock_db
        return svc


class TestCalculateShockwaveBatch:
    """Tests for batch shockwave calculation."""
    
    def test_successful_batch_calculation(self, service, mock_db):
        """Batch calculation succeeds with valid corridor."""
        request = MockRequest(job_id="test-job-123")
        
        result = service.CalculateShockwaveBatch(request, None)
        
        # Should return results
        assert get_field(result, "job_id") == "test-job-123"
        assert get_field(result, "total_links_analyzed", 0) == 2
        critical_ids = list(get_field(result, "critical_link_ids", []))
        assert isinstance(critical_ids, list)
        assert get_field(result, "execution_time_ms", 0) >= 0
        assert get_field(result, "error_message", "") == ""
    
    def test_corridor_not_found(self, service, mock_db):
        """Returns error when corridor not found."""
        mock_db.get_corridor_by_job.return_value = None
        request = MockRequest(job_id="nonexistent-job")
        
        result = service.CalculateShockwaveBatch(request, None)
        
        error_message = get_field(result, "error_message", "")
        assert "not found" in error_message.lower()
        assert get_field(result, "total_links_analyzed", 0) == 0
    
    def test_no_links_found(self, service, mock_db):
        """Returns error when no links in corridor."""
        mock_db.get_links_for_corridor.return_value = []
        request = MockRequest(job_id="test-job-123")
        
        result = service.CalculateShockwaveBatch(request, None)
        
        error_message = get_field(result, "error_message", "")
        assert "no links" in error_message.lower()
    
    def test_saves_results_to_database(self, service, mock_db):
        """Results are saved to database."""
        request = MockRequest(job_id="test-job-123")
        
        service.CalculateShockwaveBatch(request, None)
        
        mock_db.save_physics_results.assert_called_once()
        call_args = mock_db.save_physics_results.call_args
        assert call_args[0][0] == "test-job-123"  # job_id
        assert len(call_args[0][1]) == 2  # 2 link results
    
    def test_returns_critical_links(self, service, mock_db):
        """Critical links are identified correctly."""
        # Create links that will cause congestion
        mock_db.get_links_for_corridor.return_value = [
            {
                "id": 1,
                "from_junction_id": 1,
                "to_junction_id": 2,
                "length_m": 500,
                "lane_count": 1,
                "capacity_vph": 800,
                "current_aadt": 30000,  # Very high AADT to cause congestion
            },
        ]
        
        request = MockRequest(job_id="test-job-123")
        result = service.CalculateShockwaveBatch(request, None)
        
        # Should identify critical links
        assert get_field(result, "critical_link_ids") is not None


class TestCalculateShockwave:
    """Tests for single link calculation."""
    
    def test_single_link_calculation(self, service):
        """Single link calculation returns correct result."""
        request = MockRequest(
            link_id=1,
            flow_in_vph=2000,
            flow_out_vph=1500,
            length_m=500,
            lane_count=2,
        )
        
        result = service.CalculateShockwave(request, None)
        
        assert get_field(result, "link_id") == 1
        assert get_field(result, "wave_speed") is not None
        assert get_field(result, "is_critical") is not None
    
    def test_no_bottleneck_scenario(self, service):
        """No bottleneck when inflow <= outflow."""
        request = MockRequest(
            flow_in_vph=1000,
            flow_out_vph=2000,  # Higher outflow = no bottleneck
        )
        
        result = service.CalculateShockwave(request, None)
        
        assert get_field(result, "wave_speed", 0) == 0
        assert get_field(result, "is_critical") is False
    
    def test_bottleneck_scenario(self, service):
        """Bottleneck detected when inflow > outflow."""
        request = MockRequest(
            flow_in_vph=3000,
            flow_out_vph=1000,  # Lower outflow = bottleneck
        )
        
        result = service.CalculateShockwave(request, None)
        
        assert get_field(result, "wave_speed", 0) < 0  # Upstream propagation


class TestErrorHandling:
    """Tests for error handling in service."""
    
    def test_database_exception_handled(self, service, mock_db):
        """Database exceptions are caught and returned as error."""
        mock_db.get_corridor_by_job.side_effect = Exception("DB connection failed")
        request = MockRequest(job_id="test-job-123")
        
        result = service.CalculateShockwaveBatch(request, None)
        
        error_message = get_field(result, "error_message", "")
        assert "DB connection failed" in error_message
    
    def test_invalid_link_data_handled(self, service, mock_db):
        """Invalid link data doesn't crash the service."""
        mock_db.get_links_for_corridor.return_value = [
            {
                "id": 1,
                # Missing required fields - should use defaults
            },
        ]
        
        request = MockRequest(job_id="test-job-123")
        result = service.CalculateShockwaveBatch(request, None)
        
        # Should still work with defaults
        assert get_field(result, "total_links_analyzed", 0) == 1
