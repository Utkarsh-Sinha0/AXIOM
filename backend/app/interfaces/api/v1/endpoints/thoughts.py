"""
AXIOM Urban V2.0 - Thoughts Endpoints

TASK-2.5: Retrieve agent reasoning steps for explainability.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.logging import get_logger

from app.infrastructure.database.session import get_db
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.reports import AgentThought
from app.application.schemas.thoughts import ThoughtsResponse, ThoughtItem

router = APIRouter()


@router.get("/{job_id}", response_model=ThoughtsResponse)
async def get_thoughts(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Get the agent's execution timeline for a job.
    
    Returns all thoughts/reasoning steps logged during analysis,
    including tool calls, inputs, outputs, and timing information.
    
    This endpoint supports the explainability requirement by making
    agent reasoning transparent and auditable.
    
    Args:
        job_id: UUID of the analysis job
        db: Database session
    
    Returns:
        Ordered list of agent thoughts
    """
    # Verify job exists
    job = await db.get(AnalysisJob, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job not found: {job_id}",
        )
    
    # Query thoughts ordered by step_number
    result = await db.execute(
        select(AgentThought)
        .where(AgentThought.job_id == job_id)
        .order_by(AgentThought.step_number.asc())
    )
    thoughts = result.scalars().all()
    
    # Format response
    thought_items = [
        ThoughtItem(
            step=thought.step_number,
            stage=thought.stage,
            thought_text=thought.thought_text,
            tool_name=thought.tool_name,
            tool_input=thought.tool_input,
            tool_output=thought.tool_output,
            execution_time_ms=thought.execution_time_ms,
            timestamp=thought.timestamp,
        )
        for thought in thoughts
    ]
    
    return ThoughtsResponse(
        job_id=job_id,
        thoughts=thought_items,
        total_count=len(thought_items),
    )
