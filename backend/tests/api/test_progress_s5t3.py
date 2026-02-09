"""
Test for Sprint 5-T3: Simulation progress events.
"""

import asyncio
import pytest
from uuid import uuid4

from app.application.services.progress_service import ProgressEventService


class TestProgressEvents:
    """Test progress event emission."""

    @pytest.mark.asyncio
    async def test_emit_progress_event(self):
        """Test emitting a progress event."""
        service = ProgressEventService()
        job_id = uuid4()
        
        # Mock pubsub to capture published messages
        published_messages = []
        
        class MockPubSub:
            async def publish(self, channel, message):
                published_messages.append((channel, message))
        
        service._pubsub = MockPubSub()
        
        # Emit progress event
        await service.emit_progress(
            job_id=job_id,
            stage="PHYSICS_BASELINE",
            stage_display="Physics Baseline Analysis",
            progress_percent=45,
            message="Analyzing traffic flow patterns",
            step=3,
            total_steps=7
        )
        
        # Verify message was published
        assert len(published_messages) == 1
        channel, message = published_messages[0]
        
        assert channel == f"ws:job:{job_id}"
        assert message["type"] == "progress"
        assert message["job_id"] == str(job_id)
        assert message["stage"] == "PHYSICS_BASELINE"
        assert message["stage_display"] == "Physics Baseline Analysis"
        assert message["progress_percent"] == 45
        assert message["message"] == "Analyzing traffic flow patterns"
        assert message["step"] == 3
        assert message["total_steps"] == 7
        assert "timestamp" in message

    @pytest.mark.asyncio
    async def test_emit_status_event(self):
        """Test emitting a status event."""
        service = ProgressEventService()
        job_id = uuid4()
        
        published_messages = []
        
        class MockPubSub:
            async def publish(self, channel, message):
                published_messages.append((channel, message))
        
        service._pubsub = MockPubSub()
        
        # Emit status event
        await service.emit_status(
            job_id=job_id,
            status="running",
            message="Analysis started"
        )
        
        # Verify message was published
        assert len(published_messages) == 1
        channel, message = published_messages[0]
        
        assert channel == f"ws:job:{job_id}"
        assert message["type"] == "status"
        assert message["job_id"] == str(job_id)
        assert message["status"] == "running"
        assert message["message"] == "Analysis started"
        assert "timestamp" in message

    @pytest.mark.asyncio
    async def test_emit_thought_event(self):
        """Test emitting a thought event."""
        service = ProgressEventService()
        job_id = uuid4()
        
        published_messages = []
        
        class MockPubSub:
            async def publish(self, channel, message):
                published_messages.append((channel, message))
        
        service._pubsub = MockPubSub()
        
        # Emit thought event
        await service.emit_thought(
            job_id=job_id,
            step=2,
            stage="OSM_FETCH",
            stage_display="Fetching OSM Data",
            progress_percent=25,
            text="Detected 47 junctions in analysis area"
        )
        
        # Verify message was published
        assert len(published_messages) == 1
        channel, message = published_messages[0]
        
        assert channel == f"ws:job:{job_id}"
        assert message["type"] == "thought"
        assert message["job_id"] == str(job_id)
        assert message["step"] == 2
        assert message["stage"] == "OSM_FETCH"
        assert message["stage_display"] == "Fetching OSM Data"
        assert message["progress_percent"] == 25
        assert message["text"] == "Detected 47 junctions in analysis area"
        assert "timestamp" in message

    @pytest.mark.asyncio
    async def test_emit_error_event(self):
        """Test emitting an error event."""
        service = ProgressEventService()
        job_id = uuid4()
        
        published_messages = []
        
        class MockPubSub:
            async def publish(self, channel, message):
                published_messages.append((channel, message))
        
        service._pubsub = MockPubSub()
        
        # Emit error event
        await service.emit_error(
            job_id=job_id,
            error_type="SIMULATION_TIMEOUT",
            message="Simulation timed out after 300 seconds",
            details={"timeout_seconds": 300, "stage": "PHYSICS_SIMULATION"}
        )
        
        # Verify message was published
        assert len(published_messages) == 1
        channel, message = published_messages[0]
        
        assert channel == f"ws:job:{job_id}"
        assert message["type"] == "error"
        assert message["job_id"] == str(job_id)
        assert message["error_type"] == "SIMULATION_TIMEOUT"
        assert message["message"] == "Simulation timed out after 300 seconds"
        assert message["details"]["timeout_seconds"] == 300
        assert message["details"]["stage"] == "PHYSICS_SIMULATION"
        assert "timestamp" in message

    @pytest.mark.asyncio
    async def test_emit_complete_event(self):
        """Test emitting a completion event."""
        service = ProgressEventService()
        job_id = uuid4()
        
        published_messages = []
        
        class MockPubSub:
            async def publish(self, channel, message):
                published_messages.append((channel, message))
        
        service._pubsub = MockPubSub()
        
        # Emit completion event
        await service.emit_complete(
            job_id=job_id,
            status="completed",
            message="Analysis completed successfully",
            results_url="/api/v1/results/12345"
        )
        
        # Verify message was published
        assert len(published_messages) == 1
        channel, message = published_messages[0]
        
        assert channel == f"ws:job:{job_id}"
        assert message["type"] == "complete"
        assert message["job_id"] == str(job_id)
        assert message["status"] == "completed"
        assert message["message"] == "Analysis completed successfully"
        assert message["results_url"] == "/api/v1/results/12345"
        assert "timestamp" in message


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
