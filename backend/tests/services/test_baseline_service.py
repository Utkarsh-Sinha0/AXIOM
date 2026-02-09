"""
Tests for BaselineService.
"""

import pytest
from sqlalchemy import select

from app.application.services.baseline_service import BaselineService
from app.infrastructure.database.models import (
    AnalysisJob,
    BaselineScenario,
    Corridor,
    CorridorJunction,
    CorridorLink,
    PhysicsResult,
)


class TestBaselineService:
    """Unit tests for baseline computation and persistence."""

    @pytest.fixture
    async def corridor_setup(self, session):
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

        j1 = CorridorJunction(
            corridor_id=corridor.id,
            location="POINT(77.64 12.91)",
            junction_type="4-way",
        )
        j2 = CorridorJunction(
            corridor_id=corridor.id,
            location="POINT(77.65 12.92)",
            junction_type="4-way",
        )
        session.add_all([j1, j2])
        await session.commit()

        link = CorridorLink(
            corridor_id=corridor.id,
            from_junction=j1.id,
            to_junction=j2.id,
            path="LINESTRING(77.64 12.91, 77.65 12.92)",
            length_m=1500.0,
            capacity_vph=1800,
            free_flow_speed=50,
            current_aadt=24000,
        )
        session.add(link)
        await session.commit()

        physics = PhysicsResult(
            job_id=job.id,
            link_id=link.id,
            wave_speed=-18.0,
            queue_length_m=120.0,
            cascade_time_min=0.5,
            paradox_risk=0.2,
        )
        session.add(physics)
        await session.commit()

        return job, corridor, link

    @pytest.mark.asyncio
    async def test_compute_baseline_persists_results(self, session, corridor_setup):
        job, _, _ = corridor_setup

        service = BaselineService(session)
        result = await service.compute_baseline(job.id)

        assert result["success"] is True
        assert result["baseline"]["junction_count"] == 2
        assert result["baseline"]["link_count"] == 1
        assert result["baseline"]["avg_delay_sec"] is not None

        stored = (await session.execute(
            select(BaselineScenario).where(BaselineScenario.job_id == job.id)
        )).scalar_one()
        assert stored.avg_los is not None
        assert stored.conflict_points == 64

    @pytest.mark.asyncio
    async def test_compute_baseline_overwrites_existing(self, session, corridor_setup):
        job, _, _ = corridor_setup

        service = BaselineService(session)
        first = await service.compute_baseline(job.id)
        assert first["success"] is True

        second = await service.compute_baseline(job.id)
        assert second["success"] is True

        rows = (await session.execute(
            select(BaselineScenario).where(BaselineScenario.job_id == job.id)
        )).scalars().all()
        assert len(rows) == 1
