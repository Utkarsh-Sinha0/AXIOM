"""
Tests for Thought Logger.

TASK-5.5 and TASK-8.4 validation tests.
"""

import uuid
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
import sys
from pathlib import Path
import importlib.util

# Use direct file imports to avoid agent package __init__.py which imports gemini_client
backend_path = Path(__file__).parent.parent.parent

# Import stages directly
stages_path = backend_path / "app" / "agent" / "stages.py"
stages_spec = importlib.util.spec_from_file_location("stages_direct", stages_path)
stages_module = importlib.util.module_from_spec(stages_spec)  # type: ignore
stages_spec.loader.exec_module(stages_module)  # type: ignore
Stage = stages_module.Stage

# Import thought_logger directly
thought_logger_path = backend_path / "app" / "agent" / "thought_logger.py"
spec = importlib.util.spec_from_file_location("thought_logger_direct", thought_logger_path)
thought_logger_module = importlib.util.module_from_spec(spec)  # type: ignore

# Make Stage available to thought_logger module
thought_logger_module.Stage = Stage
sys.modules['app.agent.stages'] = stages_module

spec.loader.exec_module(thought_logger_module)  # type: ignore
ThoughtLogger = thought_logger_module.ThoughtLogger


class TestThoughtLogger:
    """Test ThoughtLogger class."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        session.add = MagicMock()
        session.flush = AsyncMock()
        return session
    
    @pytest.fixture
    def mock_cache(self):
        """Create mock cache service."""
        cache = AsyncMock()
        cache.publish = AsyncMock()
        return cache
    
    @pytest.fixture
    def logger(self, mock_session, mock_cache):
        """Create thought logger."""
        return ThoughtLogger(mock_session, mock_cache)
    
    def test_logger_creation(self, logger):
        """Test logger can be created."""
        assert logger is not None
    
    @pytest.mark.asyncio
    async def test_log_thought_creates_record(self, logger, mock_session):
        """Test that log() creates database record."""
        job_id = uuid.uuid4()
        
        thought = await logger.log(
            job_id=job_id,
            stage=Stage.OSM_FETCH,
            thought_text="Fetching road network data",
        )
        
        # Verify session.add was called
        mock_session.add.assert_called_once()
        mock_session.flush.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_log_thought_publishes_to_redis(self, logger, mock_cache):
        """Test that log() publishes to Redis."""
        job_id = uuid.uuid4()
        
        await logger.log(
            job_id=job_id,
            stage=Stage.OSM_FETCH,
            thought_text="Fetching road network data",
        )
        
        # Verify Redis publish was called
        mock_cache.publish.assert_called_once()
        
        # Check channel name
        channel, message = mock_cache.publish.call_args[0]
        assert channel == f"ws:job:{job_id}"
        assert message["type"] == "thought"
        assert message["stage"] == "OSM_FETCH"
    
    @pytest.mark.asyncio
    async def test_log_with_tool_info(self, logger, mock_session, mock_cache):
        """Test logging with tool information."""
        job_id = uuid.uuid4()
        
        thought = await logger.log(
            job_id=job_id,
            stage=Stage.OSM_FETCH,
            thought_text="Calling OSM fetch tool",
            tool_name="fetch_osm_topology",
            tool_input={"lat": 12.9, "lon": 77.6, "radius_m": 500},
            tool_output={"node_count": 45},
            execution_time_ms=14000,
        )
        
        # Verify tool info in Redis message
        _, message = mock_cache.publish.call_args[0]
        assert message["tool_name"] == "fetch_osm_topology"
        assert message["execution_time_ms"] == 14000
    
    @pytest.mark.asyncio
    async def test_step_number_auto_increment(self, logger, mock_session, mock_cache):
        """Test automatic step number increment."""
        job_id = uuid.uuid4()
        
        # First thought
        await logger.log(job_id=job_id, stage=Stage.INIT, thought_text="Step 0")
        _, msg1 = mock_cache.publish.call_args[0]
        
        # Second thought
        await logger.log(job_id=job_id, stage=Stage.OSM_FETCH, thought_text="Step 1")
        _, msg2 = mock_cache.publish.call_args[0]
        
        assert msg1["step"] == 0
        assert msg2["step"] == 1
    
    @pytest.mark.asyncio
    async def test_log_init(self, logger, mock_cache):
        """Test log_init helper."""
        job_id = uuid.uuid4()
        
        thought = await logger.log_init(
            job_id=job_id,
            lat=12.9172,
            lon=77.6412,
            radius_m=500,
        )
        
        _, message = mock_cache.publish.call_args[0]
        assert "12.9172" in message["text"]
        assert "77.6412" in message["text"]
        assert "500" in message["text"]
    
    @pytest.mark.asyncio
    async def test_log_stage_start(self, logger, mock_cache):
        """Test log_stage_start helper."""
        job_id = uuid.uuid4()
        
        await logger.log_stage_start(job_id=job_id, stage=Stage.PHYSICS_BASELINE)
        
        _, message = mock_cache.publish.call_args[0]
        assert Stage.PHYSICS_BASELINE.display_name in message["text"]
    
    @pytest.mark.asyncio
    async def test_log_tool_call(self, logger, mock_cache):
        """Test log_tool_call helper."""
        job_id = uuid.uuid4()
        
        await logger.log_tool_call(
            job_id=job_id,
            stage=Stage.OSM_FETCH,
            tool_name="fetch_osm_topology",
            tool_input={"lat": 12.9},
        )
        
        _, message = mock_cache.publish.call_args[0]
        assert message["tool_name"] == "fetch_osm_topology"
    
    @pytest.mark.asyncio
    async def test_log_tool_result(self, logger, mock_cache):
        """Test log_tool_result helper."""
        job_id = uuid.uuid4()
        
        await logger.log_tool_result(
            job_id=job_id,
            stage=Stage.OSM_FETCH,
            tool_name="fetch_osm_topology",
            tool_output={"node_count": 45, "edge_count": 60},
            execution_time_ms=14000,
        )
        
        _, message = mock_cache.publish.call_args[0]
        assert message["execution_time_ms"] == 14000
    
    @pytest.mark.asyncio
    async def test_log_error(self, logger, mock_cache):
        """Test log_error helper."""
        job_id = uuid.uuid4()
        
        await logger.log_error(
            job_id=job_id,
            stage=Stage.PHYSICS_BASELINE,
            error="gRPC timeout",
            tool_name="calculate_lwr_shockwaves",
        )
        
        _, message = mock_cache.publish.call_args[0]
        assert message["stage"] == "FAILED"
        assert "gRPC timeout" in message["text"]
    
    @pytest.mark.asyncio
    async def test_log_done(self, logger, mock_cache):
        """Test log_done helper."""
        job_id = uuid.uuid4()
        
        await logger.log_done(
            job_id=job_id,
            summary="Analysis complete in 155s",
        )
        
        _, message = mock_cache.publish.call_args[0]
        assert message["stage"] == "DONE"
        assert message["progress_percent"] == 100
    
    @pytest.mark.asyncio
    async def test_publish_status_update(self, logger, mock_cache):
        """Test publish_status_update."""
        job_id = uuid.uuid4()
        
        await logger.publish_status_update(
            job_id=job_id,
            status="running",
            stage=Stage.PHYSICS_BASELINE,
            message="Processing",
        )
        
        channel, message = mock_cache.publish.call_args[0]
        assert channel == f"ws:job:{job_id}"
        assert message["type"] == "status"
        assert message["status"] == "running"
    
    @pytest.mark.asyncio
    async def test_redis_publish_failure_doesnt_crash(self, logger, mock_cache):
        """Test that Redis publish failure doesn't crash the logger."""
        mock_cache.publish = AsyncMock(side_effect=Exception("Redis down"))
        
        job_id = uuid.uuid4()
        
        # This should not raise
        thought = await logger.log(
            job_id=job_id,
            stage=Stage.INIT,
            thought_text="Test",
        )
        
        assert thought is not None
    
    def test_reset_step_counter(self, logger):
        """Test reset_step_counter."""
        job_id = uuid.uuid4()
        
        # Simulate some steps
        logger._step_counter[job_id] = 5
        
        logger.reset_step_counter(job_id)
        
        assert job_id not in logger._step_counter


class TestSummarizeToolOutput:
    """Test _summarize_tool_output method."""
    
    @pytest.fixture
    def logger(self):
        """Create thought logger."""
        return ThoughtLogger(AsyncMock(), AsyncMock())
    
    def test_summarize_osm_fetch(self, logger):
        """Test OSM fetch output summarization."""
        output = {
            "node_count": 45,
            "edge_count": 60,
            "junction_count": 12,
            "signal_count": 5,
            "cached": True,
        }
        
        summary = logger._summarize_tool_output("fetch_osm_topology", output)
        
        assert "45 nodes" in summary
        assert "60 edges" in summary
        assert "cache" in summary.lower()
    
    def test_summarize_lwr(self, logger):
        """Test LWR output summarization."""
        output = {
            "total_links_analyzed": 50,
            "critical_count": 3,
        }
        
        summary = logger._summarize_tool_output("calculate_lwr_shockwaves", output)
        
        assert "50" in summary
        assert "3" in summary
        assert "critical" in summary.lower()
    
    def test_summarize_braess(self, logger):
        """Test Braess paradox output summarization."""
        output = {
            "paradox_risk": 0.75,
            "recommendation": "ABORT",
            "system_cost_delta_pct": 8.5,
        }
        
        summary = logger._summarize_tool_output("detect_braess_paradox", output)
        
        assert "75%" in summary
        assert "ABORT" in summary
    
    def test_summarize_geometry(self, logger):
        """Test geometry output summarization."""
        output = {
            "svg_count": 3,
            "design_type": "DDI",
        }
        
        summary = logger._summarize_tool_output("generate_geometry_svg", output)
        
        assert "3" in summary
        assert "DDI" in summary
    
    def test_summarize_compliance(self, logger):
        """Test compliance output summarization."""
        output = {
            "compliance_score": 85,
            "violation_count": 3,
        }
        
        summary = logger._summarize_tool_output("verify_irc_compliance", output)
        
        assert "85" in summary
        assert "3" in summary
    
    def test_summarize_unknown_tool(self, logger):
        """Test unknown tool summarization."""
        summary = logger._summarize_tool_output("unknown_tool", {"foo": "bar"})
        
        assert "unknown_tool" in summary
        assert "completed" in summary.lower()
