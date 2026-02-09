"""
Tests for Agent Thoughts Model.

TASK-1.6 validation tests.
"""

import pytest
from sqlalchemy import select

from app.infrastructure.database.models import AnalysisJob, AgentThought


class TestAgentThoughtModel:
    """Tests for AgentThought model."""

    @pytest.fixture
    async def job(self, session):
        """Create a job for thought tests."""
        job = AnalysisJob.create(lat=12.9172, lon=77.6412)
        session.add(job)
        await session.commit()
        return job

    @pytest.mark.asyncio
    async def test_create_thought(self, session, job):
        """Test creating an agent thought."""
        thought = AgentThought(
            job_id=job.id,
            step_number=0,
            stage="INIT",
            thought_text="Starting analysis...",
        )
        session.add(thought)
        await session.commit()
        
        assert thought.id is not None
        assert thought.step_number == 0

    @pytest.mark.asyncio
    async def test_agent_thoughts_ordering(self, session, job):
        """
        Test that thoughts can be ordered by step_number.
        
        Acceptance Criteria:
        - [ ] Thoughts can be ordered by step_number
        """
        for i in range(5):
            thought = AgentThought(
                job_id=job.id,
                step_number=i,
                stage="PHYSICS_BASELINE",
                thought_text=f"Step {i}",
            )
            session.add(thought)
        await session.commit()
        
        thoughts = await session.execute(
            select(AgentThought)
            .where(AgentThought.job_id == job.id)
            .order_by(AgentThought.step_number)
        )
        steps = [t.step_number for t in thoughts.scalars()]
        assert steps == [0, 1, 2, 3, 4]

    @pytest.mark.asyncio
    async def test_thought_with_tool_execution(self, session, job):
        """
        Test thought with tool input/output.
        
        Acceptance Criteria:
        - [ ] tool_input and tool_output store valid JSONB
        """
        thought = AgentThought(
            job_id=job.id,
            step_number=1,
            stage="OSM_FETCH",
            thought_text="Fetching road network from OSM",
            tool_name="fetch_osm_topology",
            tool_input={"lat": 12.9172, "lon": 77.6412, "radius_m": 500},
            tool_output={"node_count": 45, "edge_count": 78},
            execution_time_ms=14000,
        )
        session.add(thought)
        await session.commit()
        
        await session.refresh(thought)
        
        assert thought.tool_input["lat"] == 12.9172
        assert thought.tool_output["node_count"] == 45
        assert thought.execution_time_ms == 14000

    @pytest.mark.asyncio
    async def test_timestamp_default(self, session, job):
        """
        Test that timestamp defaults to current time.
        
        Acceptance Criteria:
        - [ ] timestamp defaults to current time
        """
        thought = AgentThought(
            job_id=job.id,
            step_number=0,
            stage="INIT",
            thought_text="Starting...",
        )
        session.add(thought)
        await session.commit()
        
        assert thought.timestamp is not None

    @pytest.mark.asyncio
    async def test_execution_time_nullable(self, session, job):
        """
        Test that execution_time_ms is nullable.
        
        Acceptance Criteria:
        - [ ] execution_time_ms is nullable (null for INIT/DONE)
        """
        # INIT stage - no tool execution
        init_thought = AgentThought(
            job_id=job.id,
            step_number=0,
            stage="INIT",
            thought_text="Starting analysis",
            execution_time_ms=None,  # Nullable for INIT
        )
        
        # DONE stage - no tool execution
        done_thought = AgentThought(
            job_id=job.id,
            step_number=10,
            stage="DONE",
            thought_text="Analysis complete",
            execution_time_ms=None,  # Nullable for DONE
        )
        
        session.add_all([init_thought, done_thought])
        await session.commit()
        
        assert init_thought.execution_time_ms is None
        assert done_thought.execution_time_ms is None

    @pytest.mark.asyncio
    async def test_cascade_delete(self, session, job):
        """Test cascade delete from job."""
        thought = AgentThought(
            job_id=job.id,
            step_number=0,
            stage="INIT",
            thought_text="Test",
        )
        session.add(thought)
        await session.commit()
        
        thought_id = thought.id
        
        # Delete job
        await session.delete(job)
        await session.commit()
        
        # Verify thought is deleted
        result = await session.execute(
            select(AgentThought).where(AgentThought.id == thought_id)
        )
        assert result.scalar_one_or_none() is None

    @pytest.mark.asyncio
    async def test_job_thoughts_relationship(self, session, job):
        """Test job.thoughts relationship."""
        for i in range(3):
            thought = AgentThought(
                job_id=job.id,
                step_number=i,
                stage="TEST",
                thought_text=f"Thought {i}",
            )
            session.add(thought)
        await session.commit()
        
        await session.refresh(job)
        assert len(job.thoughts) == 3
        # Should be ordered by step_number
        assert job.thoughts[0].step_number == 0
        assert job.thoughts[2].step_number == 2
