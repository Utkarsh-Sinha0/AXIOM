"""
AXIOM Urban V2.0 - Thought Logger

Logs agent reasoning steps to database and publishes to Redis for WebSocket.
"""

import logging
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.stages import Stage
from app.infrastructure.database.models.reports import AgentThought
from app.infrastructure.cache.redis import CacheService

logger = logging.getLogger(__name__)


class ThoughtLogger:
    """
    Logs agent thoughts for explainability and real-time updates.
    
    Each thought is:
    1. Persisted to the database for auditability
    2. Published to Redis for WebSocket streaming to clients
    
    Usage:
        logger = ThoughtLogger(session, cache)
        await logger.log(
            job_id=job.id,
            step_number=1,
            stage=Stage.OSM_FETCH,
            thought_text="Fetching road network...",
            tool_name="fetch_osm_topology",
            tool_input={"lat": 12.9, "lon": 77.6},
            tool_output={"node_count": 45},
            execution_time_ms=14000
        )
    """
    
    def __init__(
        self,
        session: AsyncSession,
        cache: CacheService,
    ):
        self.session = session
        self.cache = cache
        self._step_counter: dict[uuid.UUID, int] = {}
    
    def _get_next_step(self, job_id: uuid.UUID) -> int:
        """Get next step number for a job."""
        if job_id not in self._step_counter:
            self._step_counter[job_id] = 0
        else:
            self._step_counter[job_id] += 1
        return self._step_counter[job_id]
    
    async def log(
        self,
        job_id: uuid.UUID,
        stage: Stage,
        thought_text: str,
        step_number: Optional[int] = None,
        tool_name: Optional[str] = None,
        tool_input: Optional[dict[str, Any]] = None,
        tool_output: Optional[dict[str, Any]] = None,
        execution_time_ms: Optional[int] = None,
        parent_thought_id: Optional[int] = None,
    ) -> AgentThought:
        """
        Log an agent thought.
        
        Args:
            job_id: Analysis job UUID
            stage: Current pipeline stage
            thought_text: Human-readable thought description
            step_number: Step number (auto-incremented if not provided)
            tool_name: Name of tool being called (if any)
            tool_input: Tool input arguments (if any)
            tool_output: Tool output result (if any)
            execution_time_ms: Tool execution time (if any)
            parent_thought_id: Parent thought for nested operations
        
        Returns:
            Created AgentThought record
        """
        # Get step number
        if step_number is None:
            step_number = self._get_next_step(job_id)
        
        # Create thought record
        thought = AgentThought(
            job_id=job_id,
            step_number=step_number,
            stage=stage.name,
            thought_text=thought_text,
            tool_name=tool_name,
            tool_input=tool_input,
            tool_output=tool_output,
            timestamp=datetime.now(),
            execution_time_ms=execution_time_ms,
            parent_thought_id=parent_thought_id,
        )
        
        self.session.add(thought)
        await self.session.flush()  # Get the ID
        
        logger.info(
            f"Logged thought: {thought_text[:50]}...",
            extra={
                "job_id": str(job_id),
                "step": step_number,
                "stage": stage.name,
                "tool": tool_name,
            },
        )
        
        # Publish to Redis for WebSocket
        await self._publish_thought(thought, stage)
        
        return thought
    
    async def _publish_thought(
        self,
        thought: AgentThought,
        stage: Stage,
    ) -> None:
        """Publish thought to Redis for WebSocket streaming."""
        channel = f"ws:job:{thought.job_id}"
        summary = self._build_thinking_summary(thought, stage)
        
        message = {
            "type": "thought",
            "job_id": str(thought.job_id),
            "step": thought.step_number,
            "stage": stage.name,
            "stage_display": stage.display_name,
            "progress_percent": Stage.progress_percent(stage),
            "text": thought.thought_text,
            "tool_name": thought.tool_name,
            "execution_time_ms": thought.execution_time_ms,
            "timestamp": thought.timestamp.isoformat(),
            "summary": summary,
        }
        
        try:
            await self.cache.publish(channel, message)
        except Exception as e:
            # Don't fail the agent if Redis publish fails
            logger.warning(f"Failed to publish thought to Redis: {e}")

    def _build_thinking_summary(
        self,
        thought: AgentThought,
        stage: Stage,
    ) -> dict[str, str]:
        """
        Build a safe, structured summary for UI display.
        
        Avoids exposing raw chain-of-thought; uses tool inputs/outputs
        to generate a concise, explainable snapshot.
        """
        tool_input = thought.tool_input or {}
        tool_output = thought.tool_output or {}
        evidence = ""
        decision = ""
        output = ""
        confidence = "Medium"

        if thought.tool_name == "fetch_osm_topology":
            radius = tool_input.get("radius_m")
            nodes = tool_output.get("node_count")
            edges = tool_output.get("edge_count")
            junctions = tool_output.get("junction_count")
            signals = tool_output.get("signal_count")
            evidence = f"Radius {radius}m, signals {signals}" if radius else "OSM network query"
            output = f"{nodes} nodes, {edges} edges, {junctions} junctions"
            decision = "Proceed to physics baseline"
            confidence = "High" if nodes else "Low"

        elif thought.tool_name == "calculate_lwr_shockwaves":
            total = tool_output.get("total_links_analyzed")
            critical = tool_output.get("critical_count")
            evidence = f"Analyzed {total} links" if total else "LWR baseline run"
            output = f"{critical} critical bottlenecks"
            decision = "Flagged bottlenecks for risk checks"
            confidence = "High" if total else "Medium"

        elif thought.tool_name == "detect_braess_paradox":
            risk = tool_output.get("paradox_risk")
            rec = tool_output.get("recommendation", "CAUTION")
            delta = tool_output.get("system_cost_delta_pct")
            evidence = f"Paradox risk {risk:.0%}" if isinstance(risk, (int, float)) else "Paradox risk evaluated"
            output = f"System cost delta {delta:+.1f}%" if isinstance(delta, (int, float)) else "Cost delta evaluated"
            decision = f"Recommendation: {rec}"
            confidence = "Medium"

        elif thought.tool_name == "generate_geometry_svg":
            count = tool_output.get("svg_count")
            design = tool_output.get("design_type", "Geometry")
            evidence = "Geometry generation constraints applied"
            output = f"{count} {design} designs" if count else f"{design} design set"
            decision = "Prepare compliance checks"
            confidence = "Medium"

        elif thought.tool_name == "verify_irc_compliance":
            score = tool_output.get("compliance_score")
            violations = tool_output.get("violation_count")
            evidence = f"Score {score}/100, {violations} violations" if score is not None else "Compliance checks run"
            output = "IRC verification complete"
            decision = "Include compliance gaps in report" if (score is not None and score < 75) else "Mark compliant areas"
            confidence = "High" if score is not None else "Medium"

        elif thought.tool_name == "generate_report":
            output = "Report compiled and stored"
            decision = "Publish report artifacts"
            evidence = "All prior stages completed"
            confidence = "High"

        elif stage == Stage.INIT:
            evidence = "Input parameters validated"
            output = "Initialization complete"
            decision = "Begin network fetch"
            confidence = "High"

        elif stage == Stage.DONE:
            evidence = "All stages completed"
            output = "Analysis complete"
            decision = "Ready for review"
            confidence = "High"

        else:
            output = thought.thought_text or "Stage update"
            decision = "Continue pipeline"
            evidence = stage.description or "Pipeline stage"
            confidence = "Medium"

        return {
            "stage": stage.display_name,
            "evidence": evidence,
            "decision": decision,
            "output": output,
            "confidence": confidence,
        }
    
    async def log_init(
        self,
        job_id: uuid.UUID,
        lat: float,
        lon: float,
        radius_m: int,
    ) -> AgentThought:
        """Log initialization thought."""
        return await self.log(
            job_id=job_id,
            stage=Stage.INIT,
            thought_text=(
                f"Starting analysis for location ({lat:.4f}, {lon:.4f}) "
                f"with {radius_m}m radius. Preparing to fetch road network data."
            ),
        )
    
    async def log_stage_start(
        self,
        job_id: uuid.UUID,
        stage: Stage,
    ) -> AgentThought:
        """Log stage start."""
        return await self.log(
            job_id=job_id,
            stage=stage,
            thought_text=f"Starting {stage.display_name}: {stage.description}",
        )
    
    async def log_tool_call(
        self,
        job_id: uuid.UUID,
        stage: Stage,
        tool_name: str,
        tool_input: dict[str, Any],
        thought_text: Optional[str] = None,
    ) -> AgentThought:
        """Log tool invocation."""
        if thought_text is None:
            thought_text = f"Calling {tool_name} with parameters"
        
        return await self.log(
            job_id=job_id,
            stage=stage,
            thought_text=thought_text,
            tool_name=tool_name,
            tool_input=tool_input,
        )
    
    async def log_tool_result(
        self,
        job_id: uuid.UUID,
        stage: Stage,
        tool_name: str,
        tool_output: dict[str, Any],
        execution_time_ms: int,
        thought_text: Optional[str] = None,
    ) -> AgentThought:
        """Log tool result."""
        if thought_text is None:
            # Generate summary based on tool output
            thought_text = self._summarize_tool_output(tool_name, tool_output)
        
        return await self.log(
            job_id=job_id,
            stage=stage,
            thought_text=thought_text,
            tool_name=tool_name,
            tool_output=tool_output,
            execution_time_ms=execution_time_ms,
        )
    
    def _summarize_tool_output(
        self,
        tool_name: str,
        output: dict[str, Any],
    ) -> str:
        """Generate human-readable summary of tool output."""
        
        if tool_name == "fetch_osm_topology":
            nodes = output.get("node_count", 0)
            edges = output.get("edge_count", 0)
            junctions = output.get("junction_count", 0)
            signals = output.get("signal_count", 0)
            cached = output.get("cached", False)
            
            cache_note = " (from cache)" if cached else ""
            return (
                f"Fetched road network{cache_note}: "
                f"{nodes} nodes, {edges} edges, {junctions} junctions, "
                f"{signals} traffic signals"
            )
        
        elif tool_name == "calculate_lwr_shockwaves":
            total = output.get("total_links_analyzed", 0)
            critical = output.get("critical_count", 0)
            return (
                f"LWR analysis complete: analyzed {total} links, "
                f"identified {critical} critical bottlenecks"
            )
        
        elif tool_name == "detect_braess_paradox":
            risk = output.get("paradox_risk", 0)
            rec = output.get("recommendation", "UNKNOWN")
            delta = output.get("system_cost_delta_pct", 0)
            return (
                f"Braess paradox analysis: {risk:.0%} risk, "
                f"system cost delta {delta:+.1f}%, recommendation: {rec}"
            )
        
        elif tool_name == "generate_geometry_svg":
            count = output.get("svg_count", 0)
            design = output.get("design_type", "")
            return f"Generated {count} {design} geometry designs"
        
        elif tool_name == "verify_irc_compliance":
            score = output.get("compliance_score", 0)
            violations = output.get("violation_count", 0)
            return f"Compliance score: {score}/100 with {violations} violations"
        
        return f"Tool {tool_name} completed"
    
    async def log_error(
        self,
        job_id: uuid.UUID,
        stage: Stage,
        error: str,
        tool_name: Optional[str] = None,
    ) -> AgentThought:
        """Log error thought."""
        return await self.log(
            job_id=job_id,
            stage=Stage.FAILED,
            thought_text=f"Error in {stage.display_name}: {error}",
            tool_name=tool_name,
        )
    
    async def log_done(
        self,
        job_id: uuid.UUID,
        summary: str,
    ) -> AgentThought:
        """Log completion thought."""
        return await self.log(
            job_id=job_id,
            stage=Stage.DONE,
            thought_text=summary,
        )
    
    async def publish_status_update(
        self,
        job_id: uuid.UUID,
        status: str,
        stage: Stage,
        message: str,
    ) -> None:
        """Publish a status update to WebSocket (without database record)."""
        channel = f"ws:job:{job_id}"
        
        message_data = {
            "type": "status",
            "job_id": str(job_id),
            "status": status,
            "stage": stage.name,
            "stage_display": stage.display_name,
            "progress_percent": Stage.progress_percent(stage),
            "message": message,
            "timestamp": datetime.now().isoformat(),
        }
        
        try:
            await self.cache.publish(channel, message_data)
        except Exception as e:
            logger.warning(f"Failed to publish status update: {e}")
    
    def reset_step_counter(self, job_id: uuid.UUID) -> None:
        """Reset step counter for a job."""
        self._step_counter.pop(job_id, None)
