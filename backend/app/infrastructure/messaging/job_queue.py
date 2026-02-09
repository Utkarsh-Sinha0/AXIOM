"""
AXIOM Urban - Redis Job Queue

Lightweight Redis-backed FIFO queue used to decouple long-running analysis work
from the API request lifecycle.

We intentionally keep this simple (RPUSH/BLPOP) to avoid introducing a full
task framework while still solving the "white screen / timeout" failure mode.
"""

from __future__ import annotations

import logging
from typing import Optional

import redis.asyncio as redis

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class JobQueue:
    """Minimal Redis list queue for analysis jobs."""

    def __init__(self, url: str | None = None, queue_name: str = "axiom:analysis:queue") -> None:
        settings = get_settings()
        self.url = url or settings.redis_url
        self.queue_name = queue_name
        self._redis: redis.Redis | None = None

    async def connect(self) -> None:
        if self._redis is not None:
            return
        self._redis = redis.from_url(self.url, encoding="utf-8", decode_responses=True)
        await self._redis.ping()
        logger.info("JobQueue connected to Redis", extra={"queue": self.queue_name})

    async def close(self) -> None:
        if self._redis is None:
            return
        await self._redis.aclose()
        self._redis = None

    async def _get(self) -> redis.Redis:
        if self._redis is None:
            await self.connect()
        return self._redis  # type: ignore[return-value]

    async def enqueue(self, job_id: str) -> None:
        r = await self._get()
        await r.rpush(self.queue_name, job_id)

    async def dequeue(self, timeout_sec: int = 10) -> Optional[str]:
        """
        Block-wait for a job id. Returns None on timeout.
        """
        r = await self._get()
        item = await r.blpop(self.queue_name, timeout=timeout_sec)
        if not item:
            return None
        _queue, job_id = item
        return job_id

    async def length(self) -> int:
        r = await self._get()
        return int(await r.llen(self.queue_name))

    async def __aenter__(self) -> "JobQueue":
        await self.connect()
        return self

    async def __aexit__(self, *args) -> None:
        await self.close()

