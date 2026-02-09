"""
AXIOM Urban V2.0 - WebSocket Manager

TASK-8.2: Manage WebSocket connections and message routing.

Tracks active WebSocket connections per job and provides
broadcast functionality for real-time progress updates.
"""

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

logger = logging.getLogger(__name__)

# Protocol version stamped on every outbound message
MESSAGE_VERSION = "2.0"


@dataclass
class ConnectionInfo:
    """Information about a WebSocket connection."""
    websocket: WebSocket
    connected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_heartbeat: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    messages_sent: int = 0


class WebSocketManager:
    """
    Manages WebSocket connections and message broadcasting.
    
    Features:
    - Track connections per job_id
    - Multiple connections per job (different clients)
    - Broadcast messages to all connections for a job
    - Clean disconnect handling
    - Connection heartbeat tracking
    
    Usage:
        manager = WebSocketManager()
        
        # On connect
        await manager.connect(job_id, websocket)
        
        # Broadcast message
        await manager.broadcast(job_id, {"type": "thought", "text": "..."})
        
        # On disconnect
        await manager.disconnect(job_id, websocket)
    """
    
    def __init__(self):
        """Initialize the WebSocket manager."""
        # job_id -> set of ConnectionInfo
        self._connections: Dict[UUID, Dict[WebSocket, ConnectionInfo]] = {}
        self._lock = asyncio.Lock()
    
    async def connect(
        self,
        job_id: UUID,
        websocket: WebSocket,
    ) -> None:
        """
        Register a new WebSocket connection for a job.
        
        Args:
            job_id: UUID of the analysis job
            websocket: WebSocket connection to register
        """
        async with self._lock:
            if job_id not in self._connections:
                self._connections[job_id] = {}
            
            self._connections[job_id][websocket] = ConnectionInfo(websocket=websocket)
            
            logger.info(
                f"WebSocket connected for job {job_id}, "
                f"total connections: {len(self._connections[job_id])}"
            )
    
    async def disconnect(
        self,
        job_id: UUID,
        websocket: WebSocket,
    ) -> None:
        """
        Unregister a WebSocket connection.
        
        Args:
            job_id: UUID of the analysis job
            websocket: WebSocket connection to remove
        """
        async with self._lock:
            if job_id in self._connections:
                self._connections[job_id].pop(websocket, None)
                
                # Clean up empty job entries
                if not self._connections[job_id]:
                    del self._connections[job_id]
                    logger.info(f"No more connections for job {job_id}")
                else:
                    logger.info(
                        f"WebSocket disconnected for job {job_id}, "
                        f"remaining: {len(self._connections[job_id])}"
                    )
    
    async def broadcast(
        self,
        job_id: UUID,
        message: Dict[str, Any],
    ) -> int:
        """
        Broadcast a message to all connected clients for a job.
        
        Every outgoing message is stamped with ``v`` (protocol version)
        so clients can detect schema changes.
        
        Args:
            job_id: UUID of the analysis job
            message: Message dict to send
        
        Returns:
            Number of clients that received the message
        """
        connections = self._get_connections(job_id)
        
        if not connections:
            return 0
        
        # Stamp protocol version on the outbound message
        versioned_message = {"v": MESSAGE_VERSION, **message}

        sent_count = 0
        disconnected: List[WebSocket] = []
        
        for conn_info in connections:
            try:
                if conn_info.websocket.client_state == WebSocketState.CONNECTED:
                    await conn_info.websocket.send_json(versioned_message)
                    conn_info.messages_sent += 1
                    sent_count += 1
                else:
                    disconnected.append(conn_info.websocket)
            except Exception as e:
                logger.warning(f"Failed to send message to client: {e}")
                disconnected.append(conn_info.websocket)
        
        # Clean up disconnected clients
        for ws in disconnected:
            await self.disconnect(job_id, ws)
        
        logger.debug(f"Broadcast to {sent_count} clients for job {job_id}")
        return sent_count
    
    async def send_to_websocket(
        self,
        websocket: WebSocket,
        message: Dict[str, Any],
    ) -> bool:
        """
        Send a message to a specific WebSocket.
        
        Args:
            websocket: WebSocket to send to
            message: Message dict to send
        
        Returns:
            True if sent successfully, False otherwise
        """
        try:
            versioned_message = {"v": MESSAGE_VERSION, **message}
            if websocket.client_state == WebSocketState.CONNECTED:
                await websocket.send_json(versioned_message)
                return True
        except Exception as e:
            logger.warning(f"Failed to send to websocket: {e}")
        return False
    
    async def close_job_connections(
        self,
        job_id: UUID,
        code: int = 1000,
        reason: str = "Job completed",
    ) -> None:
        """
        Close all connections for a job.
        
        Args:
            job_id: UUID of the analysis job
            code: WebSocket close code
            reason: Close reason message
        """
        connections = self._get_connections(job_id)
        
        for conn_info in connections:
            try:
                if conn_info.websocket.client_state == WebSocketState.CONNECTED:
                    await conn_info.websocket.close(code=code, reason=reason)
            except Exception as e:
                logger.warning(f"Error closing websocket: {e}")
        
        async with self._lock:
            self._connections.pop(job_id, None)
        
        logger.info(f"Closed all connections for job {job_id}")
    
    def is_connected(self, job_id: UUID) -> bool:
        """
        Check if any clients are connected for a job.
        
        Args:
            job_id: UUID of the analysis job
        
        Returns:
            True if at least one client is connected
        """
        return job_id in self._connections and len(self._connections[job_id]) > 0
    
    def get_connection_count(self, job_id: UUID) -> int:
        """
        Get number of connected clients for a job.
        
        Args:
            job_id: UUID of the analysis job
        
        Returns:
            Number of connected clients
        """
        return len(self._connections.get(job_id, {}))
    
    def get_total_connections(self) -> int:
        """Get total number of active connections across all jobs."""
        return sum(len(conns) for conns in self._connections.values())
    
    def get_active_jobs(self) -> List[UUID]:
        """Get list of job IDs with active connections."""
        return list(self._connections.keys())
    
    def _get_connections(self, job_id: UUID) -> List[ConnectionInfo]:
        """Get list of connection infos for a job (thread-safe copy)."""
        return list(self._connections.get(job_id, {}).values())
    
    async def update_heartbeat(
        self,
        job_id: UUID,
        websocket: WebSocket,
    ) -> None:
        """
        Update the heartbeat timestamp for a connection.
        
        Args:
            job_id: UUID of the analysis job
            websocket: WebSocket connection
        """
        async with self._lock:
            if job_id in self._connections and websocket in self._connections[job_id]:
                self._connections[job_id][websocket].last_heartbeat = datetime.now(timezone.utc)
    
    def get_connection_stats(self, job_id: UUID) -> Optional[Dict[str, Any]]:
        """
        Get statistics for connections on a job.
        
        Args:
            job_id: UUID of the analysis job
        
        Returns:
            Stats dict or None if no connections
        """
        connections = self._get_connections(job_id)
        
        if not connections:
            return None
        
        return {
            "connection_count": len(connections),
            "total_messages_sent": sum(c.messages_sent for c in connections),
            "oldest_connection": min(c.connected_at for c in connections).isoformat(),
            "newest_connection": max(c.connected_at for c in connections).isoformat(),
        }


# Global manager instance
_manager: WebSocketManager | None = None


def get_websocket_manager() -> WebSocketManager:
    """Get or create the global WebSocket manager instance."""
    global _manager
    if _manager is None:
        _manager = WebSocketManager()
    return _manager
