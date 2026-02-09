"""
Integration Tests for Analysis API Endpoints
Sprint 6: Testing & Quality Assurance - S6-T2
"""

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.interfaces.api.v1.endpoints.analysis import router


class TestAnalysisAPI:
    """Test Analysis API endpoints with current implementation."""

    @pytest.fixture
    def app(self):
        app = FastAPI()
        app.include_router(router, prefix="/api/v1/analysis")
        return app

    @pytest.fixture
    def client(self, app):
        return TestClient(app)

    def test_test_endpoint(self, client):
        response = client.get("/api/v1/analysis/test")
        assert response.status_code == 200
        assert response.json()["message"] == "Analysis router is working"

    def test_create_analysis_success(self, client):
        response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        assert response.status_code == 202
        data = response.json()
        assert "job_id" in data
        assert data["status"] == "pending"
        assert "created_at" in data
        assert "estimated_duration_sec" in data

    def test_create_analysis_validation_errors(self, client):
        response = client.post(
            "/api/v1/analysis/",
            json={"lat": 91.0, "lon": 77.5946, "radius_m": 500},
        )
        assert response.status_code == 422

        response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 10},
        )
        assert response.status_code == 422

        response = client.post("/api/v1/analysis/", json={})
        assert response.status_code == 422

    def test_get_analysis_status(self, client):
        create_response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]

        response = client.get(f"/api/v1/analysis/{job_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["job_id"] == job_id
        assert data["status"] == "pending"
        assert "progress_percent" in data

    def test_list_analyses(self, client):
        client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        response = client.get("/api/v1/analysis?status=pending")
        assert response.status_code == 200
        data = response.json()
        assert "jobs" in data
        assert data["total_count"] >= 1

    def test_geojson_and_paradox(self, client):
        create_response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]

        geojson_response = client.get(f"/api/v1/analysis/{job_id}/geojson")
        assert geojson_response.status_code == 200

        paradox_response = client.post(f"/api/v1/analysis/paradox/{job_id}/42")
        assert paradox_response.status_code == 200

    def test_cancel_analysis(self, client):
        create_response = client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]

        response = client.delete(f"/api/v1/analysis/{job_id}")
        assert response.status_code == 204
