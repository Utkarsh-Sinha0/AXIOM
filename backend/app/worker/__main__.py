"""
AXIOM Urban - Analysis Worker

Consumes analysis and calibration jobs from Redis and runs the pipeline.
"""

from __future__ import annotations

import asyncio
import logging
import signal
from uuid import UUID

from app.agent.orchestrator import run_analysis
from app.application.services.calibration_service import run_calibration
from app.core.config import get_settings
from app.infrastructure.cache.redis import CacheService
from app.infrastructure.database.session import async_session_maker
import redis.asyncio as redis

logger = logging.getLogger(__name__)


async def _process_analysis_job(job_id: str) -> None:
    try:
        job_uuid = UUID(job_id)
    except ValueError:
        logger.warning("Worker received invalid job id", extra={"job_id": job_id})
        return

    async with async_session_maker() as session:
        cache = CacheService()
        await cache.connect()
        try:
            await run_analysis(job_uuid, session=session, cache=cache)
        finally:
            await cache.close()


async def _process_calibration_job(calibration_id: str) -> None:
    try:
        calibration_uuid = UUID(calibration_id)
    except ValueError:
        logger.warning("Worker received invalid calibration id", extra={"calibration_id": calibration_id})
        return

    async with async_session_maker() as session:
        await run_calibration(calibration_id=calibration_uuid, session=session)


async def run_worker() -> None:
    shutdown = asyncio.Event()

    def _request_shutdown(*_args) -> None:
        shutdown.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _request_shutdown)
        except NotImplementedError:
            # Windows/eventloop limitations inside some runtimes.
            signal.signal(sig, lambda *_: _request_shutdown())

    settings = get_settings()
    r = redis.from_url(settings.redis_url, encoding="utf-8", decode_responses=True)
    await r.ping()
    analysis_queue = "axiom:analysis:queue"
    calibration_queue = "axiom:calibration:queue"

    try:
        logger.info("Worker started, waiting for jobs...", extra={"queues": [calibration_queue, analysis_queue]})
        while not shutdown.is_set():
            item = await r.blpop([calibration_queue, analysis_queue], timeout=5)
            if not item:
                continue
            queue_name, payload = item
            if queue_name == calibration_queue:
                logger.info("Worker processing calibration", extra={"calibration_id": payload})
                try:
                    await _process_calibration_job(payload)
                except Exception as exc:
                    logger.exception("Worker calibration failed", extra={"calibration_id": payload, "error": str(exc)})
            else:
                logger.info("Worker processing analysis", extra={"job_id": payload})
                try:
                    await _process_analysis_job(payload)
                except Exception as exc:
                    logger.exception("Worker analysis failed", extra={"job_id": payload, "error": str(exc)})
    finally:
        await r.aclose()
        logger.info("Worker shutdown complete")


def main() -> None:
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
