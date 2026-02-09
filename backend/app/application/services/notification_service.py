"""
Sprint 5-T4: User Notification System

Manages user notifications for real-time updates.
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from app.application.services.progress_service import get_progress_service

logger = logging.getLogger(__name__)


class NotificationService:
    """
    Service for managing user notifications.
    
    Handles notification creation, formatting, and delivery.
    """
    
    def __init__(self):
        self.progress_service = None
    
    async def _ensure_progress_service(self):
        """Ensure progress service is available."""
        if self.progress_service is None:
            self.progress_service = await get_progress_service()
    
    async def create_notification(
        self,
        job_id: UUID,
        level: str,
        title: str,
        message: str,
        auto_dismiss: Optional[int] = None,
        actions: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Create and send a notification.
        
        Args:
            job_id: Analysis job ID
            level: Notification level (info, warning, error, success)
            title: Notification title
            message: Notification message
            auto_dismiss: Auto-dismiss time in seconds
            actions: Optional list of action buttons
            
        Returns:
            Created notification data
        """
        await self._ensure_progress_service()
        
        notification = {
            "type": "notification",
            "job_id": str(job_id),
            "level": level,
            "title": title,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        
        if auto_dismiss:
            notification["auto_dismiss"] = auto_dismiss
        if actions:
            notification["actions"] = actions
        
        # Send via progress service
        channel = f"ws:job:{job_id}"
        await self.progress_service._pubsub.publish(channel, notification)
        
        logger.info(f"Notification sent for {job_id}: {level} - {title}")
        return notification
    
    async def notify_analysis_started(self, job_id: UUID, location: str) -> Dict[str, Any]:
        """Notify user that analysis has started."""
        return await self.create_notification(
            job_id=job_id,
            level="info",
            title="Analysis Started",
            message=f"Traffic analysis for {location} has begun.",
            auto_dismiss=5
        )
    
    async def notify_analysis_completed(self, job_id: UUID, results_url: str) -> Dict[str, Any]:
        """Notify user that analysis has completed."""
        return await self.create_notification(
            job_id=job_id,
            level="success",
            title="Analysis Complete",
            message="Your traffic analysis is ready to view.",
            auto_dismiss=None,
            actions=[
                {"label": "View Results", "url": results_url}
            ]
        )
    
    async def notify_analysis_failed(self, job_id: UUID, error_message: str) -> Dict[str, Any]:
        """Notify user that analysis has failed."""
        return await self.create_notification(
            job_id=job_id,
            level="error",
            title="Analysis Failed",
            message=f"Analysis encountered an error: {error_message}",
            auto_dismiss=None,
            actions=[
                {"label": "Retry", "action": "retry_analysis"},
                {"label": "Support", "action": "contact_support"}
            ]
        )
    
    async def notify_progress_milestone(self, job_id: UUID, stage: str, progress: int) -> Dict[str, Any]:
        """Notify user of significant progress milestone."""
        stage_names = {
            "OSM_FETCH": "Data Fetching",
            "PHYSICS_BASELINE": "Baseline Analysis", 
            "OPTIMIZATION": "Signal Optimization",
            "REPORT_GENERATION": "Report Generation"
        }
        
        stage_display = stage_names.get(stage, stage)
        
        return await self.create_notification(
            job_id=job_id,
            level="info",
            title=f"Progress Update",
            message=f"{stage_display}: {progress}% complete",
            auto_dismiss=3
        )
    
    async def notify_warning(self, job_id: UUID, message: str) -> Dict[str, Any]:
        """Send a warning notification."""
        return await self.create_notification(
            job_id=job_id,
            level="warning",
            title="Warning",
            message=message,
            auto_dismiss=10
        )
    
    async def notify_system_maintenance(self, job_id: UUID) -> Dict[str, Any]:
        """Notify about system maintenance."""
        return await self.create_notification(
            job_id=job_id,
            level="warning",
            title="System Maintenance",
            message="The system will undergo maintenance in 5 minutes. Your analysis will continue.",
            auto_dismiss=15
        )


# Global instance
notification_service = NotificationService()


async def get_notification_service() -> NotificationService:
    """Get the global notification service instance."""
    return notification_service
