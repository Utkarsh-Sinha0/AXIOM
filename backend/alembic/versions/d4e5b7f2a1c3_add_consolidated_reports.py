"""Add consolidated_reports table

Revision ID: d4e5b7f2a1c3
Revises: c2d1f8e0a9b1
Create Date: 2026-02-08 00:00:01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.dialects import postgresql

revision: str = "d4e5b7f2a1c3"
down_revision: Union[str, None] = "c2d1f8e0a9b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(table_name: str) -> bool:
    bind = op.get_bind()
    inspector = sa_inspect(bind)
    return table_name in inspector.get_table_names()


def upgrade() -> None:
    if _table_exists("consolidated_reports"):
        return

    op.create_table(
        "consolidated_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column("job_ids_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("pdf_path", sa.String(length=500), nullable=True),
        sa.Column("html_path", sa.String(length=500), nullable=True),
        sa.Column("file_size_kb", sa.Integer(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_index(
        "idx_consolidated_report_created",
        "consolidated_reports",
        ["created_at"],
    )


def downgrade() -> None:
    if not _table_exists("consolidated_reports"):
        return
    op.drop_index("idx_consolidated_report_created", table_name="consolidated_reports")
    op.drop_table("consolidated_reports")

