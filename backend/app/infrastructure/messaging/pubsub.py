"""
AXIOM Urban V2.0 - Redis Pub/Sub Service

TASK-8.1: Pub/Sub wrapper for WebSocket broadcasting.

Provides async pub/sub messaging for real-time agent progress streaming.
"""

import asyncio
import json
import logging
import os
from typing import Any, Callable, Coroutine, Dict, Optional, Set

import redis.asyncio as redis
from redis.asyncio.client import PubSub

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


# Type alias for message handlers
MessageHandler = Callable[[Dict[str, Any]], Coroutine[Any, Any, None]]


class PubSubService:
    """
    Redis Pub/Sub service for WebSocket message broadcasting.
    
    Provides:
    - Async subscribe/unsubscribe to channels
    - JSON message serialization
    - Multiple handlers per channel
    - Automatic reconnection on failure
    
    Usage:
        pubsub = PubSubService()
        await pubsub.connect()
        
        async def handler(message):
            print(f"Received: {message}")
        
        await pubsub.subscribe("ws:job:xxx", handler)
        await pubsub.publish("ws:job:xxx", {"type": "thought", "text": "..."})
        
        await pubsub.unsubscribe("ws:job:xxx", handler)
        await pubsub.close()
    """
    
    def __init__(self, url: str | None = None):
        """
        Initialize pub/sub service.
        
        Args:
            url: Redis connection URL (defaults to settings.redis_url)
        """
        self.url = url or settings.redis_url
        self._use_memory = os.getenv("AXIOM_PUBSUB_IN_MEMORY") == "1"
        self._redis: redis.Redis | None = None
        self._pubsub: PubSub | None = None
        self._handlers: Dict[str, Set[MessageHandler]] = {}
        self._listener_task: asyncio.Task | None = None
        self._running = False
        self._lock = asyncio.Lock()
    
    async def connect(self) -> None:
        """Connect to Redis and start listener."""
        async with self._lock:
            if self._redis is not None:
                return

            if self._use_memory:
                self._redis = object()  # sentinel for connected state
                self._pubsub = object()
                self._running = True
                logger.info("PubSub service running in memory mode")
                return
            
            self._redis = redis.from_url(
                self.url,
                encoding="utf-8",
                decode_responses=True,
            )
            
            # Test connection
            await self._redis.ping()
            
            # Create pubsub instance
            self._pubsub = self._redis.pubsub()
            
            # Start listener task
            self._running = True
            self._listener_task = asyncio.create_task(self._listen())
            
            logger.info("PubSub service connected to Redis")
    
    async def close(self) -> None:
        """Close Redis connection and stop listener."""
        async with self._lock:
            self._running = False
            
            if self._listener_task:
                self._listener_task.cancel()
                try:
                    await self._listener_task
                except asyncio.CancelledError:
                    pass
                self._listener_task = None

            if self._use_memory:
                self._pubsub = None
                self._redis = None
            else:
                if self._pubsub:
                    await self._pubsub.close()
                    self._pubsub = None
                
                if self._redis:
                    await self._redis.aclose()
                    self._redis = None
            
            self._handlers.clear()
            logger.info("PubSub service disconnected")
    
    async def _ensure_connected(self) -> None:
        """Ensure service is connected."""
        if self._redis is None:
            await self.connect()
    
    async def publish(
        self,
        channel: str,
        message: Dict[str, Any],
    ) -> int:
        """
        Publish a message to a channel.
        
        Args:
            channel: Channel name (e.g., "ws:job:{job_id}")
            message: Message dict to publish (will be JSON serialized)
        
        Returns:
            Number of subscribers that received the message
        """
        await self._ensure_connected()
        
        if self._use_memory:
            await self._dispatch(channel, message)
            return self.get_subscriber_count(channel)

        try:
            json_msg = json.dumps(message)
            count = await self._redis.publish(channel, json_msg)  # type: ignore
            logger.debug(f"Published to {channel}: {count} subscribers")
            return count
        except redis.RedisError as e:
            logger.error(f"Failed to publish to {channel}: {e}")
            raise
    
    async def subscribe(
        self,
        channel: str,
        handler: MessageHandler,
    ) -> None:
        """
        Subscribe to a channel with a message handler.
        
        Args:
            channel: Channel name to subscribe to
            handler: Async function to handle messages
        """
        await self._ensure_connected()
        
        async with self._lock:
            # Add handler
            if channel not in self._handlers:
                self._handlers[channel] = set()
                if not self._use_memory:
                    # Subscribe to channel in Redis
                    await self._pubsub.subscribe(channel)  # type: ignore
                    logger.info(f"Subscribed to channel: {channel}")
            
            self._handlers[channel].add(handler)
            logger.debug(f"Added handler to {channel}, total: {len(self._handlers[channel])}")
    
    async def unsubscribe(
        self,
        channel: str,
        handler: Optional[MessageHandler] = None,
    ) -> None:
        """
        Unsubscribe from a channel.
        
        Args:
            channel: Channel name to unsubscribe from
            handler: Specific handler to remove (if None, removes all)
        """
        async with self._lock:
            if channel not in self._handlers:
                return
            
            if handler:
                self._handlers[channel].discard(handler)
                logger.debug(f"Removed handler from {channel}")
            else:
                self._handlers[channel].clear()
            
            # Unsubscribe from Redis if no more handlers
            if not self._handlers[channel]:
                del self._handlers[channel]
                if self._pubsub and not self._use_memory:
                    await self._pubsub.unsubscribe(channel)
                logger.info(f"Unsubscribed from channel: {channel}")
    
    async def _listen(self) -> None:
        """Background task that listens for messages."""
        logger.info("PubSub listener started")
        
        while self._running:
            try:
                if self._pubsub is None:
                    await asyncio.sleep(0.1)
                    continue
                
                message = await self._pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )
                
                if message is None:
                    continue
                
                if message["type"] != "message":
                    continue
                
                channel = message["channel"]
                data = message["data"]
                
                # Parse JSON
                try:
                    parsed = json.loads(data)
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON in message: {data[:100]}")
                    continue
                
                # Dispatch to handlers
                await self._dispatch(channel, parsed)
                
            except redis.ConnectionError as e:
                logger.error(f"Redis connection error in listener: {e}")
                await asyncio.sleep(1.0)
                # Attempt reconnection
                try:
                    await self.connect()
                except Exception as reconnect_err:
                    logger.error(f"Reconnection failed: {reconnect_err}")
                    
            except asyncio.CancelledError:
                logger.info("PubSub listener cancelled")
                break
                
            except Exception as e:
                logger.error(f"Error in PubSub listener: {e}", exc_info=True)
                await asyncio.sleep(0.1)
        
        logger.info("PubSub listener stopped")
    
    async def _dispatch(
        self,
        channel: str,
        message: Dict[str, Any],
    ) -> None:
        """Dispatch message to all handlers for a channel."""
        handlers = self._handlers.get(channel, set()).copy()
        
        for handler in handlers:
            try:
                await handler(message)
            except Exception as e:
                logger.error(f"Error in message handler: {e}", exc_info=True)
    
    def get_subscriber_count(self, channel: str) -> int:
        """Get number of handlers subscribed to a channel."""
        return len(self._handlers.get(channel, set()))
    
    def is_subscribed(self, channel: str) -> bool:
        """Check if subscribed to a channel."""
        return channel in self._handlers and len(self._handlers[channel]) > 0
    
    # Context manager support
    
    async def __aenter__(self) -> "PubSubService":
        await self.connect()
        return self
    
    async def __aexit__(self, *args) -> None:
        await self.close()


# Global pubsub instance
_pubsub: PubSubService | None = None


async def get_pubsub() -> PubSubService:
    """Get or create the global PubSub instance."""
    global _pubsub
    if _pubsub is None:
        _pubsub = PubSubService()
        await _pubsub.connect()
    return _pubsub



async def check_pubsub() -> bool:
    """Check if Global PubSub service is initialized."""
    global _pubsub
    return _pubsub is not None


async def close_pubsub() -> None:
    """Close the global PubSub instance."""
    global _pubsub
    if _pubsub:
        await _pubsub.close()
        _pubsub = None
