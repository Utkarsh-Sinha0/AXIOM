"""
Tests for design alternative and baseline models.
"""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select

from app.infrastructure.database.models import (
    AnalysisJob,
    BaselineScenario,
    DesignAlternative,
    DesignComparison,
)


class TestDesignAlternativesModel:
    """Model tests for baseline and design alternative tables."""

    @pytest.fixture
    async def job(self, session):
        job = AnalysisJob.create(lat=12.9172, lon=77.6412)
        session.add(job)
        await session.commit()
        return job

    @pytest.mark.asyncio
    async def test_create_baseline_scenario(self, session, job):
        baseline = BaselineScenario(
            job_id=job.id,
            avg_los="C",
            avg_delay_sec=35.0,
            throughput_vph=1800,
        )
        session.add(baseline)
        await session.commit()

        assert baseline.id is not None
        assert baseline.avg_los == "C"

    @pytest.mark.asyncio
    async def test_baseline_unique_job(self, session, job):
        baseline1 = BaselineScenario(job_id=job.id)
        session.add(baseline1)
        await session.commit()

        baseline2 = BaselineScenario(job_id=job.id)
        session.add(baseline2)

        with pytest.raises(IntegrityError):
            await session.commit()

    @pytest.mark.asyncio
    async def test_design_alternative_status_constraint(self, session, job):
        valid = DesignAlternative(
            job_id=job.id,
            junction_type="DDI",
            tier="tier1_fast",
            status="pending",
        )
        session.add(valid)
        await session.commit()

        invalid = DesignAlternative(
            job_id=job.id,
            junction_type="DDI",
            tier="invalid_tier",
            status="pending",
        )
        session.add(invalid)

        with pytest.raises(IntegrityError):
            await session.commit()

    @pytest.mark.asyncio
    async def test_design_comparison_relationship(self, session, job):
        design = DesignAlternative(
            job_id=job.id,
            junction_type="DDI",
            tier="tier1_fast",
            status="evaluated",
            composite_score=72.5,
        )
        session.add(design)
        await session.commit()

        comparison = DesignComparison(
            job_id=job.id,
            design_alternative_id=design.id,
            metric_name="avg_delay_sec",
            baseline_value=40.0,
            design_value=28.0,
            delta_pct=-30.0,
            improvement=True,
        )
        session.add(comparison)
        await session.commit()

        refreshed = (await session.execute(
            select(DesignAlternative).where(DesignAlternative.id == design.id)
        )).scalar_one()
        assert len(refreshed.comparisons) == 1
