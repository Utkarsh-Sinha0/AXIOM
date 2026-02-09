"""Backfill composite_score from legacy score column if it exists

Revision ID: a3f1b9d2c4e7
Revises: 8b7c4a2f9e31
Create Date: 2026-02-08 12:00:00

Handles migration from legacy schema where design_alternatives had a
`score` column instead of `composite_score`. If the `score` column exists,
copies its values into `composite_score` and drops `score`. This is
idempotent -- safe to run even if the legacy column does not exist.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect as sa_inspect

# revision identifiers, used by Alembic.
revision: str = "a3f1b9d2c4e7"
down_revision: Union[str, None] = "8b7c4a2f9e31"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table_name: str, column_name: str) -> bool:
    """Check if a column exists on a table using the current connection."""
    bind = op.get_bind()
    inspector = sa_inspect(bind)
    columns = [col["name"] for col in inspector.get_columns(table_name)]
    return column_name in columns


def upgrade() -> None:
    # Only backfill if the legacy `score` column exists on design_alternatives
    if not _column_exists("design_alternatives", "score"):
        # No legacy column -- nothing to migrate
        return

    # Backfill composite_score from score where composite_score is NULL
    op.execute(
        """
        UPDATE design_alternatives
        SET composite_score = score
        WHERE composite_score IS NULL
          AND score IS NOT NULL
        """
    )

    # Drop the legacy score column now that data is migrated
    op.drop_column("design_alternatives", "score")


def downgrade() -> None:
    # Re-add the legacy score column and copy data back
    if _column_exists("design_alternatives", "score"):
        return

    op.add_column(
        "design_alternatives",
        sa.Column("score", sa.Numeric(5, 2), nullable=True),
    )

    op.execute(
        """
        UPDATE design_alternatives
        SET score = composite_score
        WHERE score IS NULL
          AND composite_score IS NOT NULL
        """
    )
