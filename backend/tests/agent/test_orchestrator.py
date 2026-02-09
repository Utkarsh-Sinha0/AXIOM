"""
Tests for Agent Orchestrator.

TASK-5.6 validation tests.
"""

import uuid
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from app.agent.orchestrator import Orchestrator, run_analysis, SYSTEM_INSTRUCTION
from app.agent.stages import Stage


class TestSystemInstruction:
    """Test system instruction."""
    
    def test_instruction_exists(self):
        """Test system instruction is defined."""
        assert SYSTEM_INSTRUCTION is not None
        assert len(SYSTEM_INSTRUCTION) > 100
    
    def test_instruction_mentions_tools(self):
        """Test instruction mentions all tools."""
        tools = [
            "fetch_osm_topology",
            "calculate_lwr_shockwaves",
            "detect_braess_paradox",
            "generate_geometry_svg",
            "verify_irc_compliance",
        ]
        
        for tool in tools:
            assert tool in SYSTEM_INSTRUCTION
    
    def test_instruction_mentions_braess_threshold(self):
        """Test instruction mentions Braess risk threshold."""
        assert "0.7" in SYSTEM_INSTRUCTION or "70%" in SYSTEM_INSTRUCTION


class TestOrchestrator:
    """Test Orchestrator class."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        session.get = AsyncMock(return_value=None)
        session.commit = AsyncMock()
        return session
    
    @pytest.fixture
    def mock_cache(self):
        """Create mock cache service."""
        cache = AsyncMock()
        cache.publish = AsyncMock()
        return cache
    
    @pytest.fixture
    def mock_job(self):
        """Create mock analysis job."""
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.input_params = {
            "lat": 12.9172,
            "lon": 77.6412,
            "radius_m": 500,
        }
        job.created_at = datetime.utcnow()
        job.started_at = None
        job.completed_at = None
        job.error_message = None
        return job
    
    def test_orchestrator_creation(self, mock_session, mock_cache):
        """Test orchestrator can be created."""
        orchestrator = Orchestrator(mock_session, mock_cache)
        
        assert orchestrator is not None
        assert orchestrator._current_stage == Stage.INIT
    
    @pytest.mark.asyncio
    async def test_run_job_not_found(self, mock_session, mock_cache):
        """Test handling of job not found."""
        mock_session.get = AsyncMock(return_value=None)
        
        orchestrator = Orchestrator(mock_session, mock_cache)
        result = await orchestrator.run(uuid.uuid4())
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_run_updates_status(self, mock_session, mock_cache, mock_job):
        """Test that run updates job status to running."""
        mock_session.get = AsyncMock(return_value=mock_job)
        mock_session.add = MagicMock()
        mock_session.flush = AsyncMock()
        
        # Mock router to succeed
        mock_router = AsyncMock()
        mock_router.execute = AsyncMock(return_value=MagicMock(
            success=True,
            result={"node_count": 10, "edge_count": 15},
            execution_time_ms=1000,
        ))
        mock_router.close = AsyncMock()
        
        orchestrator = Orchestrator(
            mock_session,
            mock_cache,
            tool_router=mock_router,
        )
        
        # This will fail at some point but should update status first
        try:
            await orchestrator.run(mock_job.id)
        except Exception:
            pass
        
        # Job status should have been updated
        assert mock_session.commit.called


class TestBuildToolInput:
    """Test _build_tool_input method."""
    
    @pytest.fixture
    def mock_job(self):
        """Create mock job with params."""
        job = MagicMock()
        job.id = uuid.uuid4()
        job.input_params = {
            "lat": 12.9172,
            "lon": 77.6412,
            "radius_m": 500,
        }
        return job
    
    @pytest.mark.asyncio
    async def test_osm_fetch_input(self, mock_job):
        """Test OSM fetch tool input."""
        session = AsyncMock()
        cache = AsyncMock()
        
        orchestrator = Orchestrator(session, cache)
        input_data = await orchestrator._build_tool_input(Stage.OSM_FETCH, mock_job)
        
        assert input_data["job_id"] == str(mock_job.id)
        assert input_data["lat"] == 12.9172
        assert input_data["lon"] == 77.6412
        assert input_data["radius_m"] == 500
    
    @pytest.mark.asyncio
    async def test_physics_input(self, mock_job):
        """Test physics tool input."""
        session = AsyncMock()
        cache = AsyncMock()
        
        orchestrator = Orchestrator(session, cache)
        input_data = await orchestrator._build_tool_input(Stage.PHYSICS_BASELINE, mock_job)
        
        assert input_data["job_id"] == str(mock_job.id)
    
    @pytest.mark.asyncio
    async def test_geometry_design_with_braess_risk(self, mock_job):
        """Test geometry design switches to SIGNAL on high Braess risk."""
        session = AsyncMock()
        cache = AsyncMock()
        
        orchestrator = Orchestrator(session, cache)
        orchestrator._braess_high_risk = True
        
        input_data = await orchestrator._build_tool_input(Stage.GEOMETRY_DESIGN, mock_job)
        
        assert input_data["design_type"] == "SIGNAL"
    
    @pytest.mark.asyncio
    async def test_geometry_design_default(self, mock_job):
        """Test geometry design defaults to DDI."""
        session = AsyncMock()
        cache = AsyncMock()
        
        orchestrator = Orchestrator(session, cache)
        orchestrator._braess_high_risk = False
        
        input_data = await orchestrator._build_tool_input(Stage.GEOMETRY_DESIGN, mock_job)
        
        assert input_data["design_type"] == "DDI"

    @pytest.mark.asyncio
    async def test_sumo_input_normalizes_dict_scenarios(self, mock_job):
        """SUMO stage must normalize dict metadata into scenario list."""
        session = AsyncMock()
        session.get = AsyncMock(return_value=None)
        cache = AsyncMock()

        mock_job.input_params.update(
            {
                "sumo_scenarios": {
                    "selected": "balanced",
                    "runs": [
                        {"scenario": "baseline"},
                        {"scenario": "max_safety"},
                        {"scenario": "balanced"},
                    ],
                }
            }
        )

        orchestrator = Orchestrator(session, cache)
        orchestrator._get_top_designs = AsyncMock(return_value=[])

        input_data = await orchestrator._build_tool_input(Stage.SUMO_DETAILED, mock_job)

        # Legacy persisted scenario keys must normalize to canonical keys.
        assert input_data["scenarios"] == ["baseline", "safety", "balanced"]

    @pytest.mark.asyncio
    async def test_sumo_input_falls_back_to_baseline_for_invalid_payload(self, mock_job):
        """SUMO stage should never emit non-array scenario payloads."""
        session = AsyncMock()
        session.get = AsyncMock(return_value=None)
        cache = AsyncMock()

        mock_job.input_params.update({"sumo_scenarios": {"run_count": 4}})

        orchestrator = Orchestrator(session, cache)
        orchestrator._get_top_designs = AsyncMock(return_value=[])

        input_data = await orchestrator._build_tool_input(Stage.SUMO_DETAILED, mock_job)

        assert input_data["scenarios"] == ["baseline"]


class TestHandleStageResult:
    """Test _handle_stage_result method."""
    
    @pytest.mark.asyncio
    async def test_braess_high_risk_detection(self):
        """Test detection of high Braess risk."""
        session = AsyncMock()
        session.add = MagicMock()
        session.flush = AsyncMock()
        
        cache = AsyncMock()
        cache.publish = AsyncMock()
        
        orchestrator = Orchestrator(session, cache)
        
        # Simulate high risk result
        result = {"paradox_risk": 0.8, "recommendation": "ABORT"}
        
        await orchestrator._handle_stage_result(
            Stage.BRAESS_ANALYSIS,
            result,
            uuid.uuid4(),
        )
        
        assert orchestrator._braess_high_risk is True
    
    @pytest.mark.asyncio
    async def test_braess_low_risk_no_flag(self):
        """Test low Braess risk doesn't set flag."""
        session = AsyncMock()
        cache = AsyncMock()
        cache.publish = AsyncMock()
        
        orchestrator = Orchestrator(session, cache)
        
        # Simulate low risk result
        result = {"paradox_risk": 0.3, "recommendation": "PROCEED"}
        
        await orchestrator._handle_stage_result(
            Stage.BRAESS_ANALYSIS,
            result,
            uuid.uuid4(),
        )
        
        assert orchestrator._braess_high_risk is False


class TestRunAnalysisFunction:
    """Test run_analysis convenience function."""
    
    @pytest.mark.asyncio
    async def test_run_analysis_creates_orchestrator(self):
        """Test that run_analysis creates and uses orchestrator."""
        session = AsyncMock()
        session.get = AsyncMock(return_value=None)
        
        cache = AsyncMock()
        
        result = await run_analysis(uuid.uuid4(), session, cache)
        
        # Should return False since job not found
        assert result is False
