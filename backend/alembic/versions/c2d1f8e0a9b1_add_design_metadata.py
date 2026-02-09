"""Add design_metadata JSONB column to design_alternatives

Revision ID: c2d1f8e0a9b1
Revises: a3f1b9d2c4e7
Create Date: 2026-02-08 00:00:00

Additive migration to store design family + support level metadata without
overloading existing JSON fields. Safe to run multiple times.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.dialects import postgresql

revision: str = "c2d1f8e0a9b1"
down_revision: Union[str, None] = "a3f1b9d2c4e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table_name: str, column_name: str) -> bool:
    bind = op.get_bind()
    inspector = sa_inspect(bind)
    columns = [col["name"] for col in inspector.get_columns(table_name)]
    return column_name in columns


def upgrade() -> None:
    if _column_exists("design_alternatives", "design_metadata"):
        return
    op.add_column(
        "design_alternatives",
        sa.Column("design_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    if not _column_exists("design_alternatives", "design_metadata"):
        return
    op.drop_column("design_alternatives", "design_metadata")

