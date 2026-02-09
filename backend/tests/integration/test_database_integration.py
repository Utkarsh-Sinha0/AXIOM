"""
Database Integration Tests
Sprint 6: Testing & Quality Assurance

Test database operations and relationships against the current schema.
"""

import pytest
from uuid import uuid4
from datetime import datetime
from sqlalchemy import select, func

from app.infrastructure.database.models.jobs import AnalysisJob, JobStatus
from app.infrastructure.database.models.documents import Document, DocumentExtraction
from app.infrastructure.database.models.users import User
from app.infrastructure.database.models.corridors import Corridor, CorridorJunction, CorridorLink
from app.infrastructure.database.models.data_trust import DataSource, TrustLevel


class TestDatabaseIntegration:
    """Test database integration with real connections."""

    @pytest.mark.asyncio
    async def test_user_crud_operations(self, session):
        """Test user CRUD operations."""
        user = User(
            id=uuid4(),
            email="test@example.com",
            password_hash="$2b$12$hashed_password",
            full_name="Test User",
            role="analyst",
            is_active=True,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        stmt = select(User).where(User.id == user.id)
        result = await session.execute(stmt)
        retrieved_user = result.scalar_one()
        assert retrieved_user.email == user.email
        assert retrieved_user.full_name == user.full_name
        assert retrieved_user.is_active is True

        retrieved_user.full_name = "Updated User"
        await session.commit()
        await session.refresh(retrieved_user)
        assert retrieved_user.full_name == "Updated User"

        await session.delete(retrieved_user)
        await session.commit()
        result = await session.execute(select(User).where(User.id == user.id))
        assert result.scalar_one_or_none() is None

    @pytest.mark.asyncio
    async def test_analysis_job_crud_operations(self, session):
        """Test analysis job CRUD operations."""
        job = AnalysisJob.create(lat=12.9716, lon=77.5946, radius_m=500)
        session.add(job)
        await session.commit()
        await session.refresh(job)

        stmt = select(AnalysisJob).where(AnalysisJob.id == job.id)
        result = await session.execute(stmt)
        retrieved_job = result.scalar_one()
        assert retrieved_job.status == JobStatus.PENDING.value
        assert retrieved_job.input_params["lat"] == 12.9716

        retrieved_job.start()
        await session.commit()
        assert retrieved_job.status == JobStatus.RUNNING.value

        retrieved_job.complete()
        await session.commit()
        assert retrieved_job.status == JobStatus.COMPLETED.value
        assert retrieved_job.completed_at is not None

    @pytest.mark.asyncio
    async def test_document_and_extraction_crud(self, session):
        """Test document and extraction persistence."""
        document = Document(
            id=uuid4(),
            filename="test.csv",
            content_type="text/csv",
            file_size_bytes=1024,
            storage_path="uploads/test.csv",
            trust_level=TrustLevel.MEDIUM,
            source_type=DataSource.CSV_UPLOAD,
            status="completed",
        )
        session.add(document)
        await session.commit()
        await session.refresh(document)

        extraction = DocumentExtraction(
            document_id=document.id,
            extracted_data={"road_data": [{"road_name": "MG Road"}]},
            overall_confidence=0.85,
            extractor_version="test",
        )
        session.add(extraction)
        await session.commit()

        stmt = select(Document).where(Document.id == document.id)
        result = await session.execute(stmt)
        retrieved_doc = result.scalar_one()
        assert retrieved_doc.filename == "test.csv"
        assert len(retrieved_doc.extractions) == 1

    @pytest.mark.asyncio
    async def test_corridor_relationships(self, session):
        """Test corridor, junction, and link relationships."""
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

        await session.refresh(corridor)
        assert len(corridor.junctions) == 2
        assert len(corridor.links) == 1

    @pytest.mark.asyncio
    async def test_complex_query_operations(self, session):
        """Test query operations against AnalysisJob."""
        jobs = [
            AnalysisJob.create(lat=12.97, lon=77.59),
            AnalysisJob.create(lat=12.98, lon=77.58),
            AnalysisJob.create(lat=12.99, lon=77.57),
        ]
        for job in jobs:
            session.add(job)
        await session.commit()

        jobs[0].start()
        jobs[1].complete()
        await session.commit()

        stmt = select(AnalysisJob).where(AnalysisJob.status == JobStatus.COMPLETED.value)
        result = await session.execute(stmt)
        completed_jobs = result.scalars().all()
        assert len(completed_jobs) == 1

        stmt = select(AnalysisJob).order_by(AnalysisJob.created_at.desc())
        result = await session.execute(stmt)
        ordered_jobs = result.scalars().all()
        assert len(ordered_jobs) == 3

        stmt = select(AnalysisJob.status, func.count(AnalysisJob.id)).group_by(AnalysisJob.status)
        result = await session.execute(stmt)
        status_counts = {status: count for status, count in result.all()}
        assert status_counts[JobStatus.PENDING.value] >= 1

    @pytest.mark.asyncio
    async def test_transaction_rollback(self, session):
        """Test transaction rollback on error."""
        initial_count = (await session.execute(select(func.count(AnalysisJob.id)))).scalar()

        try:
            async with session.begin():
                job = AnalysisJob.create(lat=12.97, lon=77.59)
                session.add(job)
                raise Exception("Intentional error for rollback test")
        except Exception:
            pass

        final_count = (await session.execute(select(func.count(AnalysisJob.id)))).scalar()
        assert final_count == initial_count

    @pytest.mark.asyncio
    async def test_cascade_delete_operations(self, session):
        """Test cascade delete from AnalysisJob to Corridor."""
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

        corridor_id = corridor.id
        await session.delete(job)
        await session.commit()

        result = await session.execute(select(Corridor).where(Corridor.id == corridor_id))
        assert result.scalar_one_or_none() is None
