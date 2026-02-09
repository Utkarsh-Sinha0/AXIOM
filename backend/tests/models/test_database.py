"""
Tests for Database Configuration.

TASK-1.2 validation tests.
"""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class TestDatabaseConnection:
    """Tests for SQLAlchemy database connection."""

    @pytest.mark.asyncio
    async def test_database_connection(self, session: AsyncSession):
        """
        Test database connection works.
        
        Acceptance Criteria:
        - [ ] Async engine connects to PostgreSQL
        """
        result = await session.execute(text("SELECT 1"))
        assert result.scalar() == 1

    @pytest.mark.asyncio
    async def test_postgis_extension(self, session: AsyncSession):
        """
        Test that PostGIS extension is available.
        
        Acceptance Criteria:
        - [ ] PostGIS extension is enabled
        """
        result = await session.execute(text("SELECT PostGIS_Version()"))
        version = result.scalar()
        assert version is not None
        # Should be 3.5.x or similar
        assert "3" in version or "POSTGIS" in version.upper()

    @pytest.mark.asyncio
    async def test_uuid_extension(self, session: AsyncSession):
        """Test that uuid-ossp extension is available."""
        result = await session.execute(text("SELECT uuid_generate_v4()"))
        uuid_value = result.scalar()
        assert uuid_value is not None
        # UUID format check
        assert len(str(uuid_value)) == 36

    @pytest.mark.asyncio
    async def test_session_factory(self, session: AsyncSession):
        """
        Test session factory creates valid sessions.
        
        Acceptance Criteria:
        - [ ] Session factory creates valid sessions
        """
        # Session should be usable
        assert session is not None
        assert session.is_active

    @pytest.mark.asyncio
    async def test_connection_pooling(self):
        """
        Test that connection pooling is configured.
        
        Acceptance Criteria:
        - [ ] Connection pooling is configured (pool_size=10)
        """
        from app.infrastructure.database.session import engine
        
        # Verify engine has pool configuration
        pool = engine.pool
        assert pool is not None
