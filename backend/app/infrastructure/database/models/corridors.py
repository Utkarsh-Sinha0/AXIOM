"""
AXIOM Urban V2.0 - Corridor Models

Road network topology extracted from OpenStreetMap.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from geoalchemy2 import Geography, Geometry
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from .jobs import AnalysisJob
    from .physics import PhysicsResult


class Corridor(Base, UUIDMixin):
    """
    Road network corridor extracted from OSM.
    
    Contains the full road network topology within the analysis radius,
    including junctions (nodes) and links (edges).
    """

    __tablename__ = "corridors"

    # Reference to analysis job
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    # Spatial properties
    bbox: Mapped[Optional[Any]] = mapped_column(
        Geography(geometry_type="POLYGON", srid=4326),
        nullable=True,
    )
    center: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326),
        nullable=False,
    )

    # Graph metadata
    node_count: Mapped[int] = mapped_column(nullable=False)
    edge_count: Mapped[int] = mapped_column(nullable=False)
    total_length_km: Mapped[float] = mapped_column(
        Numeric(8, 2),
        nullable=False,
    )

    # Raw OSM data for debugging
    osm_raw: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Timestamps
    imported_at: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )

    # Relationships
    job: Mapped["AnalysisJob"] = relationship(
        "AnalysisJob",
        back_populates="corridor",
    )
    junctions: Mapped[list["CorridorJunction"]] = relationship(
        "CorridorJunction",
        back_populates="corridor",
        cascade="all, delete-orphan",
    )
    links: Mapped[list["CorridorLink"]] = relationship(
        "CorridorLink",
        back_populates="corridor",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("idx_corridor_bbox", "bbox", postgresql_using="gist"),
    )

    def __repr__(self) -> str:
        return f"<Corridor(id={self.id}, nodes={self.node_count}, edges={self.edge_count})>"


class CorridorJunction(Base):
    """
    Road junction (intersection) in the network.
    
    Corresponds to a node in the NetworkX graph with degree > 2.
    """

    __tablename__ = "corridor_junctions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Reference to corridor
    corridor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("corridors.id", ondelete="CASCADE"),
        nullable=False,
    )

    # OSM reference
    osm_node_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
    )

    # Spatial location
    location: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326),
        nullable=False,
    )

    # Junction attributes
    junction_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )  # '4-way', 'T', 'roundabout', 'Y'

    control_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )  # 'signal', 'stop', 'uncontrolled', 'yield'

    lane_count: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )

    elevation_m: Mapped[Optional[float]] = mapped_column(
        Numeric(6, 2),
        nullable=True,
    )

    # Institutional friction (schools, hospitals within 200m)
    nearby_institutions: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )

    # Relationships
    corridor: Mapped["Corridor"] = relationship(
        "Corridor",
        back_populates="junctions",
    )
    outgoing_links: Mapped[list["CorridorLink"]] = relationship(
        "CorridorLink",
        back_populates="from_node",
        foreign_keys="CorridorLink.from_junction",
    )
    incoming_links: Mapped[list["CorridorLink"]] = relationship(
        "CorridorLink",
        back_populates="to_node",
        foreign_keys="CorridorLink.to_junction",
    )

    __table_args__ = (
        Index("idx_junction_location", "location", postgresql_using="gist"),
        Index("idx_junction_corridor", "corridor_id"),
        Index(
            "idx_junction_osm",
            "osm_node_id",
            postgresql_where="osm_node_id IS NOT NULL",
        ),
    )

    def __repr__(self) -> str:
        return f"<CorridorJunction(id={self.id}, type={self.junction_type})>"


class CorridorLink(Base):
    """
    Road segment connecting two junctions.
    
    Corresponds to an edge in the NetworkX graph.
    """

    __tablename__ = "corridor_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Reference to corridor
    corridor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("corridors.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Junction references
    from_junction: Mapped[int] = mapped_column(
        ForeignKey("corridor_junctions.id"),
        nullable=False,
    )
    to_junction: Mapped[int] = mapped_column(
        ForeignKey("corridor_junctions.id"),
        nullable=False,
    )

    # Geometry
    path: Mapped[Any] = mapped_column(
        Geometry(geometry_type="LINESTRING", srid=4326),
        nullable=False,
    )
    length_m: Mapped[float] = mapped_column(
        Numeric(8, 2),
        nullable=False,
    )

    # Traffic attributes
    highway_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )  # 'primary', 'secondary', 'tertiary'

    lane_count: Mapped[int] = mapped_column(
        Integer,
        default=2,
        nullable=False,
    )

    capacity_vph: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )  # Vehicles per hour

    free_flow_speed: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )  # km/hr

    current_aadt: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )  # Annual Average Daily Traffic

    # Cached physics results (denormalized for performance)
    lwr_shockwave_speed: Mapped[Optional[float]] = mapped_column(
        Numeric(6, 2),
        nullable=True,
    )
    braess_susceptibility: Mapped[Optional[float]] = mapped_column(
        Numeric(4, 2),
        nullable=True,
    )

    # OSM metadata
    osm_way_id: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
    )
    osm_tags: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
    )

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )

    # Relationships
    corridor: Mapped["Corridor"] = relationship(
        "Corridor",
        back_populates="links",
    )
    from_node: Mapped["CorridorJunction"] = relationship(
        "CorridorJunction",
        back_populates="outgoing_links",
        foreign_keys=[from_junction],
    )
    to_node: Mapped["CorridorJunction"] = relationship(
        "CorridorJunction",
        back_populates="incoming_links",
        foreign_keys=[to_junction],
    )
    physics_results: Mapped[list["PhysicsResult"]] = relationship(
        "PhysicsResult",
        back_populates="link",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint("length_m > 0", name="valid_length"),
        CheckConstraint("lane_count BETWEEN 1 AND 8", name="valid_lanes"),
        CheckConstraint("from_junction != to_junction", name="different_junctions"),
        Index("idx_link_corridor", "corridor_id"),
        Index("idx_link_path", "path", postgresql_using="gist"),
        Index("idx_link_from", "from_junction"),
        Index("idx_link_to", "to_junction"),
        Index(
            "idx_link_critical",
            "lwr_shockwave_speed",
            postgresql_where="lwr_shockwave_speed < -15",
        ),
    )

    def __repr__(self) -> str:
        return f"<CorridorLink(id={self.id}, from={self.from_junction}, to={self.to_junction})>"

    @property
    def estimated_travel_time_sec(self) -> Optional[float]:
        """Estimate travel time at free-flow speed."""
        if self.free_flow_speed and self.length_m:
            # length_m / (speed_km_hr * 1000 / 3600)
            return float(self.length_m) / (self.free_flow_speed * 1000 / 3600)
        return None
