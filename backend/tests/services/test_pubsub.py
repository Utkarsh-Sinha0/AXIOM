"""
Tests for Redis Pub/Sub Service.

TASK-8.1: Redis Pub/Sub Service validation.
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.infrastructure.messaging.pubsub import PubSubService, get_pubsub, close_pubsub


class TestPubSubService:
    """Tests for PubSubService."""

    @pytest.fixture
    def redis_mode(self, monkeypatch):
        """Force Redis mode for tests that assert Redis interactions."""
        monkeypatch.setenv("AXIOM_PUBSUB_IN_MEMORY", "0")
    
    @pytest.fixture
    def mock_redis(self):
        """Create a mock Redis client."""
        mock = AsyncMock()
        mock.ping = AsyncMock(return_value=True)
        mock.publish = AsyncMock(return_value=1)
        mock.pubsub = MagicMock()
        
        # Mock pubsub object
        mock_pubsub = AsyncMock()
        mock_pubsub.subscribe = AsyncMock()
        mock_pubsub.unsubscribe = AsyncMock()
        mock_pubsub.get_message = AsyncMock(return_value=None)
        mock_pubsub.close = AsyncMock()
        mock.pubsub.return_value = mock_pubsub
        
        return mock
    
    @pytest.fixture
    def pubsub_service(self, mock_redis, redis_mode):
        """Create a PubSubService with mocked Redis."""
        with patch("app.infrastructure.messaging.pubsub.redis.from_url", return_value=mock_redis):
            service = PubSubService(url="redis://localhost:6379/0")
            # Manually set up the service without await (mocked)
            service._redis = mock_redis
            service._pubsub = mock_redis.pubsub()
            service._running = True
            service._handlers = {}
            yield service
    
    @pytest.mark.asyncio
    async def test_connect(self, mock_redis, redis_mode):
        """Test PubSubService connects to Redis."""
        with patch("app.infrastructure.messaging.pubsub.redis.from_url", return_value=mock_redis):
            service = PubSubService(url="redis://localhost:6379/0")
            await service.connect()
            
            mock_redis.ping.assert_called_once()
            assert service._redis is not None
            assert service._pubsub is not None
            
            await service.close()
    
    @pytest.mark.asyncio
    async def test_publish(self, pubsub_service, mock_redis):
        """Test publishing a message to a channel."""
        message = {"type": "thought", "text": "test message"}
        
        count = await pubsub_service.publish("test:channel", message)
        
        mock_redis.publish.assert_called_once()
        call_args = mock_redis.publish.call_args
        assert call_args[0][0] == "test:channel"
        assert '"type": "thought"' in call_args[0][1]
        assert count == 1
    
    @pytest.mark.asyncio
    async def test_subscribe(self, pubsub_service, mock_redis):
        """Test subscribing to a channel with a handler."""
        received_messages = []
        
        async def handler(message):
            received_messages.append(message)
        
        await pubsub_service.subscribe("test:channel", handler)
        
        assert pubsub_service.is_subscribed("test:channel")
        assert pubsub_service.get_subscriber_count("test:channel") == 1
    
    @pytest.mark.asyncio
    async def test_subscribe_multiple_handlers(self, pubsub_service, mock_redis):
        """Test subscribing multiple handlers to the same channel."""
        handler1 = AsyncMock()
        handler2 = AsyncMock()
        
        await pubsub_service.subscribe("test:channel", handler1)
        await pubsub_service.subscribe("test:channel", handler2)
        
        assert pubsub_service.get_subscriber_count("test:channel") == 2
    
    @pytest.mark.asyncio
    async def test_unsubscribe_specific_handler(self, pubsub_service, mock_redis):
        """Test unsubscribing a specific handler."""
        handler1 = AsyncMock()
        handler2 = AsyncMock()
        
        await pubsub_service.subscribe("test:channel", handler1)
        await pubsub_service.subscribe("test:channel", handler2)
        
        await pubsub_service.unsubscribe("test:channel", handler1)
        
        assert pubsub_service.get_subscriber_count("test:channel") == 1
        assert pubsub_service.is_subscribed("test:channel")
    
    @pytest.mark.asyncio
    async def test_unsubscribe_all_handlers(self, pubsub_service, mock_redis):
        """Test unsubscribing all handlers from a channel."""
        handler1 = AsyncMock()
        handler2 = AsyncMock()
        
        await pubsub_service.subscribe("test:channel", handler1)
        await pubsub_service.subscribe("test:channel", handler2)
        
        await pubsub_service.unsubscribe("test:channel")
        
        assert not pubsub_service.is_subscribed("test:channel")
        assert pubsub_service.get_subscriber_count("test:channel") == 0
    
    @pytest.mark.asyncio
    async def test_dispatch_message(self, pubsub_service, mock_redis):
        """Test dispatching a message to handlers."""
        received = []
        
        async def handler(message):
            received.append(message)
        
        await pubsub_service.subscribe("test:channel", handler)
        
        # Manually dispatch (internal method)
        await pubsub_service._dispatch("test:channel", {"type": "test"})
        
        assert len(received) == 1
        assert received[0] == {"type": "test"}
    
    @pytest.mark.asyncio
    async def test_handler_exception_does_not_crash(self, pubsub_service, mock_redis):
        """Test that handler exceptions don't crash the service."""
        async def bad_handler(message):
            raise ValueError("Handler error")
        
        await pubsub_service.subscribe("test:channel", bad_handler)
        
        # Should not raise
        await pubsub_service._dispatch("test:channel", {"type": "test"})
    
    @pytest.mark.asyncio
    async def test_close(self, mock_redis, redis_mode):
        """Test closing the service."""
        with patch("app.infrastructure.messaging.pubsub.redis.from_url", return_value=mock_redis):
            service = PubSubService(url="redis://localhost:6379/0")
            await service.connect()
            await service.close()
            
            assert service._redis is None
            assert service._pubsub is None
            assert not service._running
    
    @pytest.mark.asyncio
    async def test_context_manager(self, mock_redis, redis_mode):
        """Test using the service as a context manager."""
        with patch("app.infrastructure.messaging.pubsub.redis.from_url", return_value=mock_redis):
            async with PubSubService(url="redis://localhost:6379/0") as service:
                assert service._redis is not None
            
            # After exiting, should be closed
            assert service._redis is None


class TestGlobalPubSub:
    """Tests for global pubsub functions."""
    
    @pytest.mark.asyncio
    async def test_get_pubsub_creates_instance(self, monkeypatch):
        """Test get_pubsub creates a singleton instance."""
        monkeypatch.setenv("AXIOM_PUBSUB_IN_MEMORY", "0")
        with patch("app.infrastructure.messaging.pubsub._pubsub", None):
            mock_redis = AsyncMock()
            mock_redis.ping = AsyncMock(return_value=True)
            mock_redis.pubsub = MagicMock(return_value=AsyncMock())
            
            with patch("app.infrastructure.messaging.pubsub.redis.from_url", return_value=mock_redis):
                pubsub = await get_pubsub()
                assert pubsub is not None
                
                # Second call should return same instance
                pubsub2 = await get_pubsub()
                assert pubsub is pubsub2
                
                await close_pubsub()

