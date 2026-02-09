"""
AXIOM Urban - Calibration Runs Model

Stores async video-based calibration runs (YOLO observed flow + SUMO auto-tuning).
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from sqlalchemy import CheckConstraint, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, TimestampMixin, UUIDMixin, utcnow


class CalibrationStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class CalibrationRun(Base, UUIDMixin, TimestampMixin):
    """
    Async video calibration run.

    The uploaded video is stored in LocalStorageService under the uploads root and referenced
    by video_storage_path (relative path).
    """

    __tablename__ = "calibration_runs"

    status: Mapped[str] = mapped_column(
        String(20),
        default=CalibrationStatus.PENDING.value,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        default=utcnow,
        onupdate=utcnow,
        nullable=False,
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(nullable=True, default=None)
    completed_at: Mapped[Optional[datetime]] = mapped_column(nullable=True, default=None)

    video_storage_path: Mapped[str] = mapped_column(String(512), nullable=False)

    observed_flow_vph: Mapped[Optional[float]] = mapped_column(nullable=True, default=None)
    observed_meta: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)

    calibrated_vtype_params: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    sumo_fit_meta: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)

    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None)

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed')",
            name="valid_calibration_status",
        ),
        Index("idx_calibration_status", "status"),
        Index("idx_calibration_created", "created_at"),
        Index("idx_calibration_updated", "updated_at"),
    )

