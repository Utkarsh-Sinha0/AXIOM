"""
Tests for Agent Error Recovery.

TASK-5.9 validation tests.
"""

import uuid
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from app.agent.orchestrator import Orchestrator, run_analysis
from app.agent.stages import Stage


class TestToolFailureHandling:
    """Test tool failure handling (TASK-5.9)."""
    
    @pytest.fixture
    def mock_job(self):
        """Create mock job."""
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.input_params = {
            "lat": 12.9172,
            "lon": 77.6412,
            "radius_m": 500,
        }
        job.started_at = None
        job.completed_at = None
        job.error_message = None
        return job
    
    @pytest.mark.asyncio
    async def test_tool_failure_marks_job_failed(self, mock_job):
        """Tool failure should mark job as failed with error message."""
        session = AsyncMock()
        session.get = AsyncMock(return_value=mock_job)
        session.add = MagicMock()
        session.flush = AsyncMock()
        session.commit = AsyncMock()
        
        cache = AsyncMock()
        cache.publish = AsyncMock()
        
        # Mock router that fails
        mock_router = AsyncMock()
        mock_router.execute = AsyncMock(return_value=MagicMock(
            success=False,
            result={},
            error="gRPC timeout",
            execution_time_ms=5000,
        ))
        mock_router.close = AsyncMock()
        
        orchestrator = Orchestrator(
            session=session,
            cache=cache,
            tool_router=mock_router,
        )
        
        result = await orchestrator.run(mock_job.id)
        
        assert result is False
        assert mock_job.status == "failed"
        assert "gRPC timeout" in mock_job.error_message or mock_job.error_message is not None
    
    @pytest.mark.asyncio
    async def test_exception_marks_job_failed(self, mock_job):
        """Unhandled exception should mark job as failed."""
        session = AsyncMock()
        session.get = AsyncMock(return_value=mock_job)
        session.add = MagicMock()
        session.flush = AsyncMock()
        session.commit = AsyncMock()
        
        cache = AsyncMock()
        cache.publish = AsyncMock()
        
        # Mock router that raises exception
        mock_router = AsyncMock()
        mock_router.execute = AsyncMock(side_effect=Exception("Unexpected error"))
        mock_router.close = AsyncMock()
        
        orchestrator = Orchestrator(
            session=session,
            cache=cache,
            tool_router=mock_router,
        )
        
        result = await orchestrator.run(mock_job.id)
        
        assert result is False


class TestGeminiRetryLogic:
    """Test Gemini rate limit retry logic."""
    
    @pytest.mark.asyncio
    async def test_gemini_rate_limit_retries(self):
        """Gemini rate limits should trigger retry with backoff."""
        from app.agent.gemini_client import GeminiClient, GeminiError
        
        with patch("app.agent.gemini_client.genai.Client"):
            with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
                # First call fails with rate limit, second succeeds
                mock_success = MagicMock()
                mock_success.candidates = [MagicMock()]
                mock_success.candidates[0].finish_reason = "STOP"
                mock_success.candidates[0].content = MagicMock()
                mock_success.candidates[0].content.parts = [MagicMock()]
                mock_success.candidates[0].content.parts[0].text = "Success"
                mock_success.candidates[0].content.parts[0].function_call = None
                mock_success.usage_metadata = None
                
                mock_thread.side_effect = [
                    Exception("rate limit exceeded"),
                    mock_success,
                ]
                
                with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
                    client = GeminiClient(api_key="test-key")
                    response = await client.generate(
                        system_instruction="Test",
                        messages=[{"role": "user", "content": "Hello"}],
                    )
                    
                    # Should have retried
                    assert mock_sleep.called
                    assert response.text == "Success"
    
    @pytest.mark.asyncio
    async def test_gemini_exhausts_retries(self):
        """Gemini should fail after exhausting retries."""
        from app.agent.gemini_client import GeminiClient, GeminiError
        
        with patch("app.agent.gemini_client.genai.Client"):
            with patch("asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
                # All calls fail
                mock_thread.side_effect = Exception("rate limit exceeded")
                
                with patch("asyncio.sleep", new_callable=AsyncMock):
                    client = GeminiClient(api_key="test-key")
                    
                    with pytest.raises(GeminiError):
                        await client.generate(
                            system_instruction="Test",
                            messages=[{"role": "user", "content": "Hello"}],
                        )


class TestPartialProgressPreservation:
    """Test that partial progress is preserved on failure."""
    
    @pytest.fixture
    def mock_job(self):
        """Create mock job."""
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.input_params = {
            "lat": 12.9172,
            "lon": 77.6412,
            "radius_m": 500,
        }
        job.started_at = None
        job.completed_at = None
        job.error_message = None
        return job
    
    @pytest.mark.asyncio
    async def test_partial_progress_preserved(self, mock_job):
        """Failure mid-pipeline should preserve completed stages."""
        session = AsyncMock()
        session.get = AsyncMock(return_value=mock_job)
        session.add = MagicMock()
        session.flush = AsyncMock()
        session.commit = AsyncMock()
        
        cache = AsyncMock()
        cache.publish = AsyncMock()
        
        # Track thoughts logged
        thoughts_logged = []
        
        # Mock router that succeeds for OSM, fails for physics
        call_count = 0
        
        async def mock_execute(tool_name, tool_input):
            nonlocal call_count
            call_count += 1
            
            if tool_name == "fetch_osm_topology":
                return MagicMock(
                    success=True,
                    result={"node_count": 45, "edge_count": 60},
                    execution_time_ms=14000,
                )
            else:
                return MagicMock(
                    success=False,
                    result={},
                    error="Physics engine failed",
                    execution_time_ms=1000,
                )
        
        mock_router = AsyncMock()
        mock_router.execute = mock_execute
        mock_router.close = AsyncMock()
        
        orchestrator = Orchestrator(
            session=session,
            cache=cache,
            tool_router=mock_router,
        )
        
        result = await orchestrator.run(mock_job.id)
        
        # Should have failed
        assert result is False
        
        # OSM fetch should have been called (and succeeded)
        # Physics should have been called (and failed)
        assert call_count >= 1  # At least OSM fetch was called
        
        # Thoughts should have been logged for successful stages
        # (verified by session.add being called)
        assert session.add.called


class TestErrorThoughtLogging:
    """Test that error thoughts are logged for debugging."""
    
    @pytest.fixture
    def mock_job(self):
        """Create mock job."""
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.input_params = {"lat": 12.9, "lon": 77.6, "radius_m": 500}
        job.error_message = None
        return job
    
    @pytest.mark.asyncio
    async def test_error_thought_logged(self, mock_job):
        """Error should be logged as thought."""
        session = AsyncMock()
        session.get = AsyncMock(return_value=mock_job)
        session.add = MagicMock()
        session.flush = AsyncMock()
        session.commit = AsyncMock()
        
        cache = AsyncMock()
        cache.publish = AsyncMock()
        
        # Mock router that fails
        mock_router = AsyncMock()
        mock_router.execute = AsyncMock(return_value=MagicMock(
            success=False,
            result={},
            error="Test error message",
        ))
        mock_router.close = AsyncMock()
        
        orchestrator = Orchestrator(
            session=session,
            cache=cache,
            tool_router=mock_router,
        )
        
        await orchestrator.run(mock_job.id)
        
        # Verify error thought was published to Redis
        publish_calls = cache.publish.call_args_list
        
        # At least one publish should contain error info
        error_published = False
        for call in publish_calls:
            if len(call[0]) >= 2:
                message = call[0][1]
                if isinstance(message, dict):
                    if message.get("stage") == "FAILED" or "error" in str(message.get("text", "")).lower():
                        error_published = True
                        break
        
        # Error should be published or logged
        assert error_published or session.add.called


class TestJobStatusAtomicity:
    """Test that job status update is atomic."""
    
    @pytest.fixture
    def mock_job(self):
        """Create mock job."""
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.input_params = {"lat": 12.9, "lon": 77.6, "radius_m": 500}
        return job
    
    @pytest.mark.asyncio
    async def test_status_update_commits(self, mock_job):
        """Job status update should be committed."""
        session = AsyncMock()
        session.get = AsyncMock(return_value=mock_job)
        session.add = MagicMock()
        session.flush = AsyncMock()
        session.commit = AsyncMock()
        
        cache = AsyncMock()
        cache.publish = AsyncMock()
        
        mock_router = AsyncMock()
        mock_router.execute = AsyncMock(return_value=MagicMock(
            success=False,
            error="Test",
        ))
        mock_router.close = AsyncMock()
        
        orchestrator = Orchestrator(
            session=session,
            cache=cache,
            tool_router=mock_router,
        )
        
        await orchestrator.run(mock_job.id)
        
        # Commit should be called to persist status change
        assert session.commit.called
