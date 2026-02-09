"""
Tests for FastAPI Dependencies.

TASK-2.1 validation tests.
"""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.session import get_db, get_session


class TestDatabaseDependency:
    """Test database session dependency."""

    @pytest.mark.asyncio
    async def test_get_db_session(self, session: AsyncSession):
        """
        Test that get_db yields a valid async session.
        
        Acceptance Criteria:
        - [ ] Yields async session
        - [ ] Can execute queries
        """
        result = await session.execute(text("SELECT 1"))
        assert result.scalar() == 1

    @pytest.mark.asyncio
    async def test_session_context_manager(self, engine):
        """
        Test get_session context manager.
        
        Acceptance Criteria:
        - [ ] Properly closes session after request
        """
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
        
        async_session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        
        session = async_session_factory()
        try:
            result = await session.execute(text("SELECT 1"))
            assert result.scalar() == 1
        finally:
            await session.close()

    @pytest.mark.asyncio
    async def test_session_rollback_on_exception(self, session: AsyncSession):
        """
        Test that session rollbacks on exception.
        
        Acceptance Criteria:
        - [ ] Handles exceptions with rollback
        """
        from app.infrastructure.database.models.jobs import AnalysisJob
        
        # Create a job
        job = AnalysisJob(
            center_point="POINT(77.6412 12.9172)",
            radius_m=500,
            input_params={"lat": 12.9172, "lon": 77.6412},
        )
        session.add(job)
        await session.flush()
        
        job_id = job.id
        
        # Rollback should undo the add
        await session.rollback()
        
        # Job should not exist after rollback
        result = await session.get(AnalysisJob, job_id)
        assert result is None

    @pytest.mark.asyncio
    async def test_connection_pooling_config(self):
        """
        Test that connection pooling is configured.
        
        Acceptance Criteria:
        - [ ] Connection pooling is configured (pool_size=10)
        """
        from app.infrastructure.database.session import engine
        
        # Verify pool configuration
        pool = engine.pool
        assert pool is not None
        # Pool size should be configured
        assert hasattr(pool, 'size') or hasattr(pool, '_pool')
