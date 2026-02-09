"""
Unit Tests for Analysis Service
Sprint 6: Testing & Quality Assurance - S6-T1

Test coverage for core analysis service functionality.
"""

import json
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import uuid4
from datetime import datetime
from sqlalchemy import select

from app.application.services.analysis_service import AnalysisService
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.corridors import Corridor
from app.infrastructure.database.models.physics import PhysicsResult


class TestAnalysisService:
    """Test AnalysisService with comprehensive coverage."""

    @pytest.fixture
    def mock_session(self):
        """Mock database session."""
        session = MagicMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()
        session.execute = AsyncMock()
        session.get = AsyncMock()
        return session

    @pytest.fixture
    def analysis_service(self, mock_session):
        """Create AnalysisService instance."""
        return AnalysisService(mock_session)

    @pytest.fixture
    def sample_job_data(self):
        """Sample job data for testing."""
        return {
            "lat": 12.9716,
            "lon": 77.5946,
            "radius_m": 500,
        }

    @pytest.mark.asyncio
    async def test_create_job_success(self, analysis_service, mock_session, sample_job_data):
        """Test successful job creation."""
        result = await analysis_service.create_job(**sample_job_data)

        assert result is not None
        assert isinstance(result, AnalysisJob)
        assert result.input_params["lat"] == sample_job_data["lat"]
        assert result.input_params["lon"] == sample_job_data["lon"]
        assert result.input_params["radius_m"] == sample_job_data["radius_m"]
        mock_session.add.assert_called_once_with(result)
        mock_session.commit.assert_called_once()
        mock_session.refresh.assert_called_once_with(result)

    @pytest.mark.asyncio
    async def test_create_job_with_improvement_link(self, analysis_service, mock_session, sample_job_data):
        """Test job creation with improvement link."""
        sample_job_data["proposed_improvement_link_id"] = 42

        result = await analysis_service.create_job(**sample_job_data)

        assert result is not None
        assert result.input_params["proposed_improvement_link_id"] == 42
        mock_session.add.assert_called_once_with(result)
        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_job_database_error(self, analysis_service, mock_session, sample_job_data):
        """Test job creation with database error."""
        mock_session.commit.side_effect = Exception("Database connection failed")
        
        with pytest.raises(Exception, match="Database connection failed"):
            await analysis_service.create_job(**sample_job_data)

    @pytest.mark.asyncio
    async def test_get_job_success(self, analysis_service, mock_session):
        """Test successful job retrieval by ID."""
        job_id = uuid4()
        mock_job = MagicMock()
        mock_job.id = job_id
        
        mock_session.get.return_value = mock_job
        
        result = await analysis_service.get_job(job_id)
        
        assert result is not None
        assert result.id == job_id
        mock_session.get.assert_called_once_with(AnalysisJob, job_id)

    @pytest.mark.asyncio
    async def test_get_job_not_found(self, analysis_service, mock_session):
        """Test job retrieval with non-existent ID."""
        job_id = uuid4()
        mock_session.get.return_value = None
        
        result = await analysis_service.get_job(job_id)
        
        assert result is None

    @pytest.mark.asyncio
    async def test_update_status_success(self, analysis_service, mock_session):
        """Test successful job status update."""
        job_id = uuid4()
        mock_job = MagicMock()
        mock_job.status = "pending"
        
        mock_session.get.return_value = mock_job
        
        result = await analysis_service.update_status(job_id, "running")
        
        assert result is not None
        assert result.status == "running"
        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_status_not_found(self, analysis_service, mock_session):
        """Test status update for non-existent job."""
        job_id = uuid4()
        mock_session.get.return_value = None
        
        result = await analysis_service.update_status(job_id, "running")
        
        assert result is None

    @pytest.mark.asyncio
    async def test_update_status_with_timestamps(self, analysis_service, mock_session):
        """Test status update sets appropriate timestamps."""
        job_id = uuid4()
        mock_job = MagicMock()
        mock_job.status = "pending"
        mock_job.started_at = None
        mock_job.completed_at = None
        
        mock_session.get.return_value = mock_job
        
        # Test running status sets started_at
        await analysis_service.update_status(job_id, "running")
        assert mock_job.started_at is not None
        
        # Test completed status sets completed_at
        await analysis_service.update_status(job_id, "completed")
        assert mock_job.completed_at is not None

    @pytest.mark.asyncio
    async def test_update_status_with_error_message(self, analysis_service, mock_session):
        """Test status update with error message."""
        job_id = uuid4()
        mock_job = MagicMock()
        mock_job.status = "running"
        
        mock_session.get.return_value = mock_job
        
        error_msg = "Simulation failed"
        result = await analysis_service.update_status(job_id, "failed", error_msg)
        
        assert result is not None
        assert result.status == "failed"
        assert result.error_message == error_msg

    @pytest.mark.asyncio
    async def test_get_latest_thought_success(self, analysis_service, mock_session):
        """Test getting latest thought for a job."""
        job_id = uuid4()
        mock_thought = MagicMock()
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = mock_thought
        mock_session.execute.return_value = mock_result
        
        result = await analysis_service.get_latest_thought(job_id)
        
        assert result == mock_thought

    @pytest.mark.asyncio
    async def test_get_latest_thought_none(self, analysis_service, mock_session):
        """Test getting latest thought when none exists."""
        job_id = uuid4()
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute.return_value = mock_result
        
        result = await analysis_service.get_latest_thought(job_id)
        
        assert result is None

    @pytest.mark.asyncio
    async def test_list_jobs_success(self, analysis_service, mock_session):
        """Test successful job listing."""
        mock_jobs = [MagicMock(), MagicMock()]
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_jobs
        mock_session.execute.return_value = mock_result
        
        result = await analysis_service.list_jobs()
        
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_list_jobs_with_status_filter(self, analysis_service, mock_session):
        """Test job listing filtered by status."""
        mock_jobs = [MagicMock()]
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_jobs
        mock_session.execute.return_value = mock_result
        
        result = await analysis_service.list_jobs(status="pending")
        
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_list_jobs_with_pagination(self, analysis_service, mock_session):
        """Test job listing with pagination."""
        mock_jobs = [MagicMock()]
        
        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = mock_jobs
        mock_session.execute.return_value = mock_result
        
        result = await analysis_service.list_jobs(limit=5, offset=10)
        
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_increment_retry_count_success(self, analysis_service, mock_session):
        """Test successful retry count increment."""
        job_id = uuid4()
        mock_job = MagicMock()
        mock_job.retry_count = 2
        
        mock_session.get.return_value = mock_job
        
        result = await analysis_service.increment_retry_count(job_id)
        
        assert result is not None
        assert result.retry_count == 3
        mock_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_increment_retry_count_first_time(self, analysis_service, mock_session):
        """Test retry count increment when count is None."""
        job_id = uuid4()
        mock_job = MagicMock()
        mock_job.retry_count = None
        
        mock_session.get.return_value = mock_job
        
        result = await analysis_service.increment_retry_count(job_id)
        
        assert result is not None
        assert result.retry_count == 1

    @pytest.mark.asyncio
    async def test_increment_retry_count_not_found(self, analysis_service, mock_session):
        """Test retry count increment for non-existent job."""
        job_id = uuid4()
        mock_session.get.return_value = None
        
        result = await analysis_service.increment_retry_count(job_id)
        
        assert result is None

    @pytest.mark.asyncio
    async def test_get_corridor_geojson_success(self, analysis_service, mock_session):
        """Test successful GeoJSON generation."""
        job_id = uuid4()
        mock_corridor = MagicMock()
        mock_corridor.id = uuid4()
        
        # Mock corridor query
        mock_corridor_result = MagicMock()
        mock_corridor_result.scalar_one_or_none.return_value = mock_corridor
        
        # Mock links and junctions
        mock_links = [MagicMock()]
        mock_junctions = [MagicMock()]

        mock_links_result = MagicMock()
        mock_links_result.scalars.return_value.all.return_value = mock_links
        mock_junctions_result = MagicMock()
        mock_junctions_result.scalars.return_value.all.return_value = mock_junctions

        mock_session.execute.side_effect = [
            mock_corridor_result,
            mock_links_result,
            mock_junctions_result,
        ]
        
        with patch('geoalchemy2.shape.to_shape') as mock_to_shape:
            mock_shape = MagicMock()
            mock_shape.coords = [(77.5946, 12.9716), (77.5956, 12.9726)]
            mock_shape.x = 77.5946
            mock_shape.y = 12.9716
            mock_to_shape.return_value = mock_shape
            
            result = await analysis_service.get_corridor_geojson(job_id)
        
        assert result is not None
        assert result["type"] == "FeatureCollection"
        assert "features" in result
        assert len(result["features"]) == 2  # 1 link + 1 junction

    @pytest.mark.asyncio
    async def test_get_corridor_geojson_no_corridor(self, analysis_service, mock_session):
        """Test GeoJSON generation when corridor not found."""
        job_id = uuid4()
        
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute.return_value = mock_result
        
        result = await analysis_service.get_corridor_geojson(job_id)
        
        assert result is None

    @pytest.mark.asyncio
    async def test_create_baseline_success(self, analysis_service, mock_session):
        """Test successful baseline creation."""
        lat, lon, radius = 12.9716, 77.5946, 2500
        
        # Mock job creation
        mock_job = MagicMock()
        mock_job.id = uuid4()
        
        with patch.object(analysis_service, 'create_job', return_value=mock_job):
            with patch('app.application.services.analysis_service.OSMService') as mock_osm_service:
                mock_osm_instance = AsyncMock()
                mock_osm_service.return_value = mock_osm_instance
                
                # Mock corridor query
                mock_corridor = MagicMock()
                mock_corridor.id = uuid4()
                mock_corridor_result = MagicMock()
                mock_corridor_result.scalar_one.return_value = mock_corridor
                mock_session.execute.return_value = mock_corridor_result
                
                result = await analysis_service.create_baseline(lat, lon, radius)
        
        assert result is not None
        mock_job.start.assert_called_once()
        mock_job.complete.assert_called_once()
        mock_osm_instance.fetch_corridor_network.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_baseline_with_documents(self, analysis_service, mock_session):
        """Test baseline creation with document fusion."""
        lat, lon, radius = 12.9716, 77.5946, 2500
        document_ids = [uuid4(), uuid4()]
        
        mock_job = MagicMock()
        mock_job.id = uuid4()
        mock_corridor = MagicMock()
        mock_corridor.id = uuid4()
        
        with patch.object(analysis_service, 'create_job', return_value=mock_job):
            with patch('app.application.services.analysis_service.OSMService') as mock_osm_service:
                with patch('app.application.services.analysis_service.FusionService') as mock_fusion_service:
                    mock_osm_instance = AsyncMock()
                    mock_osm_service.return_value = mock_osm_instance
                    mock_fusion_instance = AsyncMock()
                    mock_fusion_service.return_value = mock_fusion_instance
                    
                    # Mock corridor query
                    mock_corridor_result = MagicMock()
                    mock_corridor_result.scalar_one.return_value = mock_corridor
                    mock_session.execute.return_value = mock_corridor_result
                    
                    result = await analysis_service.create_baseline(lat, lon, radius, document_ids)
        
        assert result is not None
        mock_fusion_instance.fuse_data.assert_called_once_with(mock_corridor.id, document_ids)

    @pytest.mark.asyncio
    async def test_create_baseline_failure(self, analysis_service, mock_session):
        """Test baseline creation failure handling."""
        lat, lon, radius = 12.9716, 77.5946, 2500
        
        mock_job = MagicMock()
        mock_job.id = uuid4()
        
        with patch.object(analysis_service, 'create_job', return_value=mock_job):
            with patch('app.application.services.analysis_service.OSMService') as mock_osm_service:
                mock_osm_instance = AsyncMock()
                mock_osm_service.return_value = mock_osm_instance
                mock_osm_instance.fetch_corridor_network.side_effect = Exception("OSM fetch failed")
                
                with pytest.raises(Exception, match="OSM fetch failed"):
                    await analysis_service.create_baseline(lat, lon, radius)
        
        mock_job.fail.assert_called_once()

    @pytest.mark.asyncio
    async def test_run_simulation_success(self, analysis_service, mock_session):
        """Test successful simulation run."""
        job_id = uuid4()
        mock_job = MagicMock()
        mock_job.id = job_id
        
        mock_session.get.return_value = mock_job
        
        with patch('app.application.services.analysis_service.get_physics_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_result = MagicMock()
            mock_result.error_message = None
            mock_result.results = [
                MagicMock(link_id=1, wave_speed=-25.5, density_critical=45.2, 
                          queue_length_m=120.0, cascade_time_min=8.5)
            ]
            mock_client.calculate_lwr_batch.return_value = mock_result
            mock_get_client.return_value = mock_client
            
            result = await analysis_service.run_simulation(job_id)
    
        assert result is not None
        mock_job.complete.assert_called_once()
        mock_client.calculate_lwr_batch.assert_called_once_with(job_id)

    @pytest.mark.asyncio
    async def test_run_simulation_job_not_found(self, analysis_service, mock_session):
        """Test simulation run for non-existent job."""
        job_id = uuid4()
        mock_session.get.return_value = None
        
        with pytest.raises(ValueError, match=f"Job {job_id} not found"):
            await analysis_service.run_simulation(job_id)

    @pytest.mark.asyncio
    async def test_run_simulation_physics_error(self, analysis_service, mock_session):
        """Test simulation run with physics engine error."""
        job_id = uuid4()
        mock_job = MagicMock()
        mock_job.id = job_id
        
        mock_session.get.return_value = mock_job
        
        with patch('app.application.services.analysis_service.get_physics_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_result = MagicMock()
            mock_result.error_message = "Physics engine failed"
            mock_client.calculate_lwr_batch.return_value = mock_result
            mock_get_client.return_value = mock_client
            
            with pytest.raises(RuntimeError, match="Physics engine error"):
                await analysis_service.run_simulation(job_id)
        
        mock_job.fail.assert_called_once()

    @pytest.mark.asyncio
    async def test_detect_braess_paradox_success(self, analysis_service, mock_session):
        """Test successful Braess paradox detection."""
        job_id = uuid4()
        link_id = 42
        mock_job = MagicMock()
        mock_job.id = job_id
        
        mock_session.get.return_value = mock_job
        
        with patch('app.application.services.analysis_service.get_physics_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_result = MagicMock()
            mock_result.error_message = None
            mock_result.paradox_risk = 0.75
            mock_result.system_cost_delta_pct = 15.5
            mock_client.detect_paradox.return_value = mock_result
            mock_get_client.return_value = mock_client
            
            # Mock existing result check
            mock_existing = None

            def mock_execute_side_effect(query):
                result = MagicMock()
                result.scalar_one_or_none.return_value = mock_existing
                return result
            
            mock_session.execute.side_effect = mock_execute_side_effect

            result = await analysis_service.detect_braess_paradox(job_id, link_id)
        
        assert result is not None
        assert result.paradox_risk == 0.75
        assert result.system_cost_delta_pct == 15.5
        mock_client.detect_paradox.assert_called_once_with(job_id, link_id, 1.5)

    @pytest.mark.asyncio
    async def test_detect_braess_paradox_existing_result(self, analysis_service, mock_session):
        """Test Braess paradox detection with existing result."""
        job_id = uuid4()
        link_id = 42
        mock_job = MagicMock()
        mock_job.id = job_id
        mock_existing = MagicMock()
        
        mock_session.get.return_value = mock_job
        
        with patch('app.application.services.analysis_service.get_physics_client') as mock_get_client:
            mock_client = AsyncMock()
            mock_result = MagicMock()
            mock_result.error_message = None
            mock_result.paradox_risk = 0.75
            mock_result.system_cost_delta_pct = 15.5
            mock_client.detect_paradox.return_value = mock_result
            mock_get_client.return_value = mock_client
            
            # Mock existing result
            def mock_execute_side_effect(query):
                result = MagicMock()
                result.scalar_one_or_none.return_value = mock_existing
                return result
            
            mock_session.execute.side_effect = mock_execute_side_effect
            
            result = await analysis_service.detect_braess_paradox(job_id, link_id)
        
        assert result is not None
        assert mock_existing.paradox_risk == 0.75
