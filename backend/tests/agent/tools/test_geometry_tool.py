"""
Tests for Generate Geometry SVG Agent Tool.

Note: These tests require the google-genai package to be installed.
Tests are skipped if the package is not available.
"""

import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock


# Try to import, skip tests if dependencies missing
try:
    from app.agent.tools.geometry import (
        GenerateGeometryTool,
        GeometryResult,
        DesignType,
        GEOMETRY_TOOL_SCHEMA,
    )
    HAS_DEPENDENCIES = True
except ImportError:
    HAS_DEPENDENCIES = False
    # Define minimal stubs for collection
    GenerateGeometryTool = None
    GeometryResult = None
    DesignType = None
    GEOMETRY_TOOL_SCHEMA = None


pytestmark = pytest.mark.skipif(
    not HAS_DEPENDENCIES,
    reason="google-genai SDK not installed"
)


class TestDesignType:
    """Test DesignType enum."""
    
    def test_valid_design_types(self):
        """Test all valid design types."""
        assert DesignType.DDI.value == "DDI"
        assert DesignType.TURBO.value == "TURBO"
        assert DesignType.SIGNAL.value == "SIGNAL"
    
    def test_design_type_from_string(self):
        """Test creating design type from string."""
        assert DesignType("DDI") == DesignType.DDI
        assert DesignType("TURBO") == DesignType.TURBO
        assert DesignType("SIGNAL") == DesignType.SIGNAL


class TestGeometryResult:
    """Test GeometryResult dataclass."""
    
    def test_to_dict(self):
        """Test converting result to dictionary."""
        result = GeometryResult(
            success=True,
            job_id="test-id",
            design_type="DDI",
            svg_count=2,
            svgs={"J1_ddi": "<svg>...</svg>"},
            metadata={"type": "DDI"},
            execution_time_ms=100,
        )
        
        data = result.to_dict()
        
        assert data["success"] is True
        assert data["job_id"] == "test-id"
        assert data["svg_count"] == 2
        assert "junction_ids" in data
    
    def test_error_result(self):
        """Test error result."""
        result = GeometryResult(
            success=False,
            job_id="test-id",
            design_type="DDI",
            svg_count=0,
            error="Test error",
        )
        
        data = result.to_dict()
        
        assert data["success"] is False
        assert data["error"] == "Test error"


class TestGeometryToolSchema:
    """Test tool schema."""
    
    def test_tool_schema(self):
        """Test tool schema is valid."""
        assert GEOMETRY_TOOL_SCHEMA["name"] == "generate_geometry_svg"
        assert "parameters" in GEOMETRY_TOOL_SCHEMA
        assert "job_id" in GEOMETRY_TOOL_SCHEMA["parameters"]["properties"]
        assert "design_type" in GEOMETRY_TOOL_SCHEMA["parameters"]["properties"]


class TestGenerateGeometryTool:
    """Test GenerateGeometryTool."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        return session
    
    @pytest.fixture
    def tool(self, mock_session):
        """Create tool with mock session."""
        return GenerateGeometryTool(mock_session)
    
    @pytest.mark.asyncio
    async def test_execute_invalid_job_id(self, tool):
        """Test with invalid job_id."""
        result = await tool.execute(
            job_id="not-a-uuid",
            design_type="DDI",
        )
        
        assert result["success"] is False
        assert "invalid job_id" in result["error"].lower()
    
    @pytest.mark.asyncio
    async def test_execute_invalid_design_type(self, tool):
        """Test with invalid design_type."""
        result = await tool.execute(
            job_id=str(uuid.uuid4()),
            design_type="INVALID",
        )
        
        assert result["success"] is False
        assert "design_type" in result["error"].lower()
    
    @pytest.mark.asyncio
    async def test_execute_no_corridor(self, tool, mock_session):
        """Test when no corridor exists for job."""
        # Mock no corridor found
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute.return_value = mock_result
        
        result = await tool.execute(
            job_id=str(uuid.uuid4()),
            design_type="DDI",
        )
        
        assert result["success"] is False
        assert "corridor" in result["error"].lower()
