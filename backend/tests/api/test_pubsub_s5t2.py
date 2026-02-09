"""
Test for Sprint 5-T2: Redis pub/sub for broadcasting.
"""

import asyncio
import json
import pytest
from uuid import uuid4

from app.infrastructure.messaging.pubsub import PubSubService


class TestRedisPubSub:
    """Test Redis pub/sub broadcasting functionality."""

    @pytest.mark.asyncio
    async def test_pubsub_connect_disconnect(self):
        """Test connecting and disconnecting from Redis."""
        pubsub = PubSubService()
        
        try:
            # Test connection
            await pubsub.connect()
            assert pubsub._redis is not None
            assert pubsub._pubsub is not None
            assert pubsub._running is True
            
            # Test disconnect
            await pubsub.close()
            assert pubsub._redis is None
            assert pubsub._pubsub is None
            assert pubsub._running is False
            
        finally:
            await pubsub.close()

    @pytest.mark.asyncio
    async def test_pubsub_publish_subscribe(self):
        """Test publishing and subscribing to messages."""
        pubsub = PubSubService()
        channel = f"test:{uuid4()}"
        received_messages = []
        
        async def message_handler(message):
            received_messages.append(message)
        
        try:
            await pubsub.connect()
            
            # Subscribe to channel
            await pubsub.subscribe(channel, message_handler)
            
            # Publish message
            test_message = {
                "type": "test",
                "job_id": str(uuid4()),
                "text": "Hello from pub/sub test"
            }
            
            await pubsub.publish(channel, test_message)
            
            # Wait for message to be received
            await asyncio.sleep(0.1)
            
            # Verify message received
            assert len(received_messages) == 1
            assert received_messages[0]["type"] == "test"
            assert received_messages[0]["text"] == "Hello from pub/sub test"
            
        finally:
            await pubsub.close()

    @pytest.mark.asyncio
    async def test_pubsub_multiple_subscribers(self):
        """Test multiple subscribers to same channel."""
        pubsub = PubSubService()
        channel = f"test:{uuid4()}"
        received_1 = []
        received_2 = []
        
        async def handler_1(message):
            received_1.append(message)
            
        async def handler_2(message):
            received_2.append(message)
        
        try:
            await pubsub.connect()
            
            # Subscribe with two handlers
            await pubsub.subscribe(channel, handler_1)
            await pubsub.subscribe(channel, handler_2)
            
            # Publish message
            test_message = {
                "type": "broadcast",
                "text": "Broadcast to all"
            }
            
            await pubsub.publish(channel, test_message)
            
            # Wait for messages
            await asyncio.sleep(0.1)
            
            # Both handlers should receive the message
            assert len(received_1) == 1
            assert len(received_2) == 1
            assert received_1[0]["text"] == "Broadcast to all"
            assert received_2[0]["text"] == "Broadcast to all"
            
        finally:
            await pubsub.close()

    @pytest.mark.asyncio
    async def test_pubsub_unsubscribe(self):
        """Test unsubscribing from channel."""
        pubsub = PubSubService()
        channel = f"test:{uuid4()}"
        received_messages = []
        
        async def message_handler(message):
            received_messages.append(message)
        
        try:
            await pubsub.connect()
            
            # Subscribe
            await pubsub.subscribe(channel, message_handler)
            
            # Publish first message
            await pubsub.publish(channel, {"type": "before", "text": "Should receive"})
            await asyncio.sleep(0.1)
            
            # Unsubscribe
            await pubsub.unsubscribe(channel, message_handler)
            
            # Publish second message
            await pubsub.publish(channel, {"type": "after", "text": "Should not receive"})
            await asyncio.sleep(0.1)
            
            # Should only receive first message
            assert len(received_messages) == 1
            assert received_messages[0]["type"] == "before"
            
        finally:
            await pubsub.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
