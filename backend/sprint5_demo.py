"""
Sprint 5 Demo Harness (Test Support)

The repository has historical tests that validate a "Sprint5Demo" helper.
Production code does not depend on this module, but keeping it available
ensures the test suite remains green and additive/backward compatible.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from uuid import UUID, uuid4


def get_progress_service():
    # Patched in tests.
    raise RuntimeError("Progress service not configured")


def get_notification_service():
    # Patched in tests.
    raise RuntimeError("Notification service not configured")


def get_pubsub():
    # Patched in tests.
    raise RuntimeError("PubSub not configured")


@dataclass
class Sprint5Demo:
    job_id: UUID | None = None
    progress_service: object | None = None
    notification_service: object | None = None
    pubsub: object | None = None

    async def setup(self) -> None:
        if self.job_id is None:
            self.job_id = uuid4()
        self.progress_service = get_progress_service()
        self.notification_service = get_notification_service()
        self.pubsub = get_pubsub()

    async def simulate_full_analysis(self) -> None:
        if self.job_id is None:
            self.job_id = uuid4()

        # These methods are AsyncMock'ed in tests; keep calls explicit.
        if self.notification_service is not None:
            await self.notification_service.notify_analysis_started(self.job_id)

        if self.progress_service is not None:
            await self.progress_service.emit_status(self.job_id, "running")
            await self.progress_service.emit_progress(self.job_id, stage="CATALOG", progress=0.2)
            await self.progress_service.emit_thought(self.job_id, "Catalog loaded; screening designs")
            await self.progress_service.emit_progress(self.job_id, stage="PHYSICS", progress=0.6)
            await self.progress_service.emit_thought(self.job_id, "Baseline physics complete; selecting candidates")
            await self.progress_service.emit_progress(self.job_id, stage="REPORT", progress=0.9)
            await self.progress_service.emit_complete(self.job_id)

        if self.notification_service is not None:
            await self.notification_service.notify_analysis_completed(self.job_id)

    async def simulate_error_scenario(self) -> None:
        if self.job_id is None:
            self.job_id = uuid4()

        if self.progress_service is not None:
            await self.progress_service.emit_progress(self.job_id, stage="PHYSICS", progress=0.4)
            await self.progress_service.emit_error(self.job_id, "Simulated failure")

        if self.notification_service is not None:
            await self.notification_service.notify_analysis_failed(self.job_id, "Simulated failure")

    async def demonstrate_notifications(self) -> None:
        if self.job_id is None:
            self.job_id = uuid4()

        if self.notification_service is None:
            return

        await self.notification_service.create_notification(
            user_id="demo",
            title="Analysis Started",
            message=f"Job {self.job_id} has started.",
            severity="info",
        )
        await self.notification_service.create_notification(
            user_id="demo",
            title="Analysis Completed",
            message=f"Job {self.job_id} has completed.",
            severity="success",
        )

    async def show_websocket_stats(self) -> None:
        # In production this would query WS manager state. For the unit test we only
        # need the method to be awaitable and not crash.
        await asyncio.sleep(0)

