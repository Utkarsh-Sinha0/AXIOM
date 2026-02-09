"""
Tests for fetch_osm_topology Agent Tool.

TASK-4.7 validation tests.
"""

import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agent.tools.osm_fetch import (
    FetchOSMTopologyTool,
    FetchOSMResult,
    OSM_FETCH_TOOL_SCHEMA,
)


# Sample OSM data for testing
SAMPLE_OSM_RESPONSE = {
    "elements": [
        {"type": "node", "id": 1, "lat": 12.9170, "lon": 77.6410},
        {"type": "node", "id": 2, "lat": 12.9180, "lon": 77.6410},
        {"type": "node", "id": 3, "lat": 12.9175, "lon": 77.6415},
        {"type": "node", "id": 4, "lat": 12.9175, "lon": 77.6410},
        {
            "type": "node",
            "id": 4,
            "lat": 12.9175,
            "lon": 77.6410,
            "tags": {"highway": "traffic_signals"},
        },
        {
            "type": "node",
            "id": 5,
            "lat": 12.9176,
            "lon": 77.6411,
            "tags": {"amenity": "school", "name": "Test School"},
        },
        {"type": "way", "id": 100, "nodes": [1, 4], "tags": {"highway": "primary"}},
        {"type": "way", "id": 101, "nodes": [4, 2], "tags": {"highway": "primary"}},
        {"type": "way", "id": 102, "nodes": [3, 4], "tags": {"highway": "secondary"}},
    ]
}


class TestFetchOSMResult:
    """Test FetchOSMResult dataclass."""
    
    def test_to_dict_success(self):
        """Test successful result conversion."""
        result = FetchOSMResult(
            success=True,
            corridor_id=uuid.uuid4(),
            node_count=45,
            edge_count=60,
            junction_count=12,
            total_length_km=3.5,
            signal_count=5,
            institution_count=3,
            cached=False,
            fetch_time_ms=14000,
        )
        
        d = result.to_dict()
        
        assert d["success"] is True
        assert d["node_count"] == 45
        assert d["edge_count"] == 60
        assert d["junction_count"] == 12
        assert d["total_length_km"] == 3.5
        assert d["signal_count"] == 5
        assert d["institution_count"] == 3
        assert d["cached"] is False
        assert d["fetch_time_ms"] == 14000
        assert d["error"] is None
    
    def test_to_dict_failure(self):
        """Test failure result conversion."""
        result = FetchOSMResult(
            success=False,
            corridor_id=None,
            node_count=0,
            edge_count=0,
            junction_count=0,
            total_length_km=0,
            signal_count=0,
            institution_count=0,
            cached=False,
            fetch_time_ms=5000,
            error="Overpass API timeout",
        )
        
        d = result.to_dict()
        
        assert d["success"] is False
        assert d["corridor_id"] is None
        assert d["error"] == "Overpass API timeout"


class TestToolSchema:
    """Test tool schema definition."""
    
    def test_schema_structure(self):
        """Test that schema has required fields."""
        assert "name" in OSM_FETCH_TOOL_SCHEMA
        assert "description" in OSM_FETCH_TOOL_SCHEMA
        assert "parameters" in OSM_FETCH_TOOL_SCHEMA
    
    def test_schema_parameters(self):
        """Test schema parameter definitions."""
        params = OSM_FETCH_TOOL_SCHEMA["parameters"]
        
        assert params["type"] == "object"
        assert "job_id" in params["properties"]
        assert "lat" in params["properties"]
        assert "lon" in params["properties"]
        assert "radius_m" in params["properties"]
        
        # Required fields
        assert "job_id" in params["required"]
        assert "lat" in params["required"]
        assert "lon" in params["required"]
        assert "radius_m" in params["required"]
    
    def test_schema_constraints(self):
        """Test schema value constraints."""
        params = OSM_FETCH_TOOL_SCHEMA["parameters"]["properties"]
        
        # Latitude constraints
        assert params["lat"]["minimum"] == -90
        assert params["lat"]["maximum"] == 90
        
        # Longitude constraints
        assert params["lon"]["minimum"] == -180
        assert params["lon"]["maximum"] == 180
        
        # Radius constraints
        assert params["radius_m"]["minimum"] == 50
        assert params["radius_m"]["maximum"] == 1500


class TestFetchOSMTopologyTool:
    """Test FetchOSMTopologyTool class."""
    
    @pytest.mark.asyncio
    async def test_execute_invalid_job_id(self):
        """Test handling of invalid job ID."""
        mock_session = AsyncMock()
        mock_cache = AsyncMock()
        
        tool = FetchOSMTopologyTool(
            session=mock_session,
            cache=mock_cache,
        )
        
        result = await tool.execute(
            job_id="not-a-uuid",
            lat=12.9172,
            lon=77.6412,
            radius_m=500,
        )
        
        assert result["success"] is False
        assert "Invalid job_id" in result["error"]
    
    @pytest.mark.asyncio
    async def test_execute_cache_hit(self):
        """Test execution with cached data."""
        mock_session = AsyncMock()
        mock_cache = AsyncMock()
        mock_cache.get_osm = AsyncMock(return_value=SAMPLE_OSM_RESPONSE)
        mock_cache.set_osm = AsyncMock()
        
        # Mock corridor service
        mock_corridor_id = uuid.uuid4()
        
        tool = FetchOSMTopologyTool(
            session=mock_session,
            cache=mock_cache,
        )
        
        # Mock the corridor service persist
        with patch.object(
            tool.corridor_service,
            'persist',
            new_callable=AsyncMock,
            return_value=mock_corridor_id,
        ):
            job_id = str(uuid.uuid4())
            result = await tool.execute(
                job_id=job_id,
                lat=12.9172,
                lon=77.6412,
                radius_m=500,
            )
            
            assert result["success"] is True
            assert result["cached"] is True
            assert result["corridor_id"] == str(mock_corridor_id)
            assert result["node_count"] > 0
            assert result["edge_count"] > 0
    
    @pytest.mark.asyncio
    async def test_execute_cache_miss(self):
        """Test execution with cache miss (API fetch)."""
        mock_session = AsyncMock()
        mock_cache = AsyncMock()
        mock_cache.get_osm = AsyncMock(return_value=None)  # Cache miss
        mock_cache.set_osm = AsyncMock()
        
        mock_osm_client = AsyncMock()
        mock_osm_client.fetch_highways = AsyncMock(return_value=SAMPLE_OSM_RESPONSE)
        
        mock_corridor_id = uuid.uuid4()
        
        tool = FetchOSMTopologyTool(
            session=mock_session,
            cache=mock_cache,
            osm_client=mock_osm_client,
        )
        
        with patch.object(
            tool.corridor_service,
            'persist',
            new_callable=AsyncMock,
            return_value=mock_corridor_id,
        ):
            job_id = str(uuid.uuid4())
            result = await tool.execute(
                job_id=job_id,
                lat=12.9172,
                lon=77.6412,
                radius_m=500,
            )
            
            assert result["success"] is True
            assert result["cached"] is False
            
            # Verify OSM client was called
            mock_osm_client.fetch_highways.assert_called_once()
            
            # Verify cache was updated
            mock_cache.set_osm.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_execute_no_data(self):
        """Test handling of empty OSM response."""
        mock_session = AsyncMock()
        mock_cache = AsyncMock()
        mock_cache.get_osm = AsyncMock(return_value={"elements": []})
        
        tool = FetchOSMTopologyTool(
            session=mock_session,
            cache=mock_cache,
        )
        
        job_id = str(uuid.uuid4())
        result = await tool.execute(
            job_id=job_id,
            lat=12.9172,
            lon=77.6412,
            radius_m=500,
        )
        
        assert result["success"] is False
        assert "No road network data" in result["error"]
    
    @pytest.mark.asyncio
    async def test_execute_api_error(self):
        """Test handling of API errors."""
        from app.infrastructure.external.osm_client import OverpassError
        
        mock_session = AsyncMock()
        mock_cache = AsyncMock()
        mock_cache.get_osm = AsyncMock(return_value=None)
        
        mock_osm_client = AsyncMock()
        mock_osm_client.fetch_highways = AsyncMock(
            side_effect=OverpassError("API timeout")
        )
        
        tool = FetchOSMTopologyTool(
            session=mock_session,
            cache=mock_cache,
            osm_client=mock_osm_client,
        )
        
        job_id = str(uuid.uuid4())
        result = await tool.execute(
            job_id=job_id,
            lat=12.9172,
            lon=77.6412,
            radius_m=500,
        )
        
        assert result["success"] is False
        assert "Overpass API error" in result["error"]


class TestToolMetadata:
    """Test tool metadata constants."""
    
    def test_tool_name(self):
        """Test tool name is set correctly."""
        assert FetchOSMTopologyTool.TOOL_NAME == "fetch_osm_topology"
    
    def test_tool_description(self):
        """Test tool description is informative."""
        desc = FetchOSMTopologyTool.TOOL_DESCRIPTION
        
        assert "OpenStreetMap" in desc or "road network" in desc.lower()
        assert len(desc) > 50  # Should be descriptive

