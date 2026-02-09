"""Initial schema with PostGIS

Revision ID: 001
Revises:
Create Date: 2026-01-31 05:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import geoalchemy2
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable PostGIS extensions
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_stat_statements")

    # 1. analysis_jobs
    op.create_table(
        "analysis_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("center_point", geoalchemy2.Geography(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column("radius_m", sa.Integer(), nullable=False, server_default="2500"),
        sa.Column("input_params", postgresql.JSONB(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("status IN ('pending', 'running', 'completed', 'failed')", name="valid_status"),
        sa.CheckConstraint("radius_m BETWEEN 500 AND 5000", name="valid_radius"),
    )
    op.create_index("idx_jobs_status", "analysis_jobs", ["status"], postgresql_where="status IN ('pending', 'running')")
    op.create_index("idx_jobs_created", "analysis_jobs", ["created_at"])

    # 2. corridors
    op.create_table(
        "corridors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("bbox", geoalchemy2.Geography(geometry_type="POLYGON", srid=4326), nullable=True),
        sa.Column("center", geoalchemy2.Geography(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column("node_count", sa.Integer(), nullable=False),
        sa.Column("edge_count", sa.Integer(), nullable=False),
        sa.Column("total_length_km", sa.Numeric(8, 2), nullable=False),
        sa.Column("osm_raw", postgresql.JSONB(), nullable=True),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("idx_corridor_bbox", "corridors", ["bbox"], postgresql_using="gist")

    # 3. corridor_junctions
    op.create_table(
        "corridor_junctions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("corridor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("corridors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("osm_node_id", sa.BigInteger(), nullable=True),
        sa.Column("location", geoalchemy2.Geography(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column("junction_type", sa.String(50), nullable=True),
        sa.Column("control_type", sa.String(50), nullable=True),
        sa.Column("lane_count", sa.Integer(), nullable=True),
        sa.Column("elevation_m", sa.Numeric(6, 2), nullable=True),
        sa.Column("nearby_institutions", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("idx_junction_location", "corridor_junctions", ["location"], postgresql_using="gist")
    op.create_index("idx_junction_corridor", "corridor_junctions", ["corridor_id"])
    op.create_index("idx_junction_osm", "corridor_junctions", ["osm_node_id"], postgresql_where="osm_node_id IS NOT NULL")

    # 4. corridor_links
    op.create_table(
        "corridor_links",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("corridor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("corridors.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_junction", sa.Integer(), sa.ForeignKey("corridor_junctions.id"), nullable=False),
        sa.Column("to_junction", sa.Integer(), sa.ForeignKey("corridor_junctions.id"), nullable=False),
        sa.Column("path", geoalchemy2.Geometry(geometry_type="LINESTRING", srid=4326), nullable=False),
        sa.Column("length_m", sa.Numeric(8, 2), nullable=False),
        sa.Column("highway_type", sa.String(50), nullable=True),
        sa.Column("lane_count", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("capacity_vph", sa.Integer(), nullable=True),
        sa.Column("free_flow_speed", sa.Integer(), nullable=True),
        sa.Column("current_aadt", sa.Integer(), nullable=True),
        sa.Column("lwr_shockwave_speed", sa.Numeric(6, 2), nullable=True),
        sa.Column("braess_susceptibility", sa.Numeric(4, 2), nullable=True),
        sa.Column("osm_way_id", sa.BigInteger(), nullable=True),
        sa.Column("osm_tags", postgresql.JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.CheckConstraint("length_m > 0", name="valid_length"),
        sa.CheckConstraint("lane_count BETWEEN 1 AND 8", name="valid_lanes"),
        sa.CheckConstraint("from_junction != to_junction", name="different_junctions"),
    )
    op.create_index("idx_link_corridor", "corridor_links", ["corridor_id"])
    op.create_index("idx_link_path", "corridor_links", ["path"], postgresql_using="gist")
    op.create_index("idx_link_from", "corridor_links", ["from_junction"])
    op.create_index("idx_link_to", "corridor_links", ["to_junction"])
    op.create_index("idx_link_critical", "corridor_links", ["lwr_shockwave_speed"], postgresql_where="lwr_shockwave_speed < -15")

    # 5. agent_thoughts
    op.create_table(
        "agent_thoughts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_number", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(64), nullable=False),
        sa.Column("thought_text", sa.Text(), nullable=False),
        sa.Column("tool_name", sa.String(100), nullable=True),
        sa.Column("tool_input", postgresql.JSONB(), nullable=True),
        sa.Column("tool_output", postgresql.JSONB(), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("execution_time_ms", sa.Integer(), nullable=True),
        sa.Column("parent_thought_id", sa.Integer(), sa.ForeignKey("agent_thoughts.id"), nullable=True),
        sa.CheckConstraint("step_number >= 0", name="valid_step"),
    )
    op.create_index("idx_thoughts_job_step", "agent_thoughts", ["job_id", "step_number"])
    op.create_index("idx_thoughts_timestamp", "agent_thoughts", ["timestamp"])
    op.create_index("idx_thoughts_stage", "agent_thoughts", ["stage"])

    # 6. physics_results
    op.create_table(
        "physics_results",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("link_id", sa.Integer(), sa.ForeignKey("corridor_links.id", ondelete="CASCADE"), nullable=False),
        sa.Column("density_crit", sa.Numeric(6, 2), nullable=True),
        sa.Column("wave_speed", sa.Numeric(6, 2), nullable=True),
        sa.Column("queue_length_m", sa.Numeric(8, 2), nullable=True),
        sa.Column("cascade_time_min", sa.Numeric(6, 2), nullable=True),
        sa.Column("paradox_risk", sa.Numeric(4, 2), nullable=True),
        sa.Column("system_cost_delta_pct", sa.Numeric(6, 2), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("model_version", sa.String(20), nullable=False, server_default="LWR-v1.0"),
        sa.UniqueConstraint("job_id", "link_id", name="unique_job_link"),
        sa.CheckConstraint("paradox_risk IS NULL OR (paradox_risk >= 0 AND paradox_risk <= 1)", name="valid_paradox_risk"),
    )
    op.create_index("idx_physics_job", "physics_results", ["job_id"])
    op.create_index("idx_physics_link", "physics_results", ["link_id"])
    op.create_index("idx_physics_critical", "physics_results", ["wave_speed"], postgresql_where="wave_speed < -15")

    # 7. generated_reports
    op.create_table(
        "generated_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("summary_markdown", sa.Text(), nullable=True),
        sa.Column("geometry_svgs", postgresql.JSONB(), nullable=True),
        sa.Column("compliance_score", sa.Integer(), nullable=False),
        sa.Column("recommendations", postgresql.JSONB(), nullable=True),
        sa.Column("pdf_path", sa.String(500), nullable=True),
        sa.Column("html_path", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("file_size_kb", sa.Integer(), nullable=True),
        sa.CheckConstraint("compliance_score >= 0 AND compliance_score <= 100", name="valid_compliance_score"),
    )
    op.create_index("idx_report_job", "generated_reports", ["job_id"])
    op.create_index("idx_report_created", "generated_reports", ["created_at"])

    # 8. cache_metadata
    op.create_table(
        "cache_metadata",
        sa.Column("key", sa.String(255), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("hit_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("data_size_bytes", sa.Integer(), nullable=True),
    )
    op.create_index("idx_cache_expires", "cache_metadata", ["expires_at"])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("cache_metadata")
    op.drop_table("generated_reports")
    op.drop_table("physics_results")
    op.drop_table("agent_thoughts")
    op.drop_table("corridor_links")
    op.drop_table("corridor_junctions")
    op.drop_table("corridors")
    op.drop_table("analysis_jobs")

    # Drop extensions (optional - usually keep them)
    # op.execute("DROP EXTENSION IF EXISTS pg_stat_statements")
    # op.execute("DROP EXTENSION IF EXISTS postgis")
    # op.execute('DROP EXTENSION IF EXISTS "uuid-ossp"')
