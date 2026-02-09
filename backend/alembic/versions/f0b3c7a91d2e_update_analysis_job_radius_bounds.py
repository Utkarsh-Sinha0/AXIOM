"""Update analysis_jobs radius bounds to 50..1500

Revision ID: f0b3c7a91d2e
Revises: d4e5b7f2a1c3
Create Date: 2026-02-09 00:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f0b3c7a91d2e"
down_revision: Union[str, None] = "d4e5b7f2a1c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _find_radius_check_constraints() -> list[str]:
    """Return check constraint names on analysis_jobs that mention radius_m."""
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            """
            SELECT c.conname, pg_get_constraintdef(c.oid) AS def
            FROM pg_constraint c
            WHERE c.conrelid = 'analysis_jobs'::regclass
              AND c.contype = 'c'
            """
        )
    ).fetchall()
    names: list[str] = []
    for name, definition in rows:
        if not definition:
            continue
        if "radius_m" in definition:
            names.append(name)
    return names


def _quote_ident(ident: str) -> str:
    # Identifiers are double-quoted in Postgres; escape internal quotes defensively.
    return '"' + ident.replace('"', '""') + '"'


def upgrade() -> None:
    # Drop any existing radius check(s), using raw SQL to avoid Alembic/SQLAlchemy
    # naming_convention rewriting (which can otherwise double-prefix names).
    for conname in _find_radius_check_constraints():
        op.execute(sa.text(f"ALTER TABLE analysis_jobs DROP CONSTRAINT IF EXISTS {_quote_ident(conname)}"))

    # Recreate with the exact name expected by the app/logs.
    op.execute(
        sa.text(
            "ALTER TABLE analysis_jobs "
            "ADD CONSTRAINT ck_analysis_jobs_valid_radius "
            "CHECK (radius_m BETWEEN 50 AND 1500)"
        )
    )

    # Align DB default with app/API defaults (and keep it within the bounds).
    op.execute(sa.text("ALTER TABLE analysis_jobs ALTER COLUMN radius_m SET DEFAULT 500"))


def downgrade() -> None:
    # Drop radius check(s) if present.
    for conname in _find_radius_check_constraints():
        op.execute(sa.text(f"ALTER TABLE analysis_jobs DROP CONSTRAINT IF EXISTS {_quote_ident(conname)}"))

    # Restore previous bounds/default.
    op.execute(
        sa.text(
            "ALTER TABLE analysis_jobs "
            "ADD CONSTRAINT ck_analysis_jobs_valid_radius "
            "CHECK (radius_m BETWEEN 500 AND 5000)"
        )
    )
    op.execute(sa.text("ALTER TABLE analysis_jobs ALTER COLUMN radius_m SET DEFAULT 2500"))
