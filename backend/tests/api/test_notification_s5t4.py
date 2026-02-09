"""
Test for Sprint 5-T4: User notification system.
"""

import pytest
from uuid import uuid4

from app.application.services.notification_service import NotificationService


class TestNotificationService:
    """Test notification system functionality."""

    @pytest.mark.asyncio
    async def test_create_notification(self):
        """Test creating a basic notification."""
        service = NotificationService()
        job_id = uuid4()
        
        # Mock progress service
        published_messages = []
        
        class MockProgressService:
            class MockPubSub:
                async def publish(self, channel, message):
                    published_messages.append((channel, message))
            _pubsub = MockPubSub()
        
        service.progress_service = MockProgressService()
        
        # Create notification
        notification = await service.create_notification(
            job_id=job_id,
            level="info",
            title="Test Notification",
            message="This is a test notification",
            auto_dismiss=5
        )
        
        # Verify notification structure
        assert notification["type"] == "notification"
        assert notification["job_id"] == str(job_id)
        assert notification["level"] == "info"
        assert notification["title"] == "Test Notification"
        assert notification["message"] == "This is a test notification"
        assert notification["auto_dismiss"] == 5
        assert "timestamp" in notification
        
        # Verify it was published
        assert len(published_messages) == 1
        channel, message = published_messages[0]
        assert channel == f"ws:job:{job_id}"
        assert message == notification

    @pytest.mark.asyncio
    async def test_notify_analysis_started(self):
        """Test analysis started notification."""
        service = NotificationService()
        job_id = uuid4()
        
        published_messages = []
        
        class MockProgressService:
            class MockPubSub:
                async def publish(self, channel, message):
                    published_messages.append((channel, message))
            _pubsub = MockPubSub()
        
        service.progress_service = MockProgressService()
        
        # Create analysis started notification
        notification = await service.notify_analysis_started(
            job_id=job_id,
            location="Bangalore, India"
        )
        
        # Verify notification
        assert notification["level"] == "info"
        assert notification["title"] == "Analysis Started"
        assert "Bangalore, India" in notification["message"]
        assert notification["auto_dismiss"] == 5

    @pytest.mark.asyncio
    async def test_notify_analysis_completed(self):
        """Test analysis completed notification."""
        service = NotificationService()
        job_id = uuid4()
        
        published_messages = []
        
        class MockProgressService:
            class MockPubSub:
                async def publish(self, channel, message):
                    published_messages.append((channel, message))
            _pubsub = MockPubSub()
        
        service.progress_service = MockProgressService()
        
        # Create analysis completed notification
        notification = await service.notify_analysis_completed(
            job_id=job_id,
            results_url="/api/v1/results/12345"
        )
        
        # Verify notification
        assert notification["level"] == "success"
        assert notification["title"] == "Analysis Complete"
        assert notification.get("auto_dismiss") is None  # Use .get() since key may not exist
        assert len(notification["actions"]) == 1
        assert notification["actions"][0]["label"] == "View Results"
        assert notification["actions"][0]["url"] == "/api/v1/results/12345"

    @pytest.mark.asyncio
    async def test_notify_analysis_failed(self):
        """Test analysis failed notification."""
        service = NotificationService()
        job_id = uuid4()
        
        published_messages = []
        
        class MockProgressService:
            class MockPubSub:
                async def publish(self, channel, message):
                    published_messages.append((channel, message))
            _pubsub = MockPubSub()
        
        service.progress_service = MockProgressService()
        
        # Create analysis failed notification
        notification = await service.notify_analysis_failed(
            job_id=job_id,
            error_message="Simulation timeout"
        )
        
        # Verify notification
        assert notification["level"] == "error"
        assert notification["title"] == "Analysis Failed"
        assert "Simulation timeout" in notification["message"]
        assert len(notification["actions"]) == 2
        assert notification["actions"][0]["label"] == "Retry"
        assert notification["actions"][1]["label"] == "Support"

    @pytest.mark.asyncio
    async def test_notify_progress_milestone(self):
        """Test progress milestone notification."""
        service = NotificationService()
        job_id = uuid4()
        
        published_messages = []
        
        class MockProgressService:
            class MockPubSub:
                async def publish(self, channel, message):
                    published_messages.append((channel, message))
            _pubsub = MockPubSub()
        
        service.progress_service = MockProgressService()
        
        # Create progress milestone notification
        notification = await service.notify_progress_milestone(
            job_id=job_id,
            stage="PHYSICS_BASELINE",
            progress=75
        )
        
        # Verify notification
        assert notification["level"] == "info"
        assert notification["title"] == "Progress Update"
        assert "Baseline Analysis" in notification["message"]
        assert "75%" in notification["message"]
        assert notification["auto_dismiss"] == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
