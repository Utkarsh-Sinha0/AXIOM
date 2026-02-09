"""
AXIOM Urban V4.0 - Report Generation Tool

Agent tool for generating PDF analysis reports.
"""

import logging
import json
import uuid
from collections import defaultdict
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import select, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.pareto_ranker import ParetoRanker
from app.application.services.report_data import ReportDataBuilder
from app.infrastructure.database.models.corridors import Corridor, CorridorJunction, CorridorLink
from app.infrastructure.database.models.design_alternatives import DesignAlternative, DesignComparison
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.physics import PhysicsResult
from app.infrastructure.database.models.reports import AgentThought, GeneratedReport
from app.application.services.pdf_generator import PDFGenerator, PDFGenerationError
from app.application.services.report_storage import ReportStorage, ReportStorageError
from app.agent.gemini_client import GeminiClient, GeminiError
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ReportGenerationTool:
    """
    Report Generation Tool.
    
    Generates a comprehensive PDF report from analysis results.
    This tool is called during the REPORT stage of the agent pipeline.
    
    The report includes:
    - Executive summary
    - Critical links analysis
    - Braess's paradox findings
    - Compliance score and violations
    - Junction geometry designs
    - Recommendations
    
    Usage:
        tool = ReportGenerationTool(session)
        result = await tool.execute(job_id="xxx")
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.pdf_generator = PDFGenerator()
        self.storage = ReportStorage(session)
    
    async def execute(
        self,
        job_id: str,
        include_html: bool = True,
    ) -> dict[str, Any]:
        """
        Generate report for a completed analysis job.
        
        Args:
            job_id: Analysis job UUID
            include_html: Whether to also save HTML version
        
        Returns:
            Dict with success status and report metadata
        """
        try:
            job_uuid = uuid.UUID(job_id)

            # Ensure geometry drawings exist and match the selected design family.
            # This makes report regeneration on an already-completed job deterministic.
            await self._ensure_geometry(job_uuid)
            
            # Gather all data
            context = await self._build_report_context(job_uuid)
            
            if not context:
                return {
                    "success": False,
                    "error": f"Could not gather report data for job {job_id}",
                }

            # Production requires Gemini-backed report polishing for the executive summary.
            # In non-strict mode, this is best-effort and falls back to the deterministic summary.
            await self._polish_summary_with_gemini(context)
            
            # Generate PDF
            pdf_bytes = await self.pdf_generator.generate(
                template="report_official.html",
                context=context,
            )
            
            # Generate HTML (for debugging/archive)
            html_content = None
            if include_html:
                html_content = await self.pdf_generator.generate_html(
                    template="report_official.html",
                    context=context,
                )
            
            # Store report
            storage_result = await self.storage.save(
                job_id=job_uuid,
                pdf_bytes=pdf_bytes,
                html_content=html_content,
            )
            
            if not storage_result.get("success"):
                return {
                    "success": False,
                    "error": storage_result.get("error", "Storage failed"),
                }
            
            # Update the report with summary markdown
            await self._update_report_summary(job_uuid, context)
            
            logger.info(
                f"Report generated successfully",
                extra={
                    "job_id": job_id,
                    "pdf_path": storage_result.get("pdf_path"),
                    "file_size_kb": storage_result.get("file_size_kb"),
                },
            )
            
            return {
                "success": True,
                "pdf_path": storage_result.get("pdf_path"),
                "pdf_url": self.storage.get_public_url(job_uuid),
                "file_size_kb": storage_result.get("file_size_kb"),
                "compliance_score": context.get("compliance_score", 0),
                "critical_link_count": context.get("critical_link_count", 0),
                "recommendation_count": len(context.get("recommendations", [])),
            }
        
        except PDFGenerationError as e:
            logger.error(f"PDF generation failed: {e}", extra={"job_id": job_id})
            return {
                "success": False,
                "error": f"PDF generation failed: {e}",
                "error_type": "pdf_generation",
                "recoverable": False,
            }
        
        except ReportStorageError as e:
            logger.error(f"Report storage failed: {e}", extra={"job_id": job_id})
            return {
                "success": False,
                "error": f"Report storage failed: {e}",
                "error_type": "storage",
                "recoverable": True,  # Could retry
            }
        
        except ValueError as e:
            logger.error(f"Invalid job_id: {e}", extra={"job_id": job_id})
            return {
                "success": False,
                "error": f"Invalid job ID: {e}",
                "error_type": "validation",
                "recoverable": False,
            }
        
        except Exception as e:
            logger.exception(f"Report generation failed: {e}", extra={"job_id": job_id})
            return {
                "success": False,
                "error": f"Report generation failed: {e}",
                "error_type": "unknown",
                "recoverable": False,
            }

    async def _polish_summary_with_gemini(self, context: dict[str, Any]) -> None:
        """
        Rewrite the executive summary using Gemini, constrained to provided facts.

        "Verified means" here is implemented as: no new numbers or claims are allowed
        beyond the supplied structured facts, and missing data must be called out.
        """
        settings = get_settings()
        if not settings.has_gemini_keys:
            if settings.engine_strict_mode:
                raise RuntimeError("GEMINI_API_KEY not configured (required for report polishing)")
            logger.warning("Gemini keys not configured; skipping summary polishing (non-strict mode)")
            return

        base_summary = str(context.get("summary") or "").strip()

        # Keep the fact payload small and machine-verifiable (avoid dumping full RAG context).
        facts = {
            "job_id": context.get("job_id"),
            "generated_at": context.get("generated_at"),
            "country": context.get("country"),
            "traffic_side": context.get("traffic_side"),
            "jurisdiction_label": context.get("jurisdiction_label"),
            "radius_m": context.get("radius_m"),
            "total_links": context.get("total_links"),
            "junction_count": context.get("junction_count"),
            "critical_link_count": context.get("critical_link_count"),
            "critical_links_top": (context.get("critical_links") or [])[:5],
            "braess_analysis": context.get("braess_analysis"),
            "compliance_score": context.get("compliance_score"),
            "recommendation_count": len(context.get("recommendations") or []),
        }

        system_instruction = (
            "You are a technical editor for a traffic engineering report. "
            "Rewrite the executive summary in Markdown.\n\n"
            "Hard rules:\n"
            "- Only use facts present in FACTS_JSON. Do not invent numbers or entities.\n"
            "- If a fact is missing, say 'Not available'.\n"
            "- First sentence must include the label: 'AI-Assisted Analysis'.\n"
            "- Keep it concise (120-220 words).\n"
            "- End with exactly 3 bullet limitations.\n"
            "- Do not mention prompts, JSON, tools, or models.\n"
        )

        user_message = (
            "BASE_SUMMARY:\n"
            f"{base_summary}\n\n"
            "FACTS_JSON:\n"
            f"{json.dumps(facts, ensure_ascii=True, sort_keys=True)}\n\n"
            "Rewrite now."
        )

        try:
            resp = await GeminiClient().generate(
                system_instruction=system_instruction,
                messages=[{"role": "user", "content": user_message}],
                tools=None,
            )
        except GeminiError as exc:
            if settings.engine_strict_mode:
                raise RuntimeError(f"Gemini polishing failed (strict mode): {exc}") from exc
            logger.warning(f"Gemini polishing failed; keeping deterministic summary: {exc}")
            return

        polished = (resp.text or "").strip()
        if not polished:
            if settings.engine_strict_mode:
                raise RuntimeError("Gemini polishing returned empty summary (strict mode)")
            return

        context["summary"] = polished

    async def _ensure_geometry(self, job_id: uuid.UUID) -> None:
        """
        Best-effort geometry regeneration for report generation.

        Conditions:
        - If geometry svgs are missing, or the OSM "existing" plan views are missing,
          generate them before rendering the PDF.
        - In strict mode, geometry generation failures are propagated.
        """
        settings = get_settings()

        # Fetch the stored report record, if any.
        report = await self.session.scalar(select(GeneratedReport).where(GeneratedReport.job_id == job_id))
        geometry_svgs = report.geometry_svgs if report and isinstance(report.geometry_svgs, dict) else {}

        has_any = bool(geometry_svgs)
        has_existing = any(isinstance(k, str) and k.endswith("_existing_osm") for k in geometry_svgs.keys())

        if has_any and has_existing:
            return

        # Determine the intended design family from the selected/top design alternative.
        selected_design = await self.session.scalar(
            select(DesignAlternative)
            .where(DesignAlternative.job_id == job_id)
            .order_by(
                case((DesignAlternative.status == "selected", 1), else_=0).desc(),
                DesignAlternative.composite_score.desc().nullslast(),
                DesignAlternative.id.asc(),
            )
            .limit(1)
        )
        jt = str(getattr(selected_design, "junction_type", "") or "").strip().upper() if selected_design else ""
        if jt.startswith("SIGNAL_"):
            design_type = "SIGNAL"
        elif jt == "DDI":
            design_type = "DDI"
        elif jt == "TURBO_ROUNDABOUT":
            design_type = "TURBO"
        elif "ROUNDABOUT" in jt:
            design_type = "ROUNDABOUT"
        elif jt == "SPUI":
            design_type = "SPUI"
        elif jt in {"CFI", "MUT", "RCUT", "ECHELON", "BOWTIE", "JUGHANDLE", "GRADE_SEPARATED"}:
            design_type = jt
        else:
            design_type = "SIGNAL"

        try:
            from app.agent.tools.geometry import GenerateGeometryTool

            tool = GenerateGeometryTool(session=self.session)
            result = await tool.execute(job_id=str(job_id), design_type=design_type, junction_ids=None)
            if settings.engine_strict_mode and not bool(result.get("success")):
                raise RuntimeError(str(result.get("error") or "Geometry generation failed in strict mode"))
        except Exception:
            if settings.engine_strict_mode:
                raise
            logger.warning("Geometry regeneration skipped during report generation", exc_info=True)
    
    async def _build_report_context(
        self,
        job_id: uuid.UUID,
    ) -> Optional[dict[str, Any]]:
        """
        Build the complete report context from database.
        
        Args:
            job_id: Analysis job UUID
        
        Returns:
            Template context dict or None if data unavailable
        """
        # Get job
        job = await self.session.get(AnalysisJob, job_id)
        if not job:
            logger.error(f"Job not found: {job_id}")
            return None
        
        # Get corridor
        corridor_result = await self.session.execute(
            select(Corridor).where(Corridor.job_id == job_id)
        )
        corridor = corridor_result.scalar_one_or_none()
        
        # Get generated report (if exists)
        report_result = await self.session.execute(
            select(GeneratedReport).where(GeneratedReport.job_id == job_id)
        )
        report = report_result.scalar_one_or_none()

        # Build the canonical report data (also used by /results endpoints).
        # This avoids placeholder PDFs and keeps the template contract stable.
        try:
            report_data = await ReportDataBuilder(self.session).build(job_id)
        except Exception as exc:
            logger.exception("ReportDataBuilder failed", extra={"job_id": str(job_id), "error": str(exc)})
            report_data = {}

        # Get critical links
        critical_links = await self._get_critical_links(job_id, corridor)

        # Get physics results for Braess analysis
        braess_analysis = await self._get_braess_analysis(job_id)

        stored_reasoning_trace = getattr(report, "reasoning_trace", None) if report else None
        if isinstance(stored_reasoning_trace, list) and stored_reasoning_trace:
            reasoning_trace = stored_reasoning_trace
        else:
            reasoning_trace = await self._get_reasoning_trace(job_id)
        
        # Keep the legacy baseline/after comparison available (used by some UI and summary logic),
        # but prefer the richer, structured report_data when present.
        baseline_metrics = await self._get_baseline_metrics(job_id)
        after_metrics = await self._get_after_metrics(job_id)

        # Trial plan details
        trial_plan_source = None
        raw_validation_plan = getattr(report, "validation_plan", None) if report else None
        if isinstance(raw_validation_plan, dict) and raw_validation_plan:
            trial_plan_source = raw_validation_plan
        if not trial_plan_source:
            trial_plan_source = self._extract_trial_plan_from_trace(reasoning_trace)
        trial_plan = self._normalize_trial_plan(trial_plan_source)

        # Calculate duration
        duration_sec = 0
        if job.started_at and job.completed_at:
            duration_sec = int((job.completed_at - job.started_at).total_seconds())
        elif job.started_at:
            duration_sec = int((datetime.utcnow() - job.started_at).total_seconds())
        
        # Build context
        params = job.input_params or {}

        # Jurisdiction / driving-side metadata (persisted at job creation).
        country = params.get("country")
        traffic_side = params.get("traffic_side")
        jurisdiction_label = None
        if isinstance(country, str) and country.strip():
            side_label = "LHT" if traffic_side == "left" else "RHT" if traffic_side == "right" else None
            jurisdiction_label = f"{country.strip()}{f' ({side_label})' if side_label else ''}"
        elif traffic_side in {"left", "right"}:
            jurisdiction_label = "India (LHT)" if traffic_side == "left" else "Global (RHT)"

        # Map ReportDataBuilder cost_summary -> template's cost_benefit_summary contract.
        cost_benefit_summary = None
        raw_cost_benefit = getattr(report, "cost_benefit_summary", None) if report else None
        if isinstance(raw_cost_benefit, dict) and raw_cost_benefit:
            cost_benefit_summary = raw_cost_benefit
        else:
            cost_summary = report_data.get("cost_summary") if isinstance(report_data, dict) else None
            if isinstance(cost_summary, dict):
                cost_benefit_summary = {
                    "implementation_cost": cost_summary.get("permanent_cost"),
                    "annual_benefit": cost_summary.get("annual_benefit"),
                    "benefit_cost_ratio": cost_summary.get("benefit_cost_ratio"),
                    "payback_years": cost_summary.get("payback_years"),
                }

        compliance_details = None
        try:
            # If any design alternative stored compliance_details, surface it (template expects a list).
            selected_design = await self.session.scalar(
                select(DesignAlternative)
                .where(DesignAlternative.job_id == job_id)
                .order_by(DesignAlternative.composite_score.desc().nullslast(), DesignAlternative.id.asc())
                .limit(1)
            )
            raw = getattr(selected_design, "compliance_details", None) if selected_design else None
            if isinstance(raw, list):
                compliance_details = raw
            elif isinstance(raw, dict) and raw.get("standards") and isinstance(raw.get("standards"), list):
                compliance_details = raw.get("standards")
        except Exception:
            compliance_details = None
        
        context: dict[str, Any] = {
            "job_id": str(job_id),
            "generated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "current_year": datetime.utcnow().year,
            
            # Analysis parameters
            "center_lat": params.get("lat", 0),
            "center_lon": params.get("lon", 0),
            "radius_m": params.get("radius_m", 2500),
            "duration_sec": duration_sec,
            "country": country,
            "traffic_side": traffic_side,
            "jurisdiction_label": jurisdiction_label,
            
            # Corridor stats
            "total_links": corridor.edge_count if corridor else 0,
            "junction_count": corridor.node_count if corridor else 0,
            
            # Critical links
            "critical_links": critical_links,
            "critical_link_count": len(critical_links),
            
            # Braess analysis
            "braess_analysis": braess_analysis,
            
            # Compliance & recommendations (when present)
            "compliance_score": int(report.compliance_score) if report else 0,
            "recommendations": report.recommendations if report else [],
            "compliance_details": compliance_details,

            # Baseline / after snapshots (legacy shape) - used by template sections.
            "baseline_scenario": baseline_metrics,
            "trial_plan": trial_plan,
            "validation_plan": report.validation_plan if report else None,
            "location_name": report.location_name if report else None,
            "methodology_text": report.methodology_text if report else None,
            "before_metrics": report.before_metrics if report and report.before_metrics else baseline_metrics,
            "after_metrics": report.after_metrics if report and report.after_metrics else after_metrics,
            "detailed_recommendations": report.detailed_recommendations if report else None,
            "cost_benefit_summary": cost_benefit_summary,
            
            # Geometry SVGs
            "geometry_svgs": report.geometry_svgs if report else {},
            
            # Summary
            "summary": self._generate_summary(
                job,
                corridor,
                critical_links,
                braess_analysis,
                report,
            ),
            "reasoning_trace": reasoning_trace,
        }

        # Overlay canonical report_data last so it can enrich/override fields
        # without breaking legacy keys required by the template.
        if isinstance(report_data, dict):
            context.update(report_data)
        
        return context

    async def _get_baseline_metrics(self, job_id: uuid.UUID) -> Optional[dict[str, Any]]:
        from app.infrastructure.database.models.design_alternatives import BaselineScenario

        try:
            baseline = await self.session.scalar(
                select(BaselineScenario).where(BaselineScenario.job_id == job_id)
            )
        except Exception as exc:
            logger.warning(f"Error getting baseline metrics: {exc}")
            return None
        if not baseline:
            return None
        baseline_los = getattr(baseline, "baseline_los", None) or getattr(baseline, "avg_los", None)
        delay_sec = getattr(baseline, "delay_sec", None)
        if delay_sec is None:
            delay_sec = getattr(baseline, "avg_delay_sec", None)
        queue_length_m = getattr(baseline, "queue_length_m", None)
        if queue_length_m is None:
            queue_length_m = getattr(baseline, "avg_queue_length_m", None)
        return {
            "baseline_los": baseline_los,
            "delay_sec": self._to_float(delay_sec),
            "queue_length_m": self._to_float(queue_length_m),
            "queue_m": self._to_float(queue_length_m),
            "throughput_vph": self._to_float(baseline.throughput_vph),
            "safety_score": self._to_float(baseline.safety_score),
            "pedestrian_los": baseline.pedestrian_los,
            "los": baseline_los,
            "v_c_ratio": None,
        }

    async def _get_after_metrics(self, job_id: uuid.UUID) -> Optional[dict[str, Any]]:
        try:
            result = await self.session.execute(
                select(DesignAlternative)
                .where(DesignAlternative.job_id == job_id)
                .order_by(DesignAlternative.composite_score.desc().nullslast(), DesignAlternative.id.asc())
                .limit(1)
            )
            design = result.scalar_one_or_none()
        except Exception as exc:
            logger.warning(f"Error getting after metrics: {exc}")
            return None
        if not design:
            return None
        sumo_results = design.sumo_results or {}
        queue_results = design.queue_results or {}
        delay_sec = self._to_float(sumo_results.get("avg_delay_sec") or sumo_results.get("delay_sec"))
        queue_length_m = self._to_float(queue_results.get("queue_length_m"))
        throughput_vph = self._to_float(sumo_results.get("throughput_vph"))
        los_grade = (
            sumo_results.get("los_grade")
            or queue_results.get("los")
            or queue_results.get("los_grade")
        )
        return {
            "design_id": design.id,
            "junction_type": design.junction_type,
            "delay_sec": delay_sec,
            "queue_length_m": queue_length_m,
            "queue_m": queue_length_m,
            "throughput_vph": throughput_vph,
            "safety_score": self._to_float(queue_results.get("safety_score")),
            "los": los_grade,
            "v_c_ratio": None,
        }

    async def _get_cost_benefit_summary(
        self,
        baseline_metrics: Optional[dict[str, Any]],
        after_metrics: Optional[dict[str, Any]],
    ) -> Optional[dict[str, Any]]:
        if not baseline_metrics or not after_metrics:
            return None

        delay_before = baseline_metrics.get("delay_sec") or 0
        delay_after = after_metrics.get("delay_sec") or 0
        delay_delta = max(0.0, float(delay_before) - float(delay_after))

        # Keep all template keys present so PDF rendering stays resilient, but avoid
        # emitting hardcoded placeholder numbers.
        implementation_cost = None
        annual_benefit = None
        benefit_cost_ratio = None
        payback_years = None

        return {
            "delay_reduction_sec": delay_delta,
            "roi_summary": "Estimated ROI based on delay reduction and safety improvements.",
            "bcr": None,
            "implementation_cost": implementation_cost,
            "annual_benefit": annual_benefit,
            "benefit_cost_ratio": benefit_cost_ratio,
            "payback_years": payback_years,
        }

    async def _get_design_alternative_data(
        self,
        job_id: uuid.UUID,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Get design alternative table data and Pareto analysis."""
        alternative_result = await self.session.execute(
            select(DesignAlternative)
            .where(DesignAlternative.job_id == job_id)
            .order_by(DesignAlternative.tier.asc(), DesignAlternative.id.asc())
        )
        alternatives = alternative_result.scalars().all()

        if not alternatives:
            return [], []

        comparison_result = await self.session.execute(
            select(DesignComparison)
            .where(DesignComparison.job_id == job_id)
            .order_by(DesignComparison.metric_name.asc())
        )
        comparisons = comparison_result.scalars().all()

        comparisons_by_design: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for comparison in comparisons:
            comparisons_by_design[comparison.design_alternative_id].append(
                {
                    "metric_name": comparison.metric_name,
                    "baseline_value": self._to_float(comparison.baseline_value),
                    "design_value": self._to_float(comparison.design_value),
                    "delta_pct": self._to_float(comparison.delta_pct),
                    "improvement": comparison.improvement,
                }
            )

        pareto_candidates: list[tuple[int, tuple[float, float, float, float]]] = []
        for alternative in alternatives:
            scores = (
                self._to_float(alternative.safety_score),
                self._to_float(alternative.throughput_score),
                self._to_float(alternative.cost_score),
                self._to_float(alternative.compliance_score),
            )
            if all(score is not None for score in scores):
                pareto_candidates.append((alternative.id, scores))

        pareto_flags: list[bool] = []
        if pareto_candidates:
            pareto_flags = ParetoRanker().pareto_flags(
                [scores for _, scores in pareto_candidates]
            )

        pareto_map = {
            design_id: flag
            for (design_id, _), flag in zip(pareto_candidates, pareto_flags)
        }

        pareto_data: list[dict[str, Any]] = []
        alternatives_table: list[dict[str, Any]] = []
        for alternative in alternatives:
            scores = {
                "composite": self._to_float(alternative.composite_score),
                "safety": self._to_float(alternative.safety_score),
                "throughput": self._to_float(alternative.throughput_score),
                "cost": self._to_float(alternative.cost_score),
                "compliance": self._to_float(alternative.compliance_score),
            }
            pareto_data.append(
                {
                    "design_id": alternative.id,
                    "junction_type": alternative.junction_type,
                    "tier": alternative.tier,
                    "scores": scores,
                    "pareto_optimal": pareto_map.get(alternative.id, False),
                }
            )
            alternatives_table.append(
                {
                    "design_id": alternative.id,
                    "junction_type": alternative.junction_type,
                    "tier": alternative.tier,
                    "status": alternative.status,
                    "composite_score": scores["composite"],
                    "comparison_metrics": comparisons_by_design.get(alternative.id, []),
                }
            )

        return pareto_data, alternatives_table

    async def _get_design_alternatives(self, job_id: uuid.UUID) -> list[dict[str, Any]]:
        result = await self.session.execute(
            select(DesignAlternative)
            .where(DesignAlternative.job_id == job_id)
            .order_by(DesignAlternative.tier.asc(), DesignAlternative.id.asc())
        )
        alternatives = result.scalars().all()
        return [
            {
                "junction_type": alt.junction_type,
                "tier": alt.tier,
                "composite_score": self._to_float(alt.composite_score),
                "safety_score": self._to_float(alt.safety_score),
                "throughput_score": self._to_float(alt.throughput_score),
                "cost_score": self._to_float(alt.cost_score),
                "compliance_score": self._to_float(alt.compliance_score),
                "status": alt.status,
            }
            for alt in alternatives
        ]

    async def _get_design_comparisons(self, job_id: uuid.UUID) -> list[dict[str, Any]]:
        result = await self.session.execute(
            select(DesignComparison)
            .where(DesignComparison.job_id == job_id)
            .order_by(DesignComparison.metric_name.asc())
        )
        comparisons = result.scalars().all()
        return [
            {
                "metric_name": comp.metric_name,
                "baseline_value": self._to_float(comp.baseline_value),
                "design_value": self._to_float(comp.design_value),
                "delta_pct": self._to_float(comp.delta_pct),
                "improvement": comp.improvement,
            }
            for comp in comparisons
        ]
    
    async def _get_critical_links(
        self,
        job_id: uuid.UUID,
        corridor: Optional[Corridor],
    ) -> list[dict[str, Any]]:
        """Get critical links with physics results."""
        
        if not corridor:
            return []
        
        try:
            # Get physics results
            physics_result = await self.session.execute(
                select(PhysicsResult).where(PhysicsResult.job_id == job_id)
            )
            physics_data = physics_result.scalars().all()
            
            # Get links
            link_result = await self.session.execute(
                select(CorridorLink).where(CorridorLink.corridor_id == corridor.id)
            )
            links = {l.id: l for l in link_result.scalars().all()}
            
            critical_links = []
            for pr in physics_data:
                # Critical if wave speed < -15 km/hr
                if pr.wave_speed is not None and pr.wave_speed < -15:
                    link = links.get(pr.link_id)
                    critical_links.append({
                        "link_id": pr.link_id,
                        "highway_type": link.highway_type if link else "unknown",
                        "shockwave_speed": pr.wave_speed,
                        "cascade_time_min": abs(pr.wave_speed) / 10 if pr.wave_speed else 0,
                    })
            
            # Sort by severity (most negative first)
            critical_links.sort(key=lambda x: x.get("shockwave_speed", 0))
            
            return critical_links[:10]  # Top 10 critical
        
        except Exception as e:
            logger.warning(f"Error getting critical links: {e}")
            return []
    
    async def _get_braess_analysis(
        self,
        job_id: uuid.UUID,
    ) -> Optional[dict[str, Any]]:
        """Get Braess's paradox analysis results."""
        
        try:
            # Get physics results with paradox data
            result = await self.session.execute(
                select(PhysicsResult)
                .where(PhysicsResult.job_id == job_id)
                .where(PhysicsResult.paradox_risk.isnot(None))
                .order_by(PhysicsResult.paradox_risk.desc())
                .limit(1)
            )
            pr = result.scalar_one_or_none()
            
            if pr and pr.paradox_risk is not None:
                paradox_risk = float(pr.paradox_risk)
                return {
                    "improvement_link_id": pr.link_id,
                    "paradox_risk": paradox_risk,
                    "system_cost_delta_pct": (paradox_risk - 0.5) * 20,  # Estimate
                    "recommendation": (
                        "ABORT" if paradox_risk > 0.7
                        else "CAUTION" if paradox_risk > 0.4
                        else "PROCEED"
                    ),
                }
        
        except Exception as e:
            logger.warning(f"Error getting Braess analysis: {e}")
        
        return None

    async def _get_reasoning_trace(
        self,
        job_id: uuid.UUID,
    ) -> list[dict[str, Any]]:
        """Get structured reasoning trace from logged agent thoughts."""
        try:
            result = await self.session.execute(
                select(AgentThought)
                .where(AgentThought.job_id == job_id)
                .order_by(AgentThought.step_number.asc())
            )
            thoughts = result.scalars().all()
        except Exception as exc:
            # Reasoning trace is optional and should never block report generation.
            logger.warning(f"Error getting reasoning trace: {exc}")
            return []

        return [
            {
                "step": thought.step_number,
                "stage": thought.stage,
                "text": thought.thought_text,
                "tool_name": thought.tool_name,
                "tool_input": thought.tool_input,
                "tool_output": thought.tool_output,
                "execution_time_ms": thought.execution_time_ms,
                "timestamp": thought.timestamp.isoformat() if thought.timestamp else None,
            }
            for thought in thoughts
        ]

    def _extract_trial_plan_from_trace(
        self,
        reasoning_trace: list[dict[str, Any]],
    ) -> Optional[dict[str, Any]]:
        """Extract trial plan details from reasoning trace tool output."""
        for entry in reasoning_trace:
            if entry.get("tool_name") == "generate_trial_plan":
                output = entry.get("tool_output") or {}
                if isinstance(output, dict) and output.get("trial_plan"):
                    return output["trial_plan"]
        return None

    def _normalize_trial_plan(
        self,
        trial_plan: Optional[dict[str, Any]],
    ) -> Optional[dict[str, Any]]:
        """Normalize trial plan data for template rendering."""
        if not trial_plan or not isinstance(trial_plan, dict):
            return None

        phases_out: list[dict[str, Any]] = []
        for phase in trial_plan.get("phases", []):
            if not isinstance(phase, dict):
                continue
            label = None
            if "week" in phase:
                label = f"Week {phase.get('week')}"
                focus = phase.get("focus") or phase.get("name") or "Phase"
                actions = phase.get("actions") or phase.get("activities") or []
            else:
                phase_number = phase.get("phase_number") or phase.get("phase")
                if phase_number is not None:
                    label = f"Phase {phase_number}"
                else:
                    label = phase.get("name") or "Phase"
                focus = phase.get("name") or phase.get("focus") or "Phase"
                actions = phase.get("activities") or phase.get("actions") or []
            phases_out.append(
                {
                    "label": label,
                    "focus": focus,
                    "description": phase.get("description"),
                    "actions": actions,
                }
            )

        decision_gate = trial_plan.get("decision_gate") or trial_plan.get("go_nogo_criteria")
        return {
            "phases": phases_out,
            "decision_gate": decision_gate,
        }

    @staticmethod
    def _to_float(value: Any) -> Optional[float]:
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
    
    def _generate_summary(
        self,
        job: AnalysisJob,
        corridor: Optional[Corridor],
        critical_links: list[dict],
        braess_analysis: Optional[dict],
        report: Optional[GeneratedReport],
    ) -> str:
        """Generate executive summary text."""
        
        params = job.input_params or {}
        lat = params.get("lat", 0)
        lon = params.get("lon", 0)
        radius = params.get("radius_m", 2500)
        
        # Build summary
        summary_parts = []
        
        # Introduction
        summary_parts.append(
            f"This report presents the traffic corridor analysis for the area centered at "
            f"coordinates ({lat:.4f}, {lon:.4f}) within a {radius}m radius."
        )
        
        # Corridor overview
        if corridor:
            summary_parts.append(
                f"The analyzed network comprises {corridor.node_count} junctions and "
                f"{corridor.edge_count} road links."
            )
        
        # Critical links findings
        if critical_links:
            summary_parts.append(
                f"LWR shockwave analysis identified {len(critical_links)} critical links "
                f"with significant upstream queue propagation (wave speed < -15 km/hr). "
                f"The most severe bottleneck shows a shockwave speed of "
                f"{critical_links[0]['shockwave_speed']:.1f} km/hr."
            )
        else:
            summary_parts.append(
                "LWR shockwave analysis found no critical congestion points in the current "
                "traffic conditions."
            )
        
        # Braess paradox
        if braess_analysis:
            risk = braess_analysis["paradox_risk"]
            if risk > 0.7:
                summary_parts.append(
                    f"Braess's paradox analysis detected HIGH risk ({risk:.0%}) for the "
                    f"proposed capacity improvement. Adding capacity may paradoxically "
                    f"INCREASE overall travel times. Signal optimization is recommended instead."
                )
            elif risk > 0.4:
                summary_parts.append(
                    f"Braess's paradox analysis detected MODERATE risk ({risk:.0%}). "
                    f"The proposed improvement should proceed with caution and monitoring."
                )
            else:
                summary_parts.append(
                    f"Braess's paradox analysis shows LOW risk ({risk:.0%}). "
                    f"The proposed capacity improvement is expected to reduce travel times."
                )
        
        # Compliance
        if report:
            score = report.compliance_score
            if score >= 80:
                summary_parts.append(
                    f"The corridor design achieves a compliance score of {score}/100, "
                    f"meeting most IRC:106 and IRC:119 requirements."
                )
            elif score >= 60:
                summary_parts.append(
                    f"The corridor design achieves a compliance score of {score}/100. "
                    f"Several improvements are recommended to meet IRC standards."
                )
            else:
                summary_parts.append(
                    f"The corridor design achieves a compliance score of {score}/100, "
                    f"indicating significant compliance gaps that require attention."
                )
        
        return " ".join(summary_parts)
    
    async def _update_report_summary(
        self,
        job_id: uuid.UUID,
        context: dict[str, Any],
    ) -> None:
        """Update the GeneratedReport with summary markdown."""
        
        result = await self.session.execute(
            select(GeneratedReport).where(GeneratedReport.job_id == job_id)
        )
        report = result.scalar_one_or_none()
        
        if report:
            report.summary_markdown = context.get("summary", "")
            await self.session.commit()
