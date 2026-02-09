"""
Tests for Tool Router.

TASK-5.4 validation tests.
"""

import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agent.tool_router import (
    ToolRouter,
    ToolResult,
    ToolExecutionError,
)


class TestToolResult:
    """Test ToolResult dataclass."""
    
    def test_success_result(self):
        """Test creating success result."""
        result = ToolResult(
            success=True,
            result={"node_count": 45, "edge_count": 60},
            execution_time_ms=14000,
        )
        
        assert result.success is True
        assert result.result["node_count"] == 45
        assert result.error is None
        assert result.execution_time_ms == 14000
    
    def test_failure_result(self):
        """Test creating failure result."""
        result = ToolResult(
            success=False,
            result={},
            error="API timeout",
            execution_time_ms=5000,
        )
        
        assert result.success is False
        assert result.error == "API timeout"


class TestToolExecutionError:
    """Test ToolExecutionError exception."""
    
    def test_error_message(self):
        """Test error message format."""
        error = ToolExecutionError("test_tool", "Something went wrong")
        
        assert "test_tool" in str(error)
        assert "Something went wrong" in str(error)
        assert error.tool_name == "test_tool"


class TestToolRouter:
    """Test ToolRouter class."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        return AsyncMock()
    
    @pytest.fixture
    def mock_cache(self):
        """Create mock cache service."""
        return AsyncMock()
    
    @pytest.fixture
    def mock_physics_client(self):
        """Create mock physics client."""
        client = AsyncMock()
        client.close = AsyncMock()
        return client
    
    @pytest.fixture
    def router(self, mock_session, mock_cache, mock_physics_client):
        """Create tool router with mocks."""
        return ToolRouter(
            session=mock_session,
            cache=mock_cache,
            physics_client=mock_physics_client,
        )
    
    def test_router_creation(self, router):
        """Test router can be created."""
        assert router is not None
    
    @pytest.mark.asyncio
    async def test_execute_invalid_tool(self, router):
        """Test executing unknown tool."""
        result = await router.execute(
            "unknown_tool",
            {"job_id": str(uuid.uuid4())},
        )
        
        assert result.success is False
        assert "Unknown tool" in result.error
    
    @pytest.mark.asyncio
    async def test_execute_invalid_input(self, router):
        """Test executing tool with invalid input."""
        result = await router.execute(
            "fetch_osm_topology",
            {"job_id": str(uuid.uuid4())},  # Missing lat, lon, radius_m
        )
        
        assert result.success is False
        assert "Missing required field" in result.error
    
    @pytest.mark.asyncio
    async def test_execute_osm_fetch(self, router, mock_session, mock_cache):
        """Test routing to OSM fetch tool."""
        mock_result = {
            "success": True,
            "corridor_id": str(uuid.uuid4()),
            "node_count": 45,
            "edge_count": 60,
        }
        
        with patch.object(
            router,
            "_execute_osm_fetch",
            new_callable=AsyncMock,
            return_value=mock_result,
        ):
            result = await router.execute(
                "fetch_osm_topology",
                {
                    "job_id": str(uuid.uuid4()),
                    "lat": 12.9172,
                    "lon": 77.6412,
                    "radius_m": 500,
                },
            )
            
            assert result.success is True
            assert result.result["node_count"] == 45
    
    @pytest.mark.asyncio
    async def test_execute_lwr_shockwaves(self, router, mock_physics_client):
        """Test routing to LWR shockwaves tool."""
        mock_physics_client.calculate_lwr_batch = AsyncMock(
            return_value=MagicMock(
                job_id="test-job",
                total_links_analyzed=50,
                critical_link_ids=[1, 5, 12],
                execution_time_ms=3000,
                error_message="",
                results=[],
            )
        )
        
        result = await router.execute(
            "calculate_lwr_shockwaves",
            {"job_id": str(uuid.uuid4())},
        )
        
        assert result.success is True
        assert result.result["total_links_analyzed"] == 50
        assert result.result["critical_count"] == 3

    @pytest.mark.asyncio
    async def test_execute_compute_baseline(self, router):
        """Test routing to compute baseline tool."""
        mock_result = {
            "success": True,
            "baseline": {"avg_los": "C", "avg_delay_sec": 35.0},
        }

        with patch.object(
            router,
            "_execute_compute_baseline",
            new_callable=AsyncMock,
            return_value=mock_result,
        ):
            result = await router.execute(
                "compute_baseline",
                {"job_id": str(uuid.uuid4())},
            )

            assert result.success is True
            assert result.result["baseline"]["avg_los"] == "C"
    
    @pytest.mark.asyncio
    async def test_execute_braess_paradox(self, router, mock_physics_client):
        """Test routing to Braess paradox tool."""
        mock_physics_client.detect_paradox = AsyncMock(
            return_value=MagicMock(
                job_id="test-job",
                improvement_link_id=7,
                baseline_system_cost=1000.0,
                improved_system_cost=1100.0,
                system_cost_delta_pct=10.0,
                paradox_risk=0.8,
                recommendation="ABORT",
                iterations=45,
                execution_time_ms=60000,
                error_message="",
            )
        )
        
        result = await router.execute(
            "detect_braess_paradox",
            {
                "job_id": str(uuid.uuid4()),
                "link_id": 7,
            },
        )
        
        assert result.success is True
        assert result.result["paradox_risk"] == 0.8
        assert result.result["recommendation"] == "ABORT"
    
    @pytest.mark.asyncio
    async def test_execute_geometry_svg(self, router, mock_session):
        """Test routing to geometry SVG tool."""
        mock_geometry_result = {
            "success": True,
            "svg_count": 3,
            "design_type": "DDI",
        }
        
        with patch.object(
            router,
            "_execute_geometry_svg",
            new_callable=AsyncMock,
            return_value=mock_geometry_result,
        ):
            result = await router.execute(
                "generate_geometry_svg",
                {
                    "job_id": str(uuid.uuid4()),
                    "design_type": "DDI",
                },
            )
            
            assert result.success is True
            assert result.result["svg_count"] == 3
    
    @pytest.mark.asyncio
    async def test_execute_irc_compliance(self, router, mock_session):
        """Test routing to IRC compliance tool."""
        mock_compliance_result = {
            "success": True,
            "compliance_score": 85,
            "violation_count": 3,
        }
        
        with patch.object(
            router,
            "_execute_irc_compliance",
            new_callable=AsyncMock,
            return_value=mock_compliance_result,
        ):
            result = await router.execute(
                "verify_irc_compliance",
                {
                    "job_id": str(uuid.uuid4()),
                    "standards": ["IRC:106", "IRC:119"],
                },
            )
            
            assert result.success is True
            assert result.result["compliance_score"] == 85
    
    @pytest.mark.asyncio
    async def test_execute_measures_time(self, router, mock_physics_client):
        """Test that execution time is measured."""
        mock_physics_client.calculate_lwr_batch = AsyncMock(
            return_value=MagicMock(
                job_id="test-job",
                total_links_analyzed=50,
                critical_link_ids=[],
                execution_time_ms=3000,
                error_message="",
                results=[],
            )
        )
        
        result = await router.execute(
            "calculate_lwr_shockwaves",
            {"job_id": str(uuid.uuid4())},
        )
        
        assert result.execution_time_ms > 0
    
    @pytest.mark.asyncio
    async def test_execute_handles_exception(self, router):
        """Test that exceptions are caught and returned as errors."""
        with patch.object(
            router,
            "_route_tool",
            new_callable=AsyncMock,
            side_effect=Exception("Internal error"),
        ):
            result = await router.execute(
                "fetch_osm_topology",
                {
                    "job_id": str(uuid.uuid4()),
                    "lat": 12.9172,
                    "lon": 77.6412,
                    "radius_m": 500,
                },
            )
            
            assert result.success is False
            assert "Internal error" in result.error
    
    @pytest.mark.asyncio
    async def test_close_cleans_up_resources(self, router, mock_physics_client):
        """Test that close() cleans up resources."""
        await router.close()
        
        mock_physics_client.close.assert_called_once()
