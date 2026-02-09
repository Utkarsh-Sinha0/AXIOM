"""
AXIOM Urban V2.0 - Corridor Models Tests

Tests for TASK-1.4: Corridor, CorridorJunction, CorridorLink Models
"""

import pytest
from sqlalchemy import select

from app.infrastructure.database.models import (
    AnalysisJob,
    Corridor,
    CorridorJunction,
    CorridorLink,
)


class TestCorridorModels:
    """Tests for Corridor-related models."""

    @pytest.mark.asyncio
    async def test_create_corridor(self, session):
        """Test creating a corridor linked to a job."""
        # Create job first
        job = AnalysisJob.create(lat=12.9172, lon=77.6412)
        session.add(job)
        await session.commit()
        
        # Create corridor
        corridor = Corridor(
            job_id=job.id,
            center="POINT(77.6412 12.9172)",
            node_count=45,
            edge_count=78,
            total_length_km=5.2,
        )
        session.add(corridor)
        await session.commit()
        
        assert corridor.id is not None
        assert corridor.job_id == job.id
        assert corridor.node_count == 45

    @pytest.mark.asyncio
    async def test_corridor_junction_relationship(self, session):
        """Test junction-corridor relationship."""
        job = AnalysisJob.create(lat=12.9, lon=77.6)
        session.add(job)
        await session.commit()
        
        corridor = Corridor(
            job_id=job.id,
            center="POINT(77.6 12.9)",
            node_count=2,
            edge_count=1,
            total_length_km=1.0,
        )
        session.add(corridor)
        await session.commit()
        
        # Create junctions
        j1 = CorridorJunction(
            corridor_id=corridor.id,
            location="POINT(77.60 12.90)",
            junction_type="4-way",
            control_type="signal",
        )
        j2 = CorridorJunction(
            corridor_id=corridor.id,
            location="POINT(77.61 12.91)",
            junction_type="T",
            control_type="stop",
        )
        session.add_all([j1, j2])
        await session.commit()
        
        # Verify relationship
        await session.refresh(corridor)
        assert len(corridor.junctions) == 2

    @pytest.mark.asyncio
    async def test_corridor_link_creation(self, session):
        """Test creating links between junctions."""
        job = AnalysisJob.create(lat=12.9, lon=77.6)
        session.add(job)
        await session.commit()
        
        corridor = Corridor(
            job_id=job.id,
            center="POINT(77.6 12.9)",
            node_count=2,
            edge_count=1,
            total_length_km=1.5,
        )
        session.add(corridor)
        await session.commit()
        
        j1 = CorridorJunction(corridor_id=corridor.id, location="POINT(77.60 12.90)")
        j2 = CorridorJunction(corridor_id=corridor.id, location="POINT(77.61 12.91)")
        session.add_all([j1, j2])
        await session.commit()
        
        # Create link
        link = CorridorLink(
            corridor_id=corridor.id,
            from_junction=j1.id,
            to_junction=j2.id,
            path="LINESTRING(77.60 12.90, 77.61 12.91)",
            length_m=1500.0,
            highway_type="primary",
            lane_count=4,
            free_flow_speed=60,
        )
        session.add(link)
        await session.commit()
        
        assert link.id is not None
        assert link.length_m == 1500.0
        
        # Test travel time property
        assert link.estimated_travel_time_sec is not None
        assert link.estimated_travel_time_sec > 0

    @pytest.mark.asyncio
    async def test_cascade_delete(self, session):
        """Test that deleting a job cascades to corridor and related objects."""
        job = AnalysisJob.create(lat=12.9, lon=77.6)
        session.add(job)
        await session.commit()
        
        corridor = Corridor(
            job_id=job.id,
            center="POINT(77.6 12.9)",
            node_count=1,
            edge_count=0,
            total_length_km=0,
        )
        session.add(corridor)
        await session.commit()
        
        junction = CorridorJunction(
            corridor_id=corridor.id,
            location="POINT(77.6 12.9)",
        )
        session.add(junction)
        await session.commit()
        
        corridor_id = corridor.id
        junction_id = junction.id
        
        # Delete job
        await session.delete(job)
        await session.commit()
        
        # Verify cascade
        result = await session.execute(
            select(Corridor).where(Corridor.id == corridor_id)
        )
        assert result.scalar_one_or_none() is None
        
        result = await session.execute(
            select(CorridorJunction).where(CorridorJunction.id == junction_id)
        )
        assert result.scalar_one_or_none() is None

    @pytest.mark.asyncio
    async def test_junction_with_institutions(self, session):
        """Test junction with nearby institutions."""
        job = AnalysisJob.create(lat=12.9, lon=77.6)
        corridor = Corridor(
            job_id=job.id,
            center="POINT(77.6 12.9)",
            node_count=1,
            edge_count=0,
            total_length_km=0,
        )
        session.add_all([job, corridor])
        await session.commit()
        
        junction = CorridorJunction(
            corridor_id=corridor.id,
            location="POINT(77.6 12.9)",
            nearby_institutions=[
                {"type": "school", "name": "Test School", "distance_m": 150},
                {"type": "hospital", "name": "Test Hospital", "distance_m": 180},
            ],
        )
        session.add(junction)
        await session.commit()
        
        await session.refresh(junction)
        assert len(junction.nearby_institutions) == 2
        assert junction.nearby_institutions[0]["type"] == "school"
