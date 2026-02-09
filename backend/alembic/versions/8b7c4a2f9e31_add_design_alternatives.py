"""Add baseline and design alternative models

Revision ID: 8b7c4a2f9e31
Revises: 76427f4ec787
Create Date: 2026-02-06 15:05:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "8b7c4a2f9e31"
down_revision: Union[str, None] = "76427f4ec787"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Baseline scenarios
    op.create_table(
        "baseline_scenarios",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.UUID(), sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("avg_los", sa.String(length=2), nullable=True),
        sa.Column("avg_delay_sec", sa.Numeric(8, 2), nullable=True),
        sa.Column("avg_queue_length_m", sa.Numeric(8, 2), nullable=True),
        sa.Column("throughput_vph", sa.Integer(), nullable=True),
        sa.Column("safety_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("pedestrian_los", sa.String(length=2), nullable=True),
        sa.Column("conflict_points", sa.Integer(), nullable=True),
        sa.Column("physics_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_baseline_job", "baseline_scenarios", ["job_id"])

    # Design alternatives
    op.create_table(
        "design_alternatives",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.UUID(), sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("junction_type", sa.String(length=30), nullable=False),
        sa.Column("tier", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("composite_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("safety_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("throughput_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("cost_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("compliance_score", sa.Numeric(5, 2), nullable=True),
        sa.Column("lwr_results", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("queue_results", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("stress_results", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("sumo_results", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("compliance_details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("svg_content", sa.Text(), nullable=True),
        sa.Column("ai_reasoning", sa.Text(), nullable=True),
        sa.Column("design_params", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'evaluated', 'promoted', 'selected', 'rejected')",
            name="valid_design_status",
        ),
        sa.CheckConstraint(
            "tier IN ('tier1_fast', 'tier2_stress', 'tier3_sumo')",
            name="valid_tier",
        ),
    )
    op.create_index("idx_design_job_tier", "design_alternatives", ["job_id", "tier"])
    op.create_index("idx_design_job_type", "design_alternatives", ["job_id", "junction_type"])
    op.create_index("idx_design_composite", "design_alternatives", ["composite_score"])

    # Design comparisons
    op.create_table(
        "design_comparisons",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.UUID(), sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("design_alternative_id", sa.Integer(), sa.ForeignKey("design_alternatives.id", ondelete="CASCADE"), nullable=False),
        sa.Column("metric_name", sa.String(length=50), nullable=False),
        sa.Column("baseline_value", sa.Numeric(12, 4), nullable=True),
        sa.Column("design_value", sa.Numeric(12, 4), nullable=True),
        sa.Column("delta_pct", sa.Numeric(8, 2), nullable=True),
        sa.Column("improvement", sa.Boolean(), nullable=True),
    )
    op.create_index("idx_comparison_job", "design_comparisons", ["job_id"])
    op.create_index("idx_comparison_design", "design_comparisons", ["design_alternative_id"])
    op.create_index("idx_comparison_metric", "design_comparisons", ["job_id", "metric_name"])


def downgrade() -> None:
    op.drop_index("idx_comparison_metric", table_name="design_comparisons")
    op.drop_index("idx_comparison_design", table_name="design_comparisons")
    op.drop_index("idx_comparison_job", table_name="design_comparisons")
    op.drop_table("design_comparisons")

    op.drop_index("idx_design_composite", table_name="design_alternatives")
    op.drop_index("idx_design_job_type", table_name="design_alternatives")
    op.drop_index("idx_design_job_tier", table_name="design_alternatives")
    op.drop_table("design_alternatives")

    op.drop_index("idx_baseline_job", table_name="baseline_scenarios")
    op.drop_table("baseline_scenarios")
