"""
AXIOM Urban V2.0 - Thoughts Schemas

Pydantic models for agent reasoning/explainability.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ThoughtItem(BaseModel):
    """A single agent reasoning step."""

    step: int = Field(
        ...,
        ge=0,
        description="Sequential step number",
    )
    stage: str = Field(
        ...,
        description="Stage name: INIT, OSM_FETCH, PHYSICS_BASELINE, etc.",
    )
    thought_text: str = Field(
        ...,
        description="Human-readable description of what happened",
    )
    tool_name: Optional[str] = Field(
        default=None,
        description="Tool that was called (null for INIT/DONE)",
    )
    tool_input: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Parameters passed to the tool",
    )
    tool_output: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Result returned by the tool",
    )
    timestamp: datetime
    execution_time_ms: Optional[int] = Field(
        default=None,
        description="Tool execution duration in milliseconds",
    )


# Backwards compatibility alias
AgentThought = ThoughtItem


class ThoughtsResponse(BaseModel):
    """Response containing agent reasoning timeline."""

    job_id: UUID
    thoughts: List[ThoughtItem] = Field(
        default=[],
        description="Ordered list of agent thoughts",
    )
    total_count: int = Field(
        default=0,
        description="Total number of thoughts",
    )
    total_execution_time_ms: Optional[int] = Field(
        default=None,
        description="Total job execution time",
    )
