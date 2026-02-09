"""
Test for Sprint 5 Demo validation.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from sprint5_demo import Sprint5Demo


class TestSprint5Demo:
    """Test Sprint 5 demo functionality."""

    @pytest.mark.asyncio
    async def test_demo_initialization(self):
        """Test demo initialization."""
        demo = Sprint5Demo()
        
        # Mock services
        with patch('sprint5_demo.get_progress_service') as mock_progress, \
             patch('sprint5_demo.get_notification_service') as mock_notification, \
             patch('sprint5_demo.get_pubsub') as mock_pubsub:
            
            mock_progress.return_value = AsyncMock()
            mock_notification.return_value = AsyncMock()
            mock_pubsub.return_value = AsyncMock()
            
            await demo.setup()
            
            assert demo.job_id is not None
            assert demo.progress_service is not None
            assert demo.notification_service is not None
            assert demo.pubsub is not None

    @pytest.mark.asyncio
    async def test_full_analysis_simulation(self):
        """Test full analysis simulation."""
        demo = Sprint5Demo()
        demo.job_id = uuid4()
        
        # Mock services
        mock_progress = AsyncMock()
        mock_notification = AsyncMock()
        
        with patch.object(demo, 'progress_service', mock_progress), \
             patch.object(demo, 'notification_service', mock_notification):
            
            await demo.simulate_full_analysis()
            
            # Verify progress events were emitted
            assert mock_progress.emit_status.called
            assert mock_progress.emit_progress.called
            assert mock_progress.emit_thought.called
            assert mock_progress.emit_complete.called
            
            # Verify notifications were sent
            assert mock_notification.notify_analysis_started.called
            assert mock_notification.notify_analysis_completed.called

    @pytest.mark.asyncio
    async def test_error_simulation(self):
        """Test error scenario simulation."""
        demo = Sprint5Demo()
        demo.job_id = uuid4()
        
        mock_progress = AsyncMock()
        mock_notification = AsyncMock()
        
        with patch.object(demo, 'progress_service', mock_progress), \
             patch.object(demo, 'notification_service', mock_notification):
            
            await demo.simulate_error_scenario()
            
            # Verify error events were emitted
            assert mock_progress.emit_progress.called
            assert mock_progress.emit_error.called
            
            # Verify error notification was sent
            assert mock_notification.notify_analysis_failed.called

    @pytest.mark.asyncio
    async def test_notification_demonstration(self):
        """Test notification demonstration."""
        demo = Sprint5Demo()
        demo.job_id = uuid4()
        
        mock_notification = AsyncMock()
        
        with patch.object(demo, 'notification_service', mock_notification):
            await demo.demonstrate_notifications()
            
            # Verify multiple notifications were created
            assert mock_notification.create_notification.call_count >= 2

    @pytest.mark.asyncio
    async def test_websocket_stats_display(self):
        """Test WebSocket stats display."""
        demo = Sprint5Demo()
        demo.job_id = uuid4()
        
        # This test just ensures the method runs without error
        # In a real scenario, it would query actual stats
        await demo.show_websocket_stats()
        
        # If we reach here, the method executed successfully
        assert True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
