"""
AXIOM Urban V2.0 - WebSocket Endpoint

TASK-8.3: Real-time streaming of agent progress.
TASK-8.5: WebSocket error handling.

Provides real-time updates to clients as the agent executes analysis.
"""

import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.websockets import WebSocketState

from app.infrastructure.messaging.pubsub import PubSubService, check_pubsub, get_pubsub
from app.infrastructure.database.session import async_session_maker
from app.application.services.analysis_service import AnalysisService
from app.application.services.websocket_manager import WebSocketManager, get_websocket_manager

logger = logging.getLogger(__name__)

router = APIRouter()

# Heartbeat interval in seconds
HEARTBEAT_INTERVAL = 30

# Maximum time to wait for a job to be found before closing
JOB_VALIDATION_TIMEOUT = 5


async def validate_job_exists(
    job_id: UUID,
    session: AsyncSession,
) -> bool:
    """
    Validate that a job exists in the database.
    
    Args:
        job_id: UUID of the job
        session: Database session
    
    Returns:
        True if job exists, False otherwise
    """
    service = AnalysisService(session)
    job = await service.get_job(job_id)
    return job is not None


async def send_error_and_close(
    websocket: WebSocket,
    error_code: str,
    error_message: str,
    close_code: int = 1008,  # Policy Violation
) -> None:
    """
    Send an error message and close the WebSocket.
    
    Args:
        websocket: WebSocket to close
        error_code: Error code for the client
        error_message: Human-readable error message
        close_code: WebSocket close code
    """
    try:
        if websocket.client_state == WebSocketState.CONNECTED:
            await websocket.send_json({
                "type": "error",
                "error_code": error_code,
                "message": error_message,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            await websocket.close(code=close_code, reason=error_message)
    except Exception as e:
        logger.warning(f"Error sending error message: {e}")


@router.websocket("/{job_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    job_id: UUID,
):
    """
    WebSocket endpoint for real-time agent progress streaming.
    
    Clients connect to receive live updates as the agent executes
    each stage of the analysis pipeline.
    
    Message Types:
    - connected: Initial connection confirmation
    - thought: Agent reasoning step
    - status: Job status update
    - heartbeat: Keep-alive ping
    - error: Error notification
    - complete: Job finished
    
    Message Format:
    ```json
    {
        "type": "thought",
        "job_id": "uuid-string",
        "step": 2,
        "stage": "PHYSICS_BASELINE",
        "stage_display": "Physics Baseline Analysis",
        "progress_percent": 28,
        "text": "Detected shockwave speed -18.4 km/hr on Link 3",
        "timestamp": "2026-01-31T04:22:17Z"
    }
    ```
    
    Close Codes:
    - 1000: Job completed successfully
    - 1008: Invalid job ID (policy violation)
    - 1011: Job failed
    - 1012: Reconnect required (service restart)
    - 1013: Try again later (overloaded)
    
    Args:
        websocket: WebSocket connection
        job_id: UUID of the analysis job to monitor
    """
    # Accept the connection first
    await websocket.accept()
    
    # Get services
    manager = get_websocket_manager()
    
    job_exists = True
    if os.getenv("AXIOM_MOCK_ANALYSIS") != "1":
        # Create a new database session for this connection
        from app.infrastructure.database.session import async_session_maker
        
        async with async_session_maker() as session:
            # Validate job exists
            try:
                job_exists = await asyncio.wait_for(
                    validate_job_exists(job_id, session),
                    timeout=JOB_VALIDATION_TIMEOUT,
                )
            except asyncio.TimeoutError:
                await send_error_and_close(
                    websocket,
                    "DATABASE_TIMEOUT",
                    "Database validation timed out. Please try again.",
                    close_code=1013,
                )
                return
            except Exception as e:
                logger.error(f"Database error validating job {job_id}: {e}")
                await send_error_and_close(
                    websocket,
                    "DATABASE_ERROR",
                    "Database error. Please try again later.",
                    close_code=1011,
                )
                return
        
            if not job_exists:
                await send_error_and_close(
                    websocket,
                    "JOB_NOT_FOUND",
                    f"Job {job_id} not found",
                    close_code=1008,
                )
                return
    
    # Register connection
    await manager.connect(job_id, websocket)
    
    # Setup Redis subscription
    pubsub: PubSubService | None = None
    channel = f"ws:job:{job_id}"
    
    async def message_handler(message: Dict[str, Any]) -> None:
        """Handle messages from Redis and forward to WebSocket."""
        try:
            await manager.send_to_websocket(websocket, message)
            
            # Check for completion messages
            msg_type = message.get("type")
            status = message.get("status")
            
            if msg_type == "status" and status in ("completed", "failed"):
                # Job finished - close with appropriate code
                close_code = 1000 if status == "completed" else 1011
                reason = "Job completed" if status == "completed" else "Job failed"
                
                # Send final message
                await manager.send_to_websocket(websocket, {
                    "type": "complete",
                    "job_id": str(job_id),
                    "status": status,
                    "message": reason,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
                
        except Exception as e:
            logger.warning(f"Error forwarding message to WebSocket: {e}")
    
    try:
        # Connect to Redis pub/sub
        try:
            pubsub = await get_pubsub()
            await pubsub.subscribe(channel, message_handler)
            logger.info(f"Subscribed to Redis channel: {channel}")
        except Exception as e:
            logger.error(f"Failed to subscribe to Redis: {e}")
            await send_error_and_close(
                websocket,
                "REDIS_ERROR",
                "Real-time service unavailable. Please check job status via API.",
                close_code=1013,
            )
            await manager.disconnect(job_id, websocket)
            return
        
        # Send connection confirmation with protocol version handshake
        from app.application.services.websocket_manager import MESSAGE_VERSION

        await websocket.send_json({
            "v": MESSAGE_VERSION,
            "type": "connected",
            "job_id": str(job_id),
            "supported_versions": [MESSAGE_VERSION],
            "message": "Connected. Waiting for agent updates...",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        
        # Main loop: handle heartbeats and client messages
        heartbeat_task: asyncio.Task | None = None
        
        async def heartbeat_loop():
            """Send periodic heartbeats to keep connection alive."""
            while True:
                try:
                    await asyncio.sleep(HEARTBEAT_INTERVAL)
                    if websocket.client_state == WebSocketState.CONNECTED:
                        await websocket.send_json({
                            "type": "heartbeat",
                            "job_id": str(job_id),
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        })
                        await manager.update_heartbeat(job_id, websocket)
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.warning(f"Heartbeat error: {e}")
                    break
        
        try:
            # Start heartbeat
            heartbeat_task = asyncio.create_task(heartbeat_loop())
            
            # Wait for client messages or disconnect
            while True:
                try:
                    # Wait for client message with timeout
                    message = await asyncio.wait_for(
                        websocket.receive_text(),
                        timeout=HEARTBEAT_INTERVAL * 2,
                    )
                    
                    # Handle client messages (e.g., pong, cancel)
                    try:
                        data = await asyncio.to_thread(
                            __import__("json").loads, message
                        )
                        
                        if data.get("type") == "ping":
                            await websocket.send_json({
                                "type": "pong",
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                            })
                        elif data.get("type") == "pong":
                            await manager.update_heartbeat(job_id, websocket)
                            
                    except Exception:
                        # Ignore invalid client messages
                        pass
                        
                except asyncio.TimeoutError:
                    # Check if websocket is still connected
                    if websocket.client_state != WebSocketState.CONNECTED:
                        break
                    # Send ping to check connection
                    try:
                        await websocket.send_json({
                            "type": "ping",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        })
                    except Exception:
                        break
                        
        except WebSocketDisconnect:
            logger.info(f"Client disconnected from job {job_id}")
            
        finally:
            if heartbeat_task:
                heartbeat_task.cancel()
                try:
                    await heartbeat_task
                except asyncio.CancelledError:
                    pass
                    
    except Exception as e:
        logger.error(f"WebSocket error for job {job_id}: {e}", exc_info=True)
        
    finally:
        # Cleanup
        if pubsub:
            try:
                await pubsub.unsubscribe(channel, message_handler)
                logger.info(f"Unsubscribed from Redis channel: {channel}")
            except Exception as e:
                logger.warning(f"Error unsubscribing from Redis: {e}")
        
        await manager.disconnect(job_id, websocket)
        logger.info(f"WebSocket cleanup complete for job {job_id}")


@router.get("/stats")
async def websocket_stats():
    """
    Get WebSocket connection statistics.
    
    Returns:
        Stats about active WebSocket connections
    """
    manager = get_websocket_manager()
    
    return {
        "total_connections": manager.get_total_connections(),
        "active_jobs": [str(job_id) for job_id in manager.get_active_jobs()],
        "timestamp": datetime.utcnow().isoformat(),
    }
