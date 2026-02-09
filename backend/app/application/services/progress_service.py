"""
Sprint 5-T3: Simulation Progress Events Service

Emits progress events during analysis simulation.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import UUID

from app.infrastructure.messaging.pubsub import get_pubsub

logger = logging.getLogger(__name__)


class ProgressEventService:
    """
    Service for emitting simulation progress events.
    
    Provides structured progress updates for WebSocket clients.
    """
    
    def __init__(self):
        self._pubsub = None
    
    async def _ensure_pubsub(self):
        """Ensure pubsub connection."""
        if self._pubsub is None:
            self._pubsub = await get_pubsub()
    
    async def emit_progress(
        self,
        job_id: UUID,
        stage: str,
        stage_display: str,
        progress_percent: int,
        message: str,
        step: Optional[int] = None,
        total_steps: Optional[int] = None,
    ) -> None:
        """
        Emit a progress event.
        
        Args:
            job_id: Analysis job ID
            stage: Internal stage identifier
            stage_display: Human-readable stage name
            progress_percent: Progress percentage (0-100)
            message: Progress message
            step: Current step number
            total_steps: Total number of steps
        """
        await self._ensure_pubsub()
        
        event = {
            "type": "progress",
            "job_id": str(job_id),
            "stage": stage,
            "stage_display": stage_display,
            "progress_percent": progress_percent,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        
        if step is not None:
            event["step"] = step
        if total_steps is not None:
            event["total_steps"] = total_steps
        
        channel = f"ws:job:{job_id}"
        await self._pubsub.publish(channel, event)
        
        logger.info(f"Progress event for {job_id}: {progress_percent}% - {message}")
    
    async def emit_status(
        self,
        job_id: UUID,
        status: str,
        message: Optional[str] = None,
    ) -> None:
        """
        Emit a status change event.
        
        Args:
            job_id: Analysis job ID
            status: New status (pending, running, completed, failed)
            message: Optional status message
        """
        await self._ensure_pubsub()
        
        event = {
            "type": "status",
            "job_id": str(job_id),
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        
        if message:
            event["message"] = message
        
        channel = f"ws:job:{job_id}"
        await self._pubsub.publish(channel, event)
        
        logger.info(f"Status event for {job_id}: {status}")
    
    async def emit_thought(
        self,
        job_id: UUID,
        step: int,
        stage: str,
        stage_display: str,
        progress_percent: int,
        text: str,
    ) -> None:
        """
        Emit an agent thought event.
        
        Args:
            job_id: Analysis job ID
            step: Thought step number
            stage: Current analysis stage
            stage_display: Human-readable stage name
            progress_percent: Progress percentage
            text: Thought text
        """
        await self._ensure_pubsub()
        
        event = {
            "type": "thought",
            "job_id": str(job_id),
            "step": step,
            "stage": stage,
            "stage_display": stage_display,
            "progress_percent": progress_percent,
            "text": text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        
        channel = f"ws:job:{job_id}"
        await self._pubsub.publish(channel, event)
        
        logger.debug(f"Thought event for {job_id}: {text[:100]}...")
    
    async def emit_error(
        self,
        job_id: UUID,
        error_type: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Emit an error event.
        
        Args:
            job_id: Analysis job ID
            error_type: Type of error
            message: Error message
            details: Additional error details
        """
        await self._ensure_pubsub()
        
        event = {
            "type": "error",
            "job_id": str(job_id),
            "error_type": error_type,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        
        if details:
            event["details"] = details
        
        channel = f"ws:job:{job_id}"
        await self._pubsub.publish(channel, event)
        
        logger.error(f"Error event for {job_id}: {error_type} - {message}")
    
    async def emit_complete(
        self,
        job_id: UUID,
        status: str,
        message: str,
        results_url: Optional[str] = None,
    ) -> None:
        """
        Emit a completion event.
        
        Args:
            job_id: Analysis job ID
            status: Final status (completed or failed)
            message: Completion message
            results_url: Optional URL to results
        """
        await self._ensure_pubsub()
        
        event = {
            "type": "complete",
            "job_id": str(job_id),
            "status": status,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        
        if results_url:
            event["results_url"] = results_url
        
        channel = f"ws:job:{job_id}"
        await self._pubsub.publish(channel, event)
        
        logger.info(f"Completion event for {job_id}: {status}")


# Global instance
progress_service = ProgressEventService()


async def get_progress_service() -> ProgressEventService:
    """Get the global progress service instance."""
    return progress_service
