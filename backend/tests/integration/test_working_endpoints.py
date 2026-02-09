"""
Working Endpoints Integration Tests
Sprint 6: Testing & Quality Assurance

Test endpoints that are confirmed to work with current implementation.
"""

import pytest
from uuid import uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.infrastructure.database.models.jobs import AnalysisJob


class TestWorkingEndpoints:
    """Test endpoints that are currently working."""

    @pytest.fixture(scope="function")
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_health_check_endpoint(self, client):
        """Test health check endpoint."""
        response = client.get("/api/v1/health")
        assert response.status_code in [200, 503]
        
        data = response.json()
        assert "status" in data

    def test_analysis_test_endpoint(self, client):
        """Test analysis test endpoint."""
        response = client.get("/api/v1/analysis/test")
        assert response.status_code == 200
        
        data = response.json()
        assert data["message"] == "Analysis router is working"

    def test_create_analysis_endpoint(self, client):
        """Test creating analysis endpoint."""
        request_data = {
            "lat": 12.9716,
            "lon": 77.5946,
            "radius_m": 500,
            "name": "Test Analysis"
        }
        
        response = client.post("/api/v1/analysis/", json=request_data)
        assert response.status_code == 202
        
        data = response.json()
        assert "job_id" in data
        assert data["status"] == "pending"
        assert "created_at" in data
        assert "estimated_duration_sec" in data

    def test_get_analysis_status_endpoint(self, client):
        """Test getting analysis status endpoint."""
        create_response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]
        response = client.get(f"/api/v1/analysis/{job_id}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["job_id"] == str(job_id)
        assert data["status"] == "pending"
        assert data["progress_percent"] == 0

    def test_get_analysis_geojson_endpoint(self, client):
        """Test getting analysis GeoJSON endpoint."""
        create_response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]
        response = client.get(f"/api/v1/analysis/{job_id}/geojson")
        assert response.status_code == 200
        
        data = response.json()
        assert data["type"] == "FeatureCollection"
        assert "features" in data

    def test_detect_braess_paradox_endpoint(self, client):
        """Test Braess paradox detection endpoint."""
        create_response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]
        link_id = 42
        
        response = client.post(f"/api/v1/analysis/paradox/{job_id}/{link_id}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["job_id"] == str(job_id)
        assert data["link_id"] == link_id
        assert "paradox_detected" in data
        assert "improvement_factor" in data

    def test_invalid_uuid_handling(self, client):
        """Test handling of invalid UUIDs."""
        # Test invalid UUID in analysis endpoint
        response = client.get("/api/v1/analysis/invalid-uuid")
        assert response.status_code == 422  # Validation error
        
        # Test invalid UUID in GeoJSON endpoint
        response = client.get("/api/v1/analysis/invalid-uuid/geojson")
        assert response.status_code == 422
        
        # Test invalid UUID in paradox endpoint
        response = client.post("/api/v1/analysis/paradox/invalid-uuid/42")
        assert response.status_code == 422

    def test_invalid_link_id_handling(self, client):
        """Test handling of invalid link IDs."""
        job_id = uuid4()
        
        # Test non-numeric link ID
        response = client.post(f"/api/v1/analysis/paradox/{job_id}/abc")
        assert response.status_code == 422

    @pytest.mark.slow
    @pytest.mark.timeout(30)
    def test_concurrent_analysis_creation(self, client):
        """Test creating multiple analyses concurrently."""
        import threading
        import time
        
        results = []
        errors = []
        
        def create_analysis():
            try:
                request_data = {
                    "lat": 12.9716,
                    "lon": 77.5946,
                    "radius_m": 500
                }
                response = client.post("/api/v1/analysis/", json=request_data)
                results.append(response)
            except Exception as e:
                errors.append(e)
        
        # Create 5 analyses in separate threads
        threads = []
        for i in range(5):
            thread = threading.Thread(target=create_analysis)
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete with timeout
        for thread in threads:
            thread.join(timeout=10.0)
            if thread.is_alive():
                # Thread is still running after timeout
                pytest.fail("Thread did not complete within timeout")
        
        # Check for errors
        if errors:
            pytest.fail(f"Errors occurred during concurrent requests: {errors}")
        
        # All should succeed
        assert len(results) == 5, f"Expected 5 results, got {len(results)}"
        for response in results:
            assert response.status_code == 202
            data = response.json()
            assert "job_id" in data
            assert data["status"] == "pending"
        
        # All job IDs should be unique
        job_ids = [response.json()["job_id"] for response in results]
        assert len(set(job_ids)) == 5

    def test_endpoint_response_format_consistency(self, client):
        """Test consistent response formats across endpoints."""
        create_response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]
        
        # Test analysis status response format
        response = client.get(f"/api/v1/analysis/{job_id}")
        assert response.status_code == 200
        
        data = response.json()
        required_fields = ["job_id", "status", "created_at"]
        for field in required_fields:
            assert field in data
        
        # Test GeoJSON response format
        response = client.get(f"/api/v1/analysis/{job_id}/geojson")
        assert response.status_code == 200
        
        data = response.json()
        assert "type" in data
        assert "features" in data
        assert data["type"] == "FeatureCollection"
        
        # Test paradox detection response format
        response = client.post(f"/api/v1/analysis/paradox/{job_id}/42")
        assert response.status_code == 200
        
        data = response.json()
        required_fields = ["job_id", "link_id", "paradox_detected", "improvement_factor", "message"]
        for field in required_fields:
            assert field in data

    def test_error_response_format(self, client):
        """Test consistent error response format."""
        # Test 422 error format
        response = client.get("/api/v1/analysis/invalid-uuid")
        assert response.status_code == 422
        
        data = response.json()
        assert "detail" in data

    def test_request_data_validation(self, client):
        """Test request data validation."""
        # Test with missing required fields
        response = client.post("/api/v1/analysis/", json={})
        assert response.status_code == 422
        
        # Test with invalid data types
        response = client.post("/api/v1/analysis/", json={
            "lat": "invalid",
            "lon": 77.5946,
            "radius_m": 500
        })
        assert response.status_code == 422

    def test_response_time_performance(self, client):
        """Test endpoint response times."""
        import time
        
        # Test analysis creation response time
        start_time = time.perf_counter()
        response = client.post("/api/v1/analysis/", json={
            "lat": 12.9716,
            "lon": 77.5946,
            "radius_m": 500
        })
        end_time = time.perf_counter()
        
        assert response.status_code == 202
        assert (end_time - start_time) < 2.0  # Should respond within 2 seconds
        
        # Test analysis status response time
        job_id = response.json()["job_id"]
        
        start_time = time.perf_counter()
        response = client.get(f"/api/v1/analysis/{job_id}")
        end_time = time.perf_counter()
        
        assert response.status_code == 200
        assert (end_time - start_time) < 1.0  # Should respond within 1 second

    def test_endpoint_idempotency(self, client):
        """Test that GET endpoints are idempotent."""
        create_response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]
        
        # Make multiple identical requests
        responses = []
        for i in range(3):
            response = client.get(f"/api/v1/analysis/{job_id}")
            responses.append(response)
        
        # All should return the same response
        for response in responses:
            assert response.status_code == 200
            data = response.json()
            assert data["job_id"] == str(job_id)
            assert data["status"] == "pending"
