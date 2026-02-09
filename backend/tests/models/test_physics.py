"""
Tests for Physics Results Model.

TASK-1.5 validation tests.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.infrastructure.database.models import (
    AnalysisJob,
    Corridor,
    CorridorJunction,
    CorridorLink,
    PhysicsResult,
)


class TestPhysicsResultModel:
    """Tests for PhysicsResult model."""

    @pytest.fixture
    async def setup_corridor(self, session):
        """Create job, corridor, and link for physics tests."""
        job = AnalysisJob.create(lat=12.9172, lon=77.6412)
        session.add(job)
        await session.commit()
        
        corridor = Corridor(
            job_id=job.id,
            center="POINT(77.6412 12.9172)",
            node_count=2,
            edge_count=1,
            total_length_km=1.0,
        )
        session.add(corridor)
        await session.commit()
        
        j1 = CorridorJunction(corridor_id=corridor.id, location="POINT(77.64 12.91)")
        j2 = CorridorJunction(corridor_id=corridor.id, location="POINT(77.65 12.92)")
        session.add_all([j1, j2])
        await session.commit()
        
        link = CorridorLink(
            corridor_id=corridor.id,
            from_junction=j1.id,
            to_junction=j2.id,
            path="LINESTRING(77.64 12.91, 77.65 12.92)",
            length_m=1500.0,
        )
        session.add(link)
        await session.commit()
        
        return job, link

    @pytest.mark.asyncio
    async def test_create_physics_result(self, session, setup_corridor):
        """Test creating a physics result."""
        job, link = await setup_corridor
        
        result = PhysicsResult(
            job_id=job.id,
            link_id=link.id,
            wave_speed=-18.5,
            density_crit=60.0,
            queue_length_m=250.0,
        )
        session.add(result)
        await session.commit()
        
        assert result.id is not None
        assert result.wave_speed == -18.5

    @pytest.mark.asyncio
    async def test_physics_result_unique_constraint(self, session, setup_corridor):
        """
        Test unique constraint on (job_id, link_id).
        
        Acceptance Criteria:
        - [ ] Unique constraint on (job_id, link_id)
        """
        job, link = await setup_corridor
        
        result1 = PhysicsResult(
            job_id=job.id,
            link_id=link.id,
            wave_speed=-18.5,
        )
        session.add(result1)
        await session.commit()
        
        # Duplicate should fail
        result2 = PhysicsResult(
            job_id=job.id,
            link_id=link.id,
            wave_speed=-20.0,
        )
        session.add(result2)
        
        with pytest.raises(IntegrityError):
            await session.commit()

    @pytest.mark.asyncio
    async def test_paradox_risk_constraint(self, session, setup_corridor):
        """
        Test paradox_risk validation.
        
        Acceptance Criteria:
        - [ ] paradox_risk validated between 0 and 1
        """
        job, link = await setup_corridor
        
        # Valid paradox_risk
        result = PhysicsResult(
            job_id=job.id,
            link_id=link.id,
            wave_speed=-15.0,
            paradox_risk=0.75,
        )
        session.add(result)
        await session.commit()
        
        assert result.paradox_risk == 0.75

    @pytest.mark.asyncio
    async def test_negative_wave_speed(self, session, setup_corridor):
        """
        Test that wave_speed accepts negative values.
        
        Acceptance Criteria:
        - [ ] wave_speed accepts negative values (upstream shockwave)
        """
        job, link = await setup_corridor
        
        result = PhysicsResult(
            job_id=job.id,
            link_id=link.id,
            wave_speed=-25.5,  # Negative = upstream shockwave
        )
        session.add(result)
        await session.commit()
        
        assert result.wave_speed == -25.5
        assert result.is_critical  # wave_speed < -15

    @pytest.mark.asyncio
    async def test_is_critical_property(self, session, setup_corridor):
        """Test is_critical property."""
        job, link = await setup_corridor
        
        # Critical result
        critical_result = PhysicsResult(
            job_id=job.id,
            link_id=link.id,
            wave_speed=-18.0,
        )
        session.add(critical_result)
        await session.commit()
        
        assert critical_result.is_critical is True

    @pytest.mark.asyncio
    async def test_has_braess_risk_property(self, session, setup_corridor):
        """Test has_braess_risk property."""
        job, link = await setup_corridor
        
        result = PhysicsResult(
            job_id=job.id,
            link_id=link.id,
            wave_speed=-10.0,
            paradox_risk=0.85,
        )
        session.add(result)
        await session.commit()
        
        assert result.has_braess_risk is True

    @pytest.mark.asyncio
    async def test_cascade_delete(self, session, setup_corridor):
        """Test cascade delete from link."""
        job, link = await setup_corridor
        
        result = PhysicsResult(
            job_id=job.id,
            link_id=link.id,
            wave_speed=-15.0,
        )
        session.add(result)
        await session.commit()
        
        result_id = result.id
        
        # Delete the job (should cascade to link and physics result)
        await session.delete(job)
        await session.commit()
        
        # Verify physics result is deleted
        deleted = await session.get(PhysicsResult, result_id)
        assert deleted is None
