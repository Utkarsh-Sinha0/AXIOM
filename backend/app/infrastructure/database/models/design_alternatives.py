"""
AXIOM Urban V2.0 - Design Alternatives Models

Stores baseline scenarios, design alternatives evaluated during
the iterative design exploration loop, and per-metric comparisons
against baseline.
"""

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin

if TYPE_CHECKING:
    from .jobs import AnalysisJob


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class JunctionType(str, Enum):
    """All supported junction design types."""

    DDI = "DDI"
    TURBO_ROUNDABOUT = "TURBO_ROUNDABOUT"
    STANDARD_ROUNDABOUT = "STANDARD_ROUNDABOUT"
    MINI_ROUNDABOUT = "MINI_ROUNDABOUT"
    SIGNAL_NEMA = "SIGNAL_NEMA"
    SIGNAL_ACTUATED = "SIGNAL_ACTUATED"
    SPUI = "SPUI"
    CFI = "CFI"
    MUT = "MUT"
    RCUT = "RCUT"
    ECHELON = "ECHELON"
    BOWTIE = "BOWTIE"
    JUGHANDLE = "JUGHANDLE"
    GRADE_SEPARATED = "GRADE_SEPARATED"


class EvaluationTier(str, Enum):
    """Which tier of the evaluation pipeline produced the result."""

    TIER1_FAST = "tier1_fast"      # LWR + Queue fast-screen
    TIER2_STRESS = "tier2_stress"  # Stress test screening
    TIER3_SUMO = "tier3_sumo"      # Full SUMO microsimulation


class DesignStatus(str, Enum):
    """Lifecycle of a design alternative within evaluation."""

    PENDING = "pending"
    EVALUATED = "evaluated"
    PROMOTED = "promoted"      # Advanced to next tier
    SELECTED = "selected"      # Final recommendation
    REJECTED = "rejected"


# ---------------------------------------------------------------------------
# Baseline Scenario
# ---------------------------------------------------------------------------

class BaselineScenario(Base, TimestampMixin):
    """
    Baseline (do-nothing) scenario computed from existing corridor state.

    Every subsequent design alternative is compared against this baseline
    to quantify improvement deltas.
    """

    __tablename__ = "baseline_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    # Core metrics
    avg_los: Mapped[Optional[str]] = mapped_column(
        String(2), nullable=True,
    )  # A..F
    avg_delay_sec: Mapped[Optional[float]] = mapped_column(
        Numeric(8, 2), nullable=True,
    )
    avg_queue_length_m: Mapped[Optional[float]] = mapped_column(
        Numeric(8, 2), nullable=True,
    )
    throughput_vph: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True,
    )
    safety_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True,
    )  # 0-100
    pedestrian_los: Mapped[Optional[str]] = mapped_column(
        String(2), nullable=True,
    )
    conflict_points: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True,
    )

    # Full physics snapshot (LWR, queue, pedestrian results per link)
    physics_snapshot: Mapped[Optional[dict]] = mapped_column(
        JSONB, nullable=True,
    )

    computed_at: Mapped[datetime] = mapped_column(
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    job: Mapped["AnalysisJob"] = relationship("AnalysisJob")

    __table_args__ = (
        Index("idx_baseline_job", "job_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<BaselineScenario(job={self.job_id}, los={self.avg_los}, "
            f"delay={self.avg_delay_sec}s)>"
        )


# ---------------------------------------------------------------------------
# Design Alternative
# ---------------------------------------------------------------------------

class DesignAlternative(Base, TimestampMixin):
    """
    A single junction design alternative evaluated during the
    iterative design exploration loop.

    Each job may have up to 14+ design alternatives, one per junction type.
    """

    __tablename__ = "design_alternatives"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )

    junction_type: Mapped[str] = mapped_column(
        String(30), nullable=False,
    )  # JunctionType enum value

    tier: Mapped[str] = mapped_column(
        String(20), nullable=False, default=EvaluationTier.TIER1_FAST.value,
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=DesignStatus.PENDING.value,
    )

    # ---------- scores (0-100 each) ----------
    composite_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True,
    )
    safety_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True,
    )
    throughput_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True,
    )
    cost_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True,
    )
    compliance_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True,
    )

    # ---------- raw metric results ----------
    lwr_results: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    queue_results: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    stress_results: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    sumo_results: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    compliance_details: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    # SVG content for the design drawing (populated in Sprint 5)
    svg_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Gemini reasoning for this design
    ai_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Design parameters used for physics (lane widths, signal timing, etc.)
    design_params: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    # Additional metadata (design family id, support level, driving-side applicability, etc.).
    # Additive column: older deployments may have NULL for all rows.
    design_metadata: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    # Relationships
    job: Mapped["AnalysisJob"] = relationship("AnalysisJob")
    comparisons: Mapped[list["DesignComparison"]] = relationship(
        "DesignComparison",
        back_populates="design_alternative",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'evaluated', 'promoted', 'selected', 'rejected')",
            name="valid_design_status",
        ),
        CheckConstraint(
            "tier IN ('tier1_fast', 'tier2_stress', 'tier3_sumo')",
            name="valid_tier",
        ),
        Index("idx_design_job_tier", "job_id", "tier"),
        Index("idx_design_job_type", "job_id", "junction_type"),
        Index("idx_design_composite", "composite_score"),
    )

    def __repr__(self) -> str:
        return (
            f"<DesignAlternative(id={self.id}, type={self.junction_type}, "
            f"tier={self.tier}, score={self.composite_score})>"
        )

    def promote(self, next_tier: EvaluationTier) -> None:
        """Promote this design to the next evaluation tier."""
        self.status = DesignStatus.PROMOTED.value
        self.tier = next_tier.value

    def reject(self, reason: str | None = None) -> None:
        """Reject this design from further evaluation."""
        self.status = DesignStatus.REJECTED.value
        if reason:
            self.ai_reasoning = (self.ai_reasoning or "") + f"\nRejected: {reason}"

    def select(self) -> None:
        """Mark this design as the final recommendation."""
        self.status = DesignStatus.SELECTED.value


# ---------------------------------------------------------------------------
# Design Comparison (against baseline)
# ---------------------------------------------------------------------------

class DesignComparison(Base):
    """
    Per-metric comparison of a design alternative against the baseline.

    One row per (design_alternative, metric_name).
    """

    __tablename__ = "design_comparisons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    design_alternative_id: Mapped[int] = mapped_column(
        ForeignKey("design_alternatives.id", ondelete="CASCADE"),
        nullable=False,
    )

    metric_name: Mapped[str] = mapped_column(
        String(50), nullable=False,
    )  # e.g. "avg_delay_sec", "throughput_vph", "safety_score"

    baseline_value: Mapped[Optional[float]] = mapped_column(
        Numeric(12, 4), nullable=True,
    )
    design_value: Mapped[Optional[float]] = mapped_column(
        Numeric(12, 4), nullable=True,
    )
    delta_pct: Mapped[Optional[float]] = mapped_column(
        Numeric(8, 2), nullable=True,
    )
    improvement: Mapped[Optional[bool]] = mapped_column(
        nullable=True,
    )  # True = design is better, False = worse

    # Relationship
    design_alternative: Mapped["DesignAlternative"] = relationship(
        "DesignAlternative",
        back_populates="comparisons",
    )

    __table_args__ = (
        Index("idx_comparison_job", "job_id"),
        Index("idx_comparison_design", "design_alternative_id"),
        Index("idx_comparison_metric", "job_id", "metric_name"),
    )

    def __repr__(self) -> str:
        return (
            f"<DesignComparison(design={self.design_alternative_id}, "
            f"metric={self.metric_name}, delta={self.delta_pct}%)>"
        )
