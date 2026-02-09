"""
AXIOM Urban V2.0 - Agent Thoughts and Reports Models

Stores agent reasoning steps (for explainability) and generated reports.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin

if TYPE_CHECKING:
    from .jobs import AnalysisJob


class AgentThought(Base):
    """
    Agent reasoning step for explainability.
    
    Logs each step of the agent's execution including tool calls,
    inputs, outputs, and timing information. This makes the agent's
    reasoning transparent and auditable.
    """

    __tablename__ = "agent_thoughts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Reference to job
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Step ordering
    step_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Stage information
    stage: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )  # 'INIT', 'OSM_FETCH', 'PHYSICS_BASELINE', etc.

    # Human-readable thought
    thought_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # Tool execution trace
    tool_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )  # null for INIT/DONE stages

    tool_input: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )

    tool_output: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Timing
    timestamp: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )

    execution_time_ms: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    # Hierarchical structure (for future nested tools)
    parent_thought_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("agent_thoughts.id"),
        nullable=True,
    )

    # Relationships
    job: Mapped["AnalysisJob"] = relationship(
        "AnalysisJob",
        back_populates="thoughts",
    )
    parent: Mapped[Optional["AgentThought"]] = relationship(
        "AgentThought",
        remote_side=[id],
        backref="children",
    )

    __table_args__ = (
        CheckConstraint("step_number >= 0", name="valid_step"),
        Index("idx_thoughts_job_step", "job_id", "step_number"),
        Index("idx_thoughts_timestamp", "timestamp"),
        Index("idx_thoughts_stage", "stage"),
    )

    def __repr__(self) -> str:
        return f"<AgentThought(job={self.job_id}, step={self.step_number}, stage={self.stage})>"


class GeneratedReport(Base, UUIDMixin):
    """
    Generated analysis report.
    
    Stores all outputs from a completed analysis including
    summary text, SVG geometry files, compliance score, and
    recommendations.
    
    Sprint 8: Enhanced with location names, before/after metrics,
    detailed recommendations, and 30-day validation plan.
    """

    __tablename__ = "generated_reports"

    # Reference to job
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    # Content
    summary_markdown: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    geometry_svgs: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )  # {"J3_ddi": "<svg>...</svg>", ...}

    compliance_score: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    recommendations: Mapped[Optional[list]] = mapped_column(
        JSONB,
        nullable=True,
    )  # [{"type": "violation", "severity": "high", ...}]

    # File paths
    pdf_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    html_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    # Metadata
    created_at: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )

    file_size_kb: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    # Sprint 8: Enhanced report fields
    location_name: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )  # Geocoded location name (e.g., "Silk Board Junction, Bangalore")

    methodology_text: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )  # Analysis methodology explanation

    before_metrics: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )  # {"delay_sec": 45, "los": "E", "queue_m": 120, ...}

    after_metrics: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )  # {"delay_sec": 25, "los": "C", "queue_m": 60, ...}

    detailed_recommendations: Mapped[Optional[list]] = mapped_column(
        JSONB,
        nullable=True,
    )  # Enhanced recommendations with methodology and cost-benefit

    validation_plan: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )  # 30-day validation plan with phases and success metrics

    cost_benefit_summary: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )  # {"total_cost": 500000, "benefit_ratio": 3.5, ...}

    # Relationships
    job: Mapped["AnalysisJob"] = relationship(
        "AnalysisJob",
        back_populates="report",
    )

    __table_args__ = (
        CheckConstraint(
            "compliance_score >= 0 AND compliance_score <= 100",
            name="valid_compliance_score",
        ),
        Index("idx_report_job", "job_id"),
        Index("idx_report_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<GeneratedReport(job={self.job_id}, score={self.compliance_score})>"


class ConsolidatedReport(Base, UUIDMixin):
    """
    Additive multi-job report artifact metadata.

    Stores merged PDF/HTML output spanning multiple analysis job IDs.
    """

    __tablename__ = "consolidated_reports"

    job_ids_json: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
    )

    pdf_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    html_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    file_size_kb: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    summary: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )

    __table_args__ = (
        Index("idx_consolidated_report_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<ConsolidatedReport(id={self.id}, jobs={len(self.job_ids_json or [])})>"


class CacheMetadata(Base):
    """
    Metadata for Redis cache entries.
    
    Tracks cache entries for monitoring and invalidation.
    """

    __tablename__ = "cache_metadata"

    key: Mapped[str] = mapped_column(
        String(255),
        primary_key=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )

    expires_at: Mapped[datetime] = mapped_column(
        nullable=False,
    )

    hit_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    data_size_bytes: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    __table_args__ = (
        Index("idx_cache_expires", "expires_at"),
    )

    def __repr__(self) -> str:
        return f"<CacheMetadata(key={self.key}, hits={self.hit_count})>"
