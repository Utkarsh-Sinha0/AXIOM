"""Add calibration_runs table

Revision ID: b7a1c2d3e4f5
Revises: f0b3c7a91d2e
Create Date: 2026-02-09
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "b7a1c2d3e4f5"
down_revision: Union[str, None] = "f0b3c7a91d2e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "calibration_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("video_storage_path", sa.String(length=512), nullable=False),
        sa.Column("observed_flow_vph", sa.Float(), nullable=True),
        sa.Column("observed_meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("calibrated_vtype_params", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("sumo_fit_meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed')",
            name="valid_calibration_status",
        ),
    )
    op.create_index("idx_calibration_status", "calibration_runs", ["status"])
    op.create_index("idx_calibration_created", "calibration_runs", ["created_at"])
    op.create_index("idx_calibration_updated", "calibration_runs", ["updated_at"])


def downgrade() -> None:
    op.drop_index("idx_calibration_updated", table_name="calibration_runs")
    op.drop_index("idx_calibration_created", table_name="calibration_runs")
    op.drop_index("idx_calibration_status", table_name="calibration_runs")
    op.drop_table("calibration_runs")

