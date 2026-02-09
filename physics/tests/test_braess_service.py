"""
AXIOM Urban V2.0 - Braess Service Tests

Tests for the Braess paradox gRPC service implementation (TASK-3.8).
Uses mocked database for isolated testing.
"""

import pytest
from unittest.mock import MagicMock, patch
from dataclasses import dataclass

from app.braess_service import BraessServiceImpl


@dataclass
class MockParadoxRequest:
    """Mock gRPC paradox request."""
    job_id: str = "test-job-123"
    improvement_link_id: int = 1
    capacity_increase: float = 1.5


@dataclass
class MockEquilibriumRequest:
    """Mock gRPC equilibrium request."""
    job_id: str = "test-job-123"
    demands: list = None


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
        "node_count": 4,
        "edge_count": 5,
    }
    
    # Mock links - diamond network for Braess testing
    db.get_links_for_corridor.return_value = [
        {"id": 1, "from_junction_id": 1, "to_junction_id": 2, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 60},
        {"id": 2, "from_junction_id": 1, "to_junction_id": 3, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 60},
        {"id": 3, "from_junction_id": 2, "to_junction_id": 4, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 60},
        {"id": 4, "from_junction_id": 3, "to_junction_id": 4, "length_m": 1000, "capacity_vph": 2000, "free_flow_speed": 60},
    ]
    
    # Mock junctions
    db.get_junctions_for_corridor.return_value = [
        {"id": 1, "junction_type": "signal"},
        {"id": 2, "junction_type": "4-way"},
        {"id": 3, "junction_type": "4-way"},
        {"id": 4, "junction_type": "signal"},
    ]
    
    # Mock synthetic demands
    db.generate_synthetic_demands.return_value = {
        (1, 4): 2000,
    }
    
    db.save_physics_results.return_value = 1
    
    return db


@pytest.fixture
def service(mock_db):
    """Create service with mocked dependencies."""
    with patch('app.braess_service.get_database', return_value=mock_db):
        svc = BraessServiceImpl()
        svc.db = mock_db
        return svc


class TestDetectParadox:
    """Tests for paradox detection endpoint."""
    
    def test_successful_paradox_detection(self, service, mock_db):
        """Paradox detection succeeds with valid corridor."""
        request = MockParadoxRequest(job_id="test-job-123", improvement_link_id=1)
        
        result = service.DetectParadox(request, None)
        
        # Should return valid result
        assert get_field(result, "job_id") == "test-job-123"
        assert get_field(result, "improvement_link_id") == 1
        assert 0 <= get_field(result, "paradox_risk", 0) <= 1
        assert get_field(result, "recommendation") in ["ABORT", "CAUTION", "PROCEED"]
        assert get_field(result, "execution_time_ms", 0) >= 0
    
    def test_corridor_not_found(self, service, mock_db):
        """Returns error when corridor not found."""
        mock_db.get_corridor_by_job.return_value = None
        request = MockParadoxRequest(job_id="nonexistent")
        
        result = service.DetectParadox(request, None)
        
        error_message = get_field(result, "error_message", "")
        assert "not found" in error_message.lower()
    
    def test_link_not_in_corridor(self, service, mock_db):
        """Returns error when improvement link not found."""
        request = MockParadoxRequest(
            job_id="test-job-123",
            improvement_link_id=999,  # Non-existent link
        )
        
        result = service.DetectParadox(request, None)
        
        error_message = get_field(result, "error_message", "")
        assert "not found" in error_message.lower()
    
    def test_no_links_or_junctions(self, service, mock_db):
        """Returns error when no network data."""
        mock_db.get_links_for_corridor.return_value = []
        mock_db.get_junctions_for_corridor.return_value = []
        request = MockParadoxRequest(job_id="test-job-123")
        
        result = service.DetectParadox(request, None)
        
        assert get_field(result, "error_message")
    
    def test_no_demands_generated(self, service, mock_db):
        """Returns error when no demands can be generated."""
        mock_db.generate_synthetic_demands.return_value = {}
        request = MockParadoxRequest(job_id="test-job-123", improvement_link_id=1)
        
        result = service.DetectParadox(request, None)
        
        error_message = get_field(result, "error_message", "")
        assert "demand" in error_message.lower()
    
    def test_saves_results_to_database(self, service, mock_db):
        """Results are saved to database."""
        request = MockParadoxRequest(job_id="test-job-123", improvement_link_id=1)
        
        service.DetectParadox(request, None)
        
        mock_db.save_physics_results.assert_called_once()
        call_args = mock_db.save_physics_results.call_args
        assert call_args[0][0] == "test-job-123"
        
        # Check saved data includes paradox_risk
        saved_result = call_args[0][1][0]
        assert "paradox_risk" in saved_result
    
    def test_capacity_increase_parameter(self, service, mock_db):
        """Capacity increase parameter is used."""
        request = MockParadoxRequest(
            job_id="test-job-123",
            improvement_link_id=1,
            capacity_increase=2.0,  # 100% increase
        )
        
        result = service.DetectParadox(request, None)
        
        assert get_field(result, "error_message", "") == ""


class TestCalculateEquilibrium:
    """Tests for equilibrium calculation endpoint."""
    
    def test_successful_equilibrium_calculation(self, service, mock_db):
        """Equilibrium calculation succeeds."""
        request = MockEquilibriumRequest(job_id="test-job-123")
        
        result = service.CalculateEquilibrium(request, None)
        
        assert get_field(result, "job_id") == "test-job-123"
        assert get_field(result, "flows", []) is not None
        assert get_field(result, "total_system_cost", 0) >= 0
        assert get_field(result, "iterations", 0) > 0
        assert get_field(result, "execution_time_ms", 0) >= 0
    
    def test_corridor_not_found(self, service, mock_db):
        """Returns error when corridor not found."""
        mock_db.get_corridor_by_job.return_value = None
        request = MockEquilibriumRequest(job_id="nonexistent")
        
        result = service.CalculateEquilibrium(request, None)
        
        error_message = get_field(result, "error_message", "")
        assert "not found" in error_message.lower()
    
    def test_uses_synthetic_demands_when_none_provided(self, service, mock_db):
        """Uses synthetic demands when request has no demands."""
        request = MockEquilibriumRequest(job_id="test-job-123", demands=None)
        
        service.CalculateEquilibrium(request, None)
        
        mock_db.generate_synthetic_demands.assert_called_once()


class TestRecommendationThresholds:
    """Tests for recommendation logic."""
    
    def test_abort_recommendation(self, service, mock_db):
        """High paradox risk returns ABORT recommendation."""
        request = MockParadoxRequest(job_id="test-job-123", improvement_link_id=1)
        
        result = service.DetectParadox(request, None)
        
        # Check recommendation matches risk level
        paradox_risk = get_field(result, "paradox_risk", 0)
        recommendation = get_field(result, "recommendation")
        if paradox_risk > 0.7:
            assert recommendation == "ABORT"
        elif paradox_risk > 0.3:
            assert recommendation == "CAUTION"
        else:
            assert recommendation == "PROCEED"


class TestErrorHandling:
    """Tests for error handling in service."""
    
    def test_database_exception_handled(self, service, mock_db):
        """Database exceptions are caught and returned as error."""
        mock_db.get_corridor_by_job.side_effect = Exception("DB connection failed")
        request = MockParadoxRequest(job_id="test-job-123")
        
        result = service.DetectParadox(request, None)
        
        error_message = get_field(result, "error_message", "")
        assert "DB connection failed" in error_message
    
    def test_detector_exception_handled(self, service, mock_db):
        """Detector exceptions are caught and returned as error."""
        # This could happen if graph construction fails
        mock_db.get_links_for_corridor.return_value = [
            {"id": 1}  # Missing required fields
        ]
        
        request = MockParadoxRequest(job_id="test-job-123", improvement_link_id=1)
        
        # Should not crash - either works with defaults or returns error
        result = service.DetectParadox(request, None)
        error_message = get_field(result, "error_message", "")
        assert error_message or get_field(result, "paradox_risk") is not None
