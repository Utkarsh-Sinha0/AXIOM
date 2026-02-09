"""
AXIOM Urban V2.0 - Agent Orchestrator

Main agent state machine that orchestrates the analysis pipeline
using Gemini 2.0 function calling.
"""

import logging
import os
import time
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.gemini_client import GeminiClient, GeminiResponse
from app.agent.stages import Stage
from app.agent.thought_logger import ThoughtLogger
from app.agent.tool_router import ToolRouter
from app.agent.tool_schemas import get_all_tool_schemas
from app.application.services.rag import RAGContextBuilder
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.design_alternatives import DesignAlternative
from app.infrastructure.cache.redis import CacheService

logger = logging.getLogger(__name__)

# System instruction for the agent
SYSTEM_INSTRUCTION = """You are AXIOM Urban, an AI-powered traffic corridor analyst.

Your task is to analyze a road corridor and provide actionable, engineering-grounded recommendations.

KEY TRUTHFULNESS AND SOURCE RULES:
- Every design must be labeled with one support level: SUMO_MUTABLE, PARAMETRIC_APPROX, or SVG_ONLY.
- Do not claim microsimulation-backed performance metrics for PARAMETRIC_APPROX or SVG_ONLY designs.
- Always state the driving side used (left-hand traffic vs right-hand traffic).
- TAG EVERY NUMERICAL CLAIM with its source using these labels:
  * [User Provided] - Data explicitly entered by the user (ALWAYS takes priority).
  * [SUMO Simulation] - Results from SUMO microsimulation runs.
  * [LWR Physics] - Values from LWR shockwave / queue model calculations.
  * [OSM Data] - Attributes fetched from OpenStreetMap (road geometry, lanes, signals).
  * [Mapbox API] - Speed samples, POI density, road attributes from Mapbox APIs.
  * [IRC Standard] - Values from IRC:106, IRC:119, or other Indian Roads Congress codes.
  * [AASHTO/HCM] - Values from AASHTO Green Book or Highway Capacity Manual.
  * [RAG Retrieved] - Facts retrieved from the RAG knowledge base (cite source + page).
  * [Computed] - Values derived by AXIOM from other tagged inputs.
- NEVER fabricate numbers. If data is unavailable, state "Not available" explicitly.
- User-entered data is the PRIMARY source and must never be overridden by auto-detected values.
  When user data conflicts with auto-detected data, use the user value and note the discrepancy.
- Gemini-derived insights (recommendations, comparisons, narratives) must be labeled as
  "AI-Assisted Analysis" in the report.

You have access to the following tools:
1. fetch_osm_topology - Fetch road network from OpenStreetMap
2. calculate_lwr_shockwaves - Run LWR physics model for traffic flow analysis (may also run baseline SUMO scenarios)
3. detect_braess_paradox - Check for Braess's paradox in proposed improvements
4. generate_geometry_svg - Create junction redesign visualizations (driving-side aware)
5. verify_irc_compliance - Verify designs against Indian Roads Congress standards (India only; informational elsewhere)

Agentic flow (when enabled):
1. Establish baseline using compute_baseline.
2. Evaluate design batch for cataloged junction families (Tier 1 fast screen with corridor-aware inputs).
3. Select top candidates for SUMO detailed evaluation when support_level == SUMO_MUTABLE.
4. Compare candidates against baseline.
5. Generate trial plan for the recommended design.

Important rules:
- Always call tools with the correct job_id.
- If Braess paradox risk > 0.7, prioritize demand management / signal optimization over capacity increase.
- Focus on critical links (wave_speed < -15 km/hr) and high-risk junctions (schools/hospitals nearby).
- In the final report, include a "Data Sources and Provenance" section listing every source used.

After completing all stages, provide a concise summary with assumptions and limitations.
"""


def _system_instruction_for_jurisdiction(*, country: str, traffic_side: str) -> str:
    c = (country or "").strip() or "Global"
    side = (traffic_side or "").strip().lower()
    side = side if side in {"left", "right"} else ("left" if c.lower() == "india" else "right")
    side_label = "LHT" if side == "left" else "RHT"

    if c.lower() == "india":
        compliance_note = "Use India context: IRC standards and Indian driving conventions."
    else:
        compliance_note = (
            "Use international context (AASHTO/MUTCD/DMRB where relevant). "
            "Compliance output is informational unless explicitly tied to a jurisdictional code."
        )

    return (
        f"Jurisdiction: {c}. Driving side: {side_label}.\n"
        f"{compliance_note}\n"
        "Always keep claims aligned with support levels."
    )


class Orchestrator:
    """
    Agent orchestrator that executes the analysis pipeline.

    The orchestrator:
    1. Manages the stage-by-stage execution
    2. Uses Gemini for intelligent tool selection
    3. Routes function calls to tool implementations
    4. Logs all thoughts for explainability
    5. Updates job status throughout

    Usage:
        orchestrator = Orchestrator(session, cache, gemini, physics_client)
        await orchestrator.run(job_id)
    """

    def __init__(
        self,
        session: AsyncSession,
        cache: CacheService,
        gemini_client: Optional[GeminiClient] = None,
        tool_router: Optional[ToolRouter] = None,
    ):
        self.session = session
        self.cache = cache
        self.gemini = gemini_client or GeminiClient()
        self.router = tool_router or ToolRouter(session, cache)
        self.thought_logger = ThoughtLogger(session, cache)
        self.rag_context_builder = RAGContextBuilder()

        self._current_stage: Stage = Stage.INIT
        self._braess_high_risk: bool = False
        self._sumo_design_ids: list[int] = []
        self._recommended_design_id: Optional[int] = None

    async def run(self, job_id: uuid.UUID) -> bool:
        """
        Run the analysis pipeline for a job.

        Args:
            job_id: Analysis job UUID

        Returns:
            True if completed successfully, False if failed
        """
        start_time = time.monotonic()

        logger.info(f"Starting orchestrator for job {job_id}")

        try:
            # Load job
            job = await self._get_job(job_id)
            if not job:
                logger.error(f"Job not found: {job_id}")
                return False

            # Update job status to running
            await self._update_job_status(job, "running")

            # Log initialization
            params = job.input_params or {}
            await self.thought_logger.log_init(
                job_id=job_id,
                lat=params.get("lat", 0),
                lon=params.get("lon", 0),
                radius_m=params.get("radius_m", 2500),
            )

            # Execute pipeline stages
            if self._agentic_mode_enabled():
                try:
                    return await self._run_agentic(job)
                except Exception as exc:
                    allow_fallback = os.getenv("AXIOM_ALLOW_DETERMINISTIC_PIPELINE", "0") == "1"
                    if not allow_fallback:
                        logger.exception(
                            "Agentic mode failed and deterministic fallback is disabled",
                            extra={"job_id": str(job_id), "error": str(exc)},
                        )
                        await self._handle_failure(job, f"Agentic mode failed: {exc}")
                        return False

                    logger.warning(
                        "Agentic mode failed, falling back to deterministic pipeline",
                        extra={"job_id": str(job_id), "error": str(exc)},
                    )

            self._current_stage = Stage.VALIDATION

            while not Stage.is_terminal(self._current_stage):
                success = await self._execute_stage(job_id, job)

                if not success:
                    # Stage failed
                    await self._handle_failure(job, f"Stage {self._current_stage.name} failed")
                    return False

                # Move to next stage
                next_stage = Stage.next_stage(self._current_stage)
                if next_stage:
                    self._current_stage = next_stage
                else:
                    break

            # Complete the job
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            await self._complete_job(job, elapsed_ms)

            logger.info(
                f"Orchestrator completed for job {job_id}",
                extra={"elapsed_ms": elapsed_ms},
            )

            return True

        except Exception as e:
            logger.exception(f"Orchestrator failed for job {job_id}: {e}")

            # Try to mark job as failed
            try:
                job = await self._get_job(job_id)
                if job:
                    await self._handle_failure(job, str(e))
            except Exception:
                pass

            return False

    def _agentic_mode_enabled(self) -> bool:
        return os.getenv("AXIOM_AGENTIC_MODE", "0") == "1"

    async def _run_agentic(self, job: AnalysisJob) -> bool:
        job_id = job.id
        params = job.input_params or {}
        country = str(params.get("country") or "").strip() or "Global"
        traffic_side = str(params.get("traffic_side") or "").strip().lower()
        corridor_context = {
            "road_type": params.get("road_type", "urban"),
            "urban_rural": params.get("urban_rural", "urban"),
            "country": country,
            "traffic_side": traffic_side if traffic_side in {"left", "right"} else "auto",
        }
        rag_context = self.rag_context_builder.build_context_for_design(
            design_type="junction design",
            corridor_context=corridor_context,
            top_k=5,
            multi_agent=True,
        )
        jurisdiction_instruction = _system_instruction_for_jurisdiction(country=country, traffic_side=traffic_side)
        system_instruction = f"{SYSTEM_INSTRUCTION}\n\n{jurisdiction_instruction}\n\n{rag_context}"

        called_tools: set[str] = set()

        async def tool_executor(name: str, args: dict[str, Any]) -> dict[str, Any]:
            called_tools.add(name)
            stage = self._stage_from_tool_name(name)
            await self.thought_logger.log_tool_call(
                job_id=job_id,
                stage=stage,
                tool_name=name,
                tool_input=args,
            )
            result = await self.router.execute(name, args)
            if not result.success:
                await self.thought_logger.log_error(
                    job_id=job_id,
                    stage=stage,
                    error=result.error or "Tool execution failed",
                    tool_name=name,
                )
                raise RuntimeError(result.error or "Tool execution failed")
            await self.thought_logger.log_tool_result(
                job_id=job_id,
                stage=stage,
                tool_name=name,
                tool_output=result.result,
                execution_time_ms=result.execution_time_ms,
            )
            return result.result

        responses = await self.gemini.generate_with_function_loop(
            system_instruction=system_instruction,
            initial_message=f"Analyze job {job_id} using agentic flow.",
            tools=get_all_tool_schemas(),
            tool_executor=tool_executor,
            max_iterations=20,
        )

        # --- LLM token usage tracking ---
        total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        for response in responses:
            usage = response.usage or {}
            total_usage["prompt_tokens"] += int(usage.get("prompt_tokens", 0))
            total_usage["completion_tokens"] += int(usage.get("completion_tokens", 0))
            total_usage["total_tokens"] += int(usage.get("total_tokens", 0))
        job.llm_usage = total_usage
        await self.session.commit()

        # --- Enforce required tools that Gemini may have skipped ---
        async def enforce_tool(tool_name: str) -> None:
            stage = self._stage_from_tool_name(tool_name)
            tool_input = await self._build_tool_input(stage, job)
            await self.thought_logger.log(
                job_id=job_id,
                stage=stage,
                thought_text=f"Enforcing required tool execution: {tool_name}.",
            )
            await self.thought_logger.log_tool_call(
                job_id=job_id,
                stage=stage,
                tool_name=tool_name,
                tool_input=tool_input,
            )
            enforce_start = time.monotonic()
            result = await self.router.execute(tool_name, tool_input)
            execution_time_ms = int((time.monotonic() - enforce_start) * 1000)
            if not result.success:
                await self.thought_logger.log_error(
                    job_id=job_id,
                    stage=stage,
                    error=result.error or "Tool execution failed",
                    tool_name=tool_name,
                )
                raise RuntimeError(result.error or "Tool execution failed")
            await self.thought_logger.log_tool_result(
                job_id=job_id,
                stage=stage,
                tool_name=tool_name,
                tool_output=result.result,
                execution_time_ms=execution_time_ms,
            )

        required_tools = [
            Stage.COMPLIANCE.tool_name,
            Stage.REPORT.tool_name,
        ]
        for tool_name in required_tools:
            if tool_name and tool_name not in called_tools:
                await enforce_tool(tool_name)

        if responses:
            for idx, response in enumerate(responses):
                if response.text and idx < len(responses) - 1:
                    await self.thought_logger.log(
                        job_id=job_id,
                        stage=Stage.REPORT,
                        thought_text=response.text,
                    )

        if responses and responses[-1].text:
            await self.thought_logger.log_done(job_id, responses[-1].text)

        await self._complete_job(job, 0)
        return True

    def _stage_from_tool_name(self, tool_name: str) -> Stage:
        for stage in Stage:
            if stage.tool_name == tool_name:
                return stage
        return Stage.DESIGN_EXPLORATION

    async def _execute_stage(
        self,
        job_id: uuid.UUID,
        job: AnalysisJob,
    ) -> bool:
        """Execute a single stage of the pipeline."""
        stage = self._current_stage

        logger.info(f"Executing stage {stage.name} for job {job_id}")

        # Log stage start
        await self.thought_logger.log_stage_start(job_id, stage)

        # Get tool name for this stage
        tool_name = stage.tool_name

        if tool_name is None:
            # No tool for this stage (shouldn't happen for middle stages)
            return True

        # Build tool input based on stage
        tool_input = await self._build_tool_input(stage, job)

        # Log tool call
        await self.thought_logger.log_tool_call(
            job_id=job_id,
            stage=stage,
            tool_name=tool_name,
            tool_input=tool_input,
        )

        # Execute tool
        stage_start = time.monotonic()
        result = await self.router.execute(tool_name, tool_input)
        execution_time_ms = int((time.monotonic() - stage_start) * 1000)

        if not result.success:
            await self.thought_logger.log_error(
                job_id=job_id,
                stage=stage,
                error=result.error or "Unknown error",
                tool_name=tool_name,
            )
            return False

        # Log tool result
        await self.thought_logger.log_tool_result(
            job_id=job_id,
            stage=stage,
            tool_name=tool_name,
            tool_output=result.result,
            execution_time_ms=execution_time_ms,
        )

        # Handle stage-specific logic
        await self._handle_stage_result(stage, result.result, job_id)

        return True

    async def _build_tool_input(
        self,
        stage: Stage,
        job: AnalysisJob,
    ) -> dict[str, Any]:
        """Build tool input for a stage."""
        job_id = str(job.id)
        params = job.input_params or {}

        if stage == Stage.VALIDATION:
            return {"job_id": job_id}

        elif stage == Stage.OSM_FETCH:
            return {
                "job_id": job_id,
                "lat": params.get("lat"),
                "lon": params.get("lon"),
                "radius_m": params.get("radius_m", 2500),
            }

        elif stage == Stage.PHYSICS_BASELINE:
            return {"job_id": job_id}

        elif stage == Stage.BASELINE:
            return {"job_id": job_id}

        elif stage == Stage.DESIGN_EXPLORATION:
            # Robust param handling with expanded type list
            junction_types = params.get("junction_types")
            if isinstance(junction_types, dict):
                junction_types = list(junction_types.keys())
            elif not isinstance(junction_types, list):
                junction_types = None
            if not junction_types:
                # Default to the jurisdiction-filtered design catalog so the system is data-driven.
                try:
                    from app.application.services.design_catalog import get_design_catalog

                    country = str(params.get("country") or "").strip()
                    traffic_side = str(params.get("traffic_side") or "").strip().lower()
                    if traffic_side not in {"left", "right"}:
                        traffic_side = "left" if country.lower() == "india" else "right"
                    catalog = get_design_catalog().list_designs(
                        country=country or "Global",
                        traffic_side=traffic_side,
                        include_references=False,
                    )
                    junction_types = [
                        str(d.get("design_family_id"))
                        for d in (catalog.get("designs") or [])
                        if isinstance(d, dict) and d.get("design_family_id")
                    ]
                except Exception:
                    junction_types = None

            if not junction_types:
                # Legacy fallback (kept for backward compatibility).
                junction_types = [
                    "signalized",
                    "roundabout",
                    "turbo_roundabout",
                    "ddi",
                    "spui",
                    "cfi",
                    "mut",
                    "cross",
                    "t",
                    "staggered",
                    "flyover",
                    "cloverleaf",
                    "rcut",
                    "jughandle",
                    "bowtie",
                    "echelon",
                    "trumpet",
                    "grade_separated",
                ]
            tier = params.get("design_exploration_tier") or params.get("tier") or 1
            return {
                "job_id": job_id,
                "junction_types": junction_types,
                "tier": int(tier),
            }

        elif stage == Stage.SUMO_DETAILED:
            sumo_designs = await self._get_top_designs(job.id, params)
            if sumo_designs:
                self._sumo_design_ids = [design.id for design in sumo_designs]
                self._recommended_design_id = sumo_designs[0].id
            else:
                self._sumo_design_ids = []
                self._recommended_design_id = params.get("recommended_design_id")
            design_id = self._sumo_design_ids[0] if self._sumo_design_ids else params.get("design_alternative_id")
            raw_scenarios = params.get("scenarios")
            if raw_scenarios is None:
                raw_scenarios = params.get("sumo_scenarios")
            scenarios = self._normalize_sumo_scenarios(raw_scenarios)
            design_parameters: dict[str, Any] | None = None
            if design_id:
                design = await self.session.get(DesignAlternative, design_id)
                if design and isinstance(design.lwr_results, dict):
                    parameters = design.lwr_results.get("parameters")
                    if isinstance(parameters, dict):
                        design_parameters = parameters
            tool_input: dict[str, Any] = {
                "job_id": job_id,
                "design_alternative_id": int(design_id) if design_id is not None else 0,
                "scenarios": scenarios,
            }
            if design_parameters:
                tool_input["design_parameters"] = design_parameters
            return tool_input

        elif stage == Stage.DESIGN_COMPARISON:
            design_ids = self._sumo_design_ids or [
                design.id for design in await self._get_top_designs(job.id, params)
            ]
            return {
                "job_id": job_id,
                "design_alternative_ids": design_ids,
            }

        elif stage == Stage.TRIAL_PLANNING:
            recommended_id = (
                self._recommended_design_id
                or params.get("recommended_design_id")
            )
            if not recommended_id:
                top_designs = await self._get_top_designs(job.id, params, limit=1)
                if top_designs:
                    recommended_id = top_designs[0].id
            return {
                "job_id": job_id,
                "recommended_design_id": int(recommended_id) if recommended_id is not None else 0,
            }

        elif stage == Stage.BRAESS_ANALYSIS:
            # Get a critical link to analyze (or first link)
            critical_link_id = await self._get_critical_link(job.id)
            return {
                "job_id": job_id,
                "link_id": critical_link_id or 1,
                "capacity_increase": 1.5,
            }

        elif stage == Stage.GEOMETRY_DESIGN:
            # Choose geometry design type from the recommended design alternative (not a hardcoded default).
            # This prevents "generic DDI" reports when the recommender selected a different family.
            # NOTE: Avoid DB-heavy fallbacks here. The pipeline should have already selected a recommended design.
            # If it hasn't, fall back to the legacy Braess-based heuristic.
            recommended_id = self._recommended_design_id or params.get("recommended_design_id")

            design_type = "SIGNAL" if self._braess_high_risk else "DDI"
            if recommended_id:
                try:
                    # Avoid importing DesignAlternative here: importing it inside this function body
                    # would make it a local variable and break earlier references (UnboundLocalError).
                    from app.infrastructure.database.models.design_alternatives import JunctionType

                    design = await self.session.get(DesignAlternative, int(recommended_id))
                    jt = str(getattr(design, "junction_type", "") or "").strip().upper() if design else ""

                    # Map DesignAlternative junction_type -> geometry tool design_type.
                    if jt.startswith("SIGNAL_"):
                        design_type = "SIGNAL"
                    elif jt == JunctionType.DDI.value:
                        design_type = "DDI"
                    elif jt == JunctionType.TURBO_ROUNDABOUT.value:
                        design_type = "TURBO"
                    elif "ROUNDABOUT" in jt:
                        design_type = "ROUNDABOUT"
                    elif jt == JunctionType.SPUI.value:
                        design_type = "SPUI"
                    elif jt in {
                        JunctionType.CFI.value,
                        JunctionType.MUT.value,
                        JunctionType.RCUT.value,
                        JunctionType.ECHELON.value,
                        JunctionType.BOWTIE.value,
                        JunctionType.JUGHANDLE.value,
                        JunctionType.GRADE_SEPARATED.value,
                    }:
                        design_type = jt
                except Exception:
                    # Preserve legacy behavior if the recommended design can't be loaded.
                    design_type = "SIGNAL" if self._braess_high_risk else "DDI"

            return {
                "job_id": job_id,
                "design_type": design_type,
                "junction_ids": [],  # Geometry tool selects critical junctions by default
            }

        elif stage == Stage.COMPLIANCE:
            return {
                "job_id": job_id,
                "standards": ["IRC:106", "IRC:119"],
            }

        elif stage == Stage.REPORT:
            return {
                "job_id": job_id,
                "include_html": True,
            }

        return {"job_id": job_id}

    def _normalize_sumo_scenarios(self, raw_scenarios: Any) -> list[str]:
        """
        Normalize scenario input into a list of scenario keys.

        Accepts list/string payloads and SUMO metadata dicts persisted in input_params.
        """
        aliases = {
            "max_throughput": "throughput",
            "max_safety": "safety",
        }

        def _norm(value: object) -> str:
            key = str(value or "").strip().lower()
            return aliases.get(key, key)

        if isinstance(raw_scenarios, str):
            scenario = _norm(raw_scenarios)
            return [scenario] if scenario else ["baseline"]

        scenarios: list[str] = []

        if isinstance(raw_scenarios, list):
            for entry in raw_scenarios:
                if isinstance(entry, str):
                    value = _norm(entry)
                    if value and value not in scenarios:
                        scenarios.append(value)
                elif isinstance(entry, dict):
                    value = entry.get("scenario")
                    if isinstance(value, str):
                        scenario = _norm(value)
                        if scenario and scenario not in scenarios:
                            scenarios.append(scenario)
            return scenarios or ["baseline"]

        if isinstance(raw_scenarios, dict):
            runs = raw_scenarios.get("runs")
            if isinstance(runs, list):
                for run in runs:
                    if not isinstance(run, dict):
                        continue
                    value = run.get("scenario")
                    if isinstance(value, str):
                        scenario = _norm(value)
                        if scenario and scenario not in scenarios:
                            scenarios.append(scenario)

            selected = raw_scenarios.get("selected")
            if isinstance(selected, str):
                scenario = _norm(selected)
                if scenario and scenario not in scenarios:
                    scenarios.append(scenario)

            explicit = raw_scenarios.get("scenarios")
            if isinstance(explicit, list):
                for entry in explicit:
                    if isinstance(entry, str):
                        scenario = _norm(entry)
                        if scenario and scenario not in scenarios:
                            scenarios.append(scenario)
                    elif isinstance(entry, dict):
                        value = entry.get("scenario")
                        if isinstance(value, str):
                            scenario = _norm(value)
                            if scenario and scenario not in scenarios:
                                scenarios.append(scenario)

        return scenarios or ["baseline"]

    async def _handle_stage_result(
        self,
        stage: Stage,
        result: dict[str, Any],
        job_id: uuid.UUID,
    ) -> None:
        """Handle stage-specific result processing."""

        if stage == Stage.BRAESS_ANALYSIS:
            # Check for high paradox risk
            paradox_risk = result.get("paradox_risk", 0)
            if paradox_risk > 0.7:
                self._braess_high_risk = True

                # Log strategy switch
                await self.thought_logger.log(
                    job_id=job_id,
                    stage=stage,
                    thought_text=(
                        f"High Braess's paradox risk detected ({paradox_risk:.0%}). "
                        "Switching to signal optimization strategy instead of capacity increase."
                    ),
                )

    async def _get_critical_link(self, job_id: uuid.UUID) -> Optional[int]:
        """Get a critical link ID for Braess analysis."""
        from app.infrastructure.database.models.corridors import CorridorLink, Corridor
        import inspect

        # Find corridor for this job
        result = await self.session.execute(
            select(Corridor).where(Corridor.job_id == job_id)
        )
        corridor = result.scalar_one_or_none()
        # Some unit tests mock Result.scalar_one_or_none() as an AsyncMock; tolerate that.
        if inspect.isawaitable(corridor):
            corridor = await corridor

        if not corridor:
            return None

        # Get first link (or ideally the most critical one)
        result = await self.session.execute(
            select(CorridorLink)
            .where(CorridorLink.corridor_id == corridor.id)
            .limit(1)
        )
        link = result.scalar_one_or_none()

        return link.id if link else None

    async def _get_top_designs(
        self,
        job_id: uuid.UUID,
        params: dict[str, Any],
        limit: Optional[int] = None,
    ) -> list[DesignAlternative]:
        """
        Fetch top design alternatives by category: best safety, best throughput, best balanced.
        
        Returns 3 distinct designs (or fewer if not available):
        1. Best Safety Score
        2. Best Throughput Score  
        3. Best Balanced (Composite Score)
        
        This ensures SUMO simulation covers the best design for each optimization objective.
        """
        def _is_sumo_mutable(design: DesignAlternative) -> bool:
            meta = getattr(design, "design_metadata", None)
            if not isinstance(meta, dict):
                meta = getattr(design, "design_params", None)
            return isinstance(meta, dict) and meta.get("support_level") == "SUMO_MUTABLE"

        designs: list[DesignAlternative] = []
        seen_ids: set[int] = set()
        
        # 1. Best Safety
        result = await self.session.execute(
            select(DesignAlternative)
            .where(DesignAlternative.job_id == job_id)
            .where(DesignAlternative.safety_score.isnot(None))
            .order_by(DesignAlternative.safety_score.desc())
            .limit(10)
        )
        best_safety = next((d for d in result.scalars().all() if _is_sumo_mutable(d)), None)
        if best_safety and best_safety.id not in seen_ids:
            best_safety.ai_reasoning = (best_safety.ai_reasoning or "") + "\n[SUMO: Best Safety]"
            designs.append(best_safety)
            seen_ids.add(best_safety.id)
        
        # 2. Best Throughput
        result = await self.session.execute(
            select(DesignAlternative)
            .where(DesignAlternative.job_id == job_id)
            .where(DesignAlternative.throughput_score.isnot(None))
            .order_by(DesignAlternative.throughput_score.desc())
            .limit(10)
        )
        best_throughput = next((d for d in result.scalars().all() if _is_sumo_mutable(d)), None)
        if best_throughput and best_throughput.id not in seen_ids:
            best_throughput.ai_reasoning = (best_throughput.ai_reasoning or "") + "\n[SUMO: Best Throughput]"
            designs.append(best_throughput)
            seen_ids.add(best_throughput.id)
        
        # 3. Best Balanced (Composite Score)
        result = await self.session.execute(
            select(DesignAlternative)
            .where(DesignAlternative.job_id == job_id)
            .where(DesignAlternative.composite_score.isnot(None))
            .order_by(DesignAlternative.composite_score.desc())
            .limit(10)
        )
        best_balanced = next((d for d in result.scalars().all() if _is_sumo_mutable(d)), None)
        if best_balanced and best_balanced.id not in seen_ids:
            best_balanced.ai_reasoning = (best_balanced.ai_reasoning or "") + "\n[SUMO: Best Balanced]"
            designs.append(best_balanced)
            seen_ids.add(best_balanced.id)
        
        # Fallback: if we have fewer than 3, add more by composite score
        if len(designs) < 3:
            result = await self.session.execute(
                select(DesignAlternative)
                .where(DesignAlternative.job_id == job_id)
                .where(DesignAlternative.id.notin_(seen_ids))
                .order_by(
                    DesignAlternative.composite_score.is_(None),
                    DesignAlternative.composite_score.desc(),
                )
                .limit(3 - len(designs))
            )
            for design in result.scalars().all():
                if _is_sumo_mutable(design):
                    designs.append(design)
        
        return designs


    async def _get_job(self, job_id: uuid.UUID) -> Optional[AnalysisJob]:
        """Load job from database."""
        return await self.session.get(AnalysisJob, job_id)

    async def _update_job_status(
        self,
        job: AnalysisJob,
        status: str,
    ) -> None:
        """Update job status."""
        job.status = status

        if status == "running" and job.started_at is None:
            job.started_at = datetime.utcnow()

        await self.session.commit()

        # Publish status update
        await self.thought_logger.publish_status_update(
            job_id=job.id,
            status=status,
            stage=self._current_stage,
            message=f"Job status updated to {status}",
        )

    async def _handle_failure(
        self,
        job: AnalysisJob,
        error: str,
    ) -> None:
        """Handle job failure."""
        job.status = "failed"
        job.error_message = error
        job.completed_at = datetime.utcnow()

        await self.session.commit()

        # Log failure
        await self.thought_logger.log_error(
            job_id=job.id,
            stage=self._current_stage,
            error=error,
        )

        logger.error(f"Job {job.id} failed: {error}")

    async def _complete_job(
        self,
        job: AnalysisJob,
        elapsed_ms: int,
    ) -> None:
        """Mark job as completed."""
        job.status = "completed"
        job.completed_at = datetime.utcnow()

        await self.session.commit()

        # Log completion
        await self.thought_logger.log_done(
            job_id=job.id,
            summary=(
                f"Analysis complete in {elapsed_ms / 1000:.1f}s. "
                f"Check results for recommendations and compliance score."
            ),
        )

        # Publish completion status to notify WebSocket clients
        await self.thought_logger.publish_status_update(
            job_id=job.id,
            status="completed",
            stage=Stage.DONE,
            message="Analysis completed successfully",
        )

        logger.info(f"Job {job.id} completed in {elapsed_ms}ms")

    async def close(self) -> None:
        """Clean up resources."""
        await self.router.close()


async def run_analysis(
    job_id: uuid.UUID,
    session: AsyncSession,
    cache: CacheService,
) -> bool:
    """
    Run analysis for a job.

    Convenience function for background task integration.

    Args:
        job_id: Analysis job UUID
        session: Database session
        cache: Cache service

    Returns:
        True if successful
    """
    orchestrator = Orchestrator(session, cache)

    try:
        return await orchestrator.run(job_id)
    finally:
        await orchestrator.close()
