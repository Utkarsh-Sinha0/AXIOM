"""
AXIOM Urban - Calibration API

Async video calibration pipeline:
1) Upload video
2) Worker extracts observed flow (YOLO) and fits SUMO vType parameters
3) Persist result for later analysis jobs via calibration_id
"""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.infrastructure.database.session import get_db
from app.infrastructure.database.models.calibration import CalibrationRun
from app.infrastructure.messaging.job_queue import JobQueue
from app.infrastructure.storage.local import LocalStorageService

logger = get_logger(__name__)
router = APIRouter(tags=["calibration"])


class CalibrationUploadResponse(BaseModel):
    calibration_id: UUID
    status: str


class CalibrationGetResponse(BaseModel):
    calibration_id: UUID
    status: str
    created_at: str
    started_at: str | None
    completed_at: str | None
    observed_flow_vph: float | None = None
    observed_meta: dict | None = None
    calibrated_vtype_params: dict | None = None
    sumo_fit_meta: dict | None = None
    error_message: str | None = None


@router.post(
    "/upload",
    response_model=CalibrationUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_calibration_video(
    file: UploadFile = File(...),
    sample_seconds: int = Form(60),
    max_fps: int = Form(10),
    lat: float | None = Form(None),
    lon: float | None = Form(None),
    radius_m: int | None = Form(None),
    db: AsyncSession = Depends(get_db),
) -> CalibrationUploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    filename = file.filename.lower()
    allowed_ext = (".mp4", ".mov", ".avi", ".mkv")
    if not filename.endswith(allowed_ext):
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Allowed: {', '.join(allowed_ext)}")

    # Sanitize and unique name
    ext = "." + filename.split(".")[-1]
    calibration_id = uuid4()
    storage_name = f"calibration_{calibration_id}{ext}"

    storage = LocalStorageService()
    try:
        video_rel_path = await storage.save_file(file.file, storage_name)
    except Exception as exc:
        logger.exception("Calibration upload failed", extra={"error": str(exc)})
        raise HTTPException(status_code=500, detail="Failed to store uploaded video") from exc

    meta: dict = {
        "sample_seconds": int(max(5, min(int(sample_seconds or 60), 600))),
        "max_fps": int(max(1, min(int(max_fps or 10), 30))),
    }
    if lat is not None and lon is not None:
        meta["lat"] = float(lat)
        meta["lon"] = float(lon)
    if radius_m is not None:
        meta["radius_m"] = int(radius_m)

    run = CalibrationRun(
        id=calibration_id,
        status="pending",
        video_storage_path=str(video_rel_path),
        observed_meta=meta,
    )
    db.add(run)
    await db.commit()

    queue = JobQueue(queue_name="axiom:calibration:queue")
    await queue.connect()
    try:
        await queue.enqueue(str(calibration_id))
    finally:
        await queue.close()

    return CalibrationUploadResponse(calibration_id=calibration_id, status=run.status)


@router.get(
    "/{calibration_id}",
    response_model=CalibrationGetResponse,
)
async def get_calibration_run(
    calibration_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> CalibrationGetResponse:
    run = await db.scalar(select(CalibrationRun).where(CalibrationRun.id == calibration_id))
    if not run:
        raise HTTPException(status_code=404, detail="Calibration not found")

    def _dt(value) -> str | None:  # noqa: ANN001 - tiny helper
        if value is None:
            return None
        try:
            return value.isoformat()
        except Exception:
            return None

    return CalibrationGetResponse(
        calibration_id=run.id,
        status=run.status,
        created_at=_dt(run.created_at) or "",
        started_at=_dt(run.started_at),
        completed_at=_dt(run.completed_at),
        observed_flow_vph=run.observed_flow_vph,
        observed_meta=run.observed_meta,
        calibrated_vtype_params=run.calibrated_vtype_params,
        sumo_fit_meta=run.sumo_fit_meta,
        error_message=run.error_message,
    )

