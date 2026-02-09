"""
Tests for Verify IRC Compliance Agent Tool.

Note: These tests require the google-genai package to be installed.
Tests are skipped if the package is not available.
"""

import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock


# Try to import, skip tests if dependencies missing
try:
    from app.agent.tools.compliance import (
        VerifyComplianceTool,
        ComplianceResult,
        COMPLIANCE_TOOL_SCHEMA,
    )
    HAS_DEPENDENCIES = True
except ImportError:
    HAS_DEPENDENCIES = False
    # Define minimal stubs for collection
    VerifyComplianceTool = None
    ComplianceResult = None
    COMPLIANCE_TOOL_SCHEMA = None


pytestmark = pytest.mark.skipif(
    not HAS_DEPENDENCIES,
    reason="google-genai SDK not installed"
)


class TestComplianceResult:
    """Test ComplianceResult dataclass."""
    
    def test_to_dict(self):
        """Test converting result to dictionary."""
        result = ComplianceResult(
            success=True,
            job_id="test-id",
            compliance_score=85,
            violation_count=3,
            standards_checked=["IRC:106", "IRC:119"],
            violations=[{"rule": "test"}],
            recommendations=[{"action": "test"}],
            summary="Test summary",
            execution_time_ms=100,
        )
        
        data = result.to_dict()
        
        assert data["success"] is True
        assert data["compliance_score"] == 85
        assert data["violation_count"] == 3
        assert len(data["violations"]) <= 10  # Limited for response size
        assert len(data["recommendations"]) <= 5  # Top 5 only
    
    def test_error_result(self):
        """Test error result."""
        result = ComplianceResult(
            success=False,
            job_id="test-id",
            compliance_score=0,
            violation_count=0,
            standards_checked=[],
            error="Test error",
        )
        
        data = result.to_dict()
        
        assert data["success"] is False
        assert data["error"] == "Test error"


class TestComplianceToolSchema:
    """Test tool schema."""
    
    def test_tool_schema(self):
        """Test tool schema is valid."""
        assert COMPLIANCE_TOOL_SCHEMA["name"] == "verify_irc_compliance"
        assert "parameters" in COMPLIANCE_TOOL_SCHEMA
        assert "job_id" in COMPLIANCE_TOOL_SCHEMA["parameters"]["properties"]


class TestVerifyComplianceTool:
    """Test VerifyComplianceTool."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        return session
    
    @pytest.fixture
    def tool(self, mock_session):
        """Create tool with mock session."""
        return VerifyComplianceTool(mock_session)
    
    @pytest.mark.asyncio
    async def test_execute_invalid_job_id(self, tool):
        """Test with invalid job_id."""
        result = await tool.execute(
            job_id="not-a-uuid",
        )
        
        assert result["success"] is False
        assert "invalid job_id" in result["error"].lower()
    
    @pytest.mark.asyncio
    async def test_execute_invalid_standard(self, tool):
        """Test with invalid standard."""
        result = await tool.execute(
            job_id=str(uuid.uuid4()),
            standards=["IRC:999"],  # Invalid
        )
        
        assert result["success"] is False
        assert "invalid standard" in result["error"].lower()
    
    @pytest.mark.asyncio
    async def test_execute_with_explicit_data(self, tool):
        """Test execution with explicit data."""
        junction_data = tool.get_example_junction_data()
        signal_data = tool.get_example_signal_data()
        
        result = await tool.execute_with_explicit_data(
            job_id=str(uuid.uuid4()),
            junction_data=junction_data,
            signal_data=signal_data,
        )
        
        assert result["success"] is True
        assert "compliance_score" in result
        assert 0 <= result["compliance_score"] <= 100
    
    def test_get_example_junction_data(self, tool):
        """Test example junction data helper."""
        data = tool.get_example_junction_data()
        
        assert "lane_width_m" in data
        assert "highway_type" in data
        assert "weaving_length_m" in data
    
    def test_get_example_signal_data(self, tool):
        """Test example signal data helper."""
        data = tool.get_example_signal_data()
        
        assert "cycle_time_sec" in data
        assert "phases" in data
        assert len(data["phases"]) > 0
