"""AXIOM Urban V3.0 - Report Data Builder

Builds structured report data for API responses and PDF generation.
"""

from __future__ import annotations

import json
from statistics import mean
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.application.services.cost.estimator import CostEstimator
from app.application.services.recommendation_formatter import RecommendationFormatter, RecommendationType
from app.application.services.validation_model import ValidationModelGenerator
from app.application.services.geometry.network_svg import render_corridor_svg
from app.application.services.junction_matcher import JunctionMatcher, MatchingConditions
from geoalchemy2.shape import to_shape
from app.infrastructure.database.models.corridors import Corridor, CorridorJunction, CorridorLink
from app.infrastructure.database.models.design_alternatives import DesignAlternative
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.physics import PhysicsResult
from app.infrastructure.database.models.reports import GeneratedReport


class ReportDataBuilder:
    """
    Build structured report data from analysis results and fallbacks.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.recommendation_formatter = RecommendationFormatter()
        self.validation_generator = ValidationModelGenerator()
        self.cost_estimator = CostEstimator()

    async def build(self, job_id: UUID) -> dict[str, Any]:
        job = await self.session.get(AnalysisJob, job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        params = dict(job.input_params or {})
        settings = get_settings()

        corridor = await self._get_corridor(job_id)
        junctions = await self._get_junctions(corridor)
        links = await self._get_links(corridor)
        physics_results = await self._get_physics(job_id)
        report = await self._get_report(job_id)

        poi_summary = self._build_poi_summary(junctions)
        selection_summary = self._build_selection_summary(params, junctions, links, physics_results)

        sumo_scenarios = params.get("sumo_scenarios") if isinstance(params.get("sumo_scenarios"), dict) else None
        sumo_baseline, sumo_selected, sumo_selected_key = self._select_sumo_runs(sumo_scenarios)

        data_origin = self._build_data_origin(params)
        before_metrics = self._compute_before_metrics(
            params,
            links,
            physics_results,
            sumo_run=sumo_baseline,
            sumo_config=(sumo_scenarios.get("config") if isinstance(sumo_scenarios, dict) else None),
        )
        after_metrics = self._compute_after_metrics(
            before_metrics,
            sumo_run=sumo_selected,
            sumo_config=(sumo_scenarios.get("config") if isinstance(sumo_scenarios, dict) else None),
        )
        impact_summary = self._compute_impact_summary(before_metrics, after_metrics)
        impact_summary["accident_reduction_pct"] = self._estimate_accident_reduction(
            selected_scenario=sumo_selected_key,
            poi_summary=poi_summary,
        )

        accident_points, risk_cap_applied = self._compute_accident_risk_points(
            params,
            junctions,
            links,
            physics_results,
            impact_summary.get("accident_reduction_pct", 40),
            settings.report_risk_point_cap,
        )
        risk_table_note = None
        if risk_cap_applied and settings.report_risk_point_cap:
            risk_table_note = (
                f"Showing the top {settings.report_risk_point_cap} risk points for readability."
            )

        rec_sets, detailed_recs = self._build_recommendations(
            report, before_metrics, after_metrics, accident_points
        )

        # Pull evaluated design alternatives early so the report can align with the actually selected family.
        design_alternatives = await self._get_design_alternatives(job_id)
        selected_alt = None
        if isinstance(design_alternatives, list) and design_alternatives:
            selected_alt = next((d for d in design_alternatives if isinstance(d, dict) and d.get("status") == "selected"), None)
            if selected_alt is None:
                selected_alt = max(
                    (d for d in design_alternatives if isinstance(d, dict) and isinstance(d.get("composite_score"), (int, float))),
                    key=lambda d: float(d.get("composite_score") or 0.0),
                    default=None,
                )

        design_type = self._infer_design_type(rec_sets, accident_points)
        if isinstance(selected_alt, dict):
            jt = str(selected_alt.get("junction_type") or "").strip()
            mapped = self._map_junction_type_to_report_design(jt)
            if mapped:
                design_type = mapped
        library_hits = self._lookup_design_library(design_type, params)
        geometry_fidelity = self._build_geometry_fidelity(params=params, sumo_run=sumo_selected)
        validation_plan = self.validation_generator.generate(design_type).to_dict()
        cost_summary = self._compute_cost_summary(params, design_type, validation_plan, before_metrics, after_metrics)

        corridor_svg = self._build_corridor_svg(links, params)
        junction_inventory = self._build_junction_inventory(junctions)
        link_inventory = self._build_link_inventory(links)
        design_matches = self._build_design_matches(
            selection_summary=selection_summary,
            junctions=junctions,
            links=links,
            sumo_run=sumo_selected,
            sumo_config=(sumo_scenarios.get("config") if isinstance(sumo_scenarios, dict) else None),
            country=str(params.get("country") or ""),
            traffic_side=str(params.get("traffic_side") or ""),
        )

        methodology_text = self.cost_estimator.get_methodology_text()
        study_objectives = self._build_study_objectives(params, sumo_selected_key)
        scenario_design = self._build_scenario_design(params, sumo_scenarios, sumo_selected_key)
        stakeholder_impacts = self._build_stakeholder_impacts(poi_summary)
        monitoring_plan = self._build_monitoring_plan(validation_plan)
        sensitivity_analysis = self._build_sensitivity_analysis(params)

        lat = params.get("lat")
        lon = params.get("lon")
        location_name = params.get("location_name")
        if not location_name and lat is not None and lon is not None:
            location_name = f"{lat:.4f}, {lon:.4f}"

        country = str(params.get("country") or "").strip() or None
        traffic_side = str(params.get("traffic_side") or "").strip().lower()
        traffic_side = traffic_side if traffic_side in {"left", "right"} else None
        jurisdiction_label = None
        if country:
            side_label = "LHT" if traffic_side == "left" else "RHT" if traffic_side == "right" else None
            jurisdiction_label = f"{country}{f' ({side_label})' if side_label else ''}"
        elif traffic_side:
            jurisdiction_label = "India (LHT)" if traffic_side == "left" else "Global (RHT)"

        support_context = self._resolve_support_context(design_alternatives=design_alternatives, sumo_run=sumo_selected)
        evidence_type = support_context["evidence_type"]
        simulation_validity_matrix = self._build_simulation_validity_matrix(
            support_context=support_context,
            evidence_type=evidence_type,
            sumo_run=sumo_selected,
            geometry_fidelity=geometry_fidelity,
        )
        report_claims = (
            self._build_report_claims(
                before_metrics=before_metrics,
                after_metrics=after_metrics,
                impact_summary=impact_summary,
                library_hits=library_hits,
                evidence_type=evidence_type,
                geometry_fidelity=geometry_fidelity,
            )
            if settings.enable_claim_level_citations
            else []
        )

        sumo_metrics = params.get("sumo_metrics")
        if not isinstance(sumo_metrics, dict) and isinstance(sumo_selected, dict):
            sumo_metrics = dict(sumo_selected)
        sumo_skipped = False
        skip_reason = None
        if isinstance(sumo_metrics, dict) and sumo_metrics.get("skipped"):
            sumo_skipped = True
            skip_reason = sumo_metrics.get("error_message") or sumo_metrics.get("skip_reason")
        if isinstance(sumo_scenarios, dict) and sumo_scenarios.get("skipped"):
            sumo_skipped = True
            skip_reason = skip_reason or sumo_scenarios.get("skip_reason")

        sumo_status = "computed" if (sumo_metrics or sumo_scenarios) else "not_configured"
        if sumo_skipped:
            sumo_status = "skipped"
        elif isinstance(sumo_metrics, dict) and sumo_metrics.get("success") is False:
            sumo_status = "failed"

        sumo_notes = None
        if not (sumo_metrics or sumo_scenarios):
            sumo_notes = "SUMO pipeline not enabled or not executed"
        elif sumo_status == "skipped" and skip_reason:
            sumo_notes = f"SUMO skipped: {skip_reason}"
        elif sumo_status == "failed" and isinstance(sumo_metrics, dict) and sumo_metrics.get("error_message"):
            sumo_notes = f"SUMO failed: {sumo_metrics.get('error_message')}"
        engine_status = {
            "physics": "computed" if physics_results else "not_run",
            "sumo": sumo_status,
            "notes": sumo_notes,
            "evidence_type": evidence_type,
        }

        scope_limitations = self._build_scope_limitations(params, engine_status)
        uncertainty_notes = self._build_uncertainty_notes(params, engine_status)

        calculations = self._compute_calculations(physics_results, links)

        data_completeness = self._build_data_completeness(params=params)
        drawing_sets = self._build_drawing_sets(
            getattr(report, "geometry_svgs", None) if report else None,
            job_id=str(job_id),
        )
        cost_breakdown = None
        try:
            if isinstance(cost_summary, dict):
                cost_breakdown = cost_summary.get("cost_breakdown")
        except Exception:
            cost_breakdown = None

        construction_intent = self._build_construction_intent(params=params)

        return {
            "country": country,
            "traffic_side": traffic_side,
            "jurisdiction_label": jurisdiction_label,
            "data_origin": data_origin,
            "selection_summary": selection_summary,
            "poi_summary": poi_summary,
            "before_metrics": before_metrics,
            "after_metrics": after_metrics,
            "impact_summary": impact_summary,
            "accident_risk_points": accident_points,
            "recommendation_sets": rec_sets,
            "detailed_recommendations": detailed_recs,
            "library_hits": library_hits,
            "report_claims": report_claims,
            "validation_plan": validation_plan,
            "cost_summary": cost_summary,
            "cost_breakdown": cost_breakdown,
            "construction_intent": construction_intent,
            "data_completeness": data_completeness,
            "drawing_sets": drawing_sets,
            "methodology_text": methodology_text,
            "study_objectives": study_objectives,
            "scope_limitations": scope_limitations,
            "scenario_design": scenario_design,
            "stakeholder_impacts": stakeholder_impacts,
            "monitoring_plan": monitoring_plan,
            "sensitivity_analysis": sensitivity_analysis,
            "uncertainty_notes": uncertainty_notes,
            "corridor_svg": corridor_svg,
            "junction_inventory": junction_inventory,
            "link_inventory": link_inventory,
            "design_matches": design_matches,
            "design_alternatives": design_alternatives,
            "geometry_fidelity": geometry_fidelity,
            "simulation_validity_matrix": simulation_validity_matrix,
            "simulation_wording": {
                "evidence_type": evidence_type,
                "preferred_term": "simulated" if evidence_type == "SIMULATED" else "estimated",
            },
            "location_name": location_name,
            "engine_status": engine_status,
            "calculations": calculations,
            "external_data": params.get("external_data"),
            "sumo_metrics": sumo_metrics,
            "sumo_scenarios": sumo_scenarios,
            "risk_table_note": risk_table_note,
            "citation_coverage_pct": self._compute_citation_coverage_pct(report_claims),
        }

    def _build_construction_intent(self, *, params: dict[str, Any]) -> dict[str, Any]:
        """
        Concept-level construction intent outputs for the official PDF.

        These are explicitly not survey-grade. We prefer deterministic computation with
        clear assumptions over speculative precision.
        """
        road_type = str(params.get("road_type") or "urban").strip().lower()
        speed_source = "default"
        speed_kph = None
        try:
            speed_kph = float(params.get("design_speed_kph")) if params.get("design_speed_kph") is not None else None
        except Exception:
            speed_kph = None
        if speed_kph is not None and speed_kph > 0:
            speed_source = "input"
        else:
            speed_kph = {"urban": 40.0, "highway": 60.0, "rural": 50.0, "junction": 30.0}.get(road_type, 40.0)

        width_m = 3.5
        try:
            # Prefer explicit lane width or kerb-to-kerb hint if provided.
            if params.get("lane_width_m") is not None:
                width_m = float(params.get("lane_width_m"))
            elif isinstance(params.get("lane_widths"), (int, float)):
                width_m = float(params.get("lane_widths"))
        except Exception:
            width_m = 3.5
        width_m = max(2.5, min(width_m, 6.0))

        # As requested: L = width_m * speed_kph (concept, unit-mismatched but deterministic).
        taper_length_m = round(float(width_m) * float(speed_kph), 1)

        stripe_width_m = 0.15
        try:
            if params.get("stripe_width_m") is not None:
                stripe_width_m = float(params.get("stripe_width_m"))
        except Exception:
            stripe_width_m = 0.15
        stripe_width_m = max(0.05, min(stripe_width_m, 0.3))

        marking_length_m = None
        try:
            if params.get("marking_length_m") is not None:
                marking_length_m = float(params.get("marking_length_m"))
        except Exception:
            marking_length_m = None
        if not marking_length_m:
            # Heuristic: scale with analysis radius (conceptual takeoff).
            try:
                radius_m = float(params.get("radius_m") or 500.0)
            except Exception:
                radius_m = 500.0
            marking_length_m = max(100.0, min(5000.0, radius_m * 2.0))

        thermoplastic_area_m2 = round(float(marking_length_m) * float(stripe_width_m), 1)

        # Swept path: simplified check. If we don't have geometry, report "assumed".
        assumed_min_turn_radius_m = 15.0  # WB-50 equivalent (concept)
        available_turn_radius_m = None
        try:
            if params.get("turning_radius_m") is not None:
                available_turn_radius_m = float(params.get("turning_radius_m"))
        except Exception:
            available_turn_radius_m = None
        swept_status = "assumed"
        if available_turn_radius_m is not None:
            swept_status = "pass" if available_turn_radius_m >= assumed_min_turn_radius_m else "fail"

        return {
            "design_speed_kph": round(float(speed_kph), 1),
            "speed_source": speed_source,
            "taper": {
                "formula": "L = width_m * speed_kph",
                "width_m": round(float(width_m), 2),
                "speed_kph": round(float(speed_kph), 1),
                "taper_length_m": taper_length_m,
                "note": "Concept estimate; verify against local standards and detailed geometry.",
            },
            "swept_path": {
                "design_vehicle": "WB-50 (assumed)",
                "assumed_min_turn_radius_m": assumed_min_turn_radius_m,
                "available_turn_radius_m": available_turn_radius_m,
                "status": swept_status,
                "note": "Simplified check; requires detailed curb returns + lane geometry for final design.",
            },
            "striping": {
                "stripe_width_m": round(float(stripe_width_m), 3),
                "marking_length_m": round(float(marking_length_m), 1),
                "thermoplastic_area_m2": thermoplastic_area_m2,
                "note": "Concept takeoff based on assumed marking length. Not a bill of quantities.",
            },
            "assumptions": [
                "Outputs are concept-level and not survey-grade.",
                "Design speed defaults to road_type if not provided by the user.",
                "Swept path uses a single assumed design vehicle (WB-50).",
            ],
        }

    async def _get_design_alternatives(self, job_id: UUID) -> list[dict[str, Any]]:
        result = await self.session.execute(
            select(DesignAlternative)
            .where(DesignAlternative.job_id == job_id)
            .order_by(DesignAlternative.composite_score.desc().nullslast(), DesignAlternative.id.asc())
        )
        out: list[dict[str, Any]] = []
        for alt in result.scalars().all():
            meta = alt.design_metadata if isinstance(getattr(alt, "design_metadata", None), dict) else None
            if meta is None and isinstance(getattr(alt, "design_params", None), dict):
                meta = alt.design_params
            sumo = alt.sumo_results if isinstance(alt.sumo_results, dict) else {}
            out.append({
                "id": alt.id,
                "junction_type": alt.junction_type,
                "tier": alt.tier,
                "status": alt.status,
                "composite_score": float(alt.composite_score) if alt.composite_score is not None else None,
                "safety_score": float(alt.safety_score) if alt.safety_score is not None else None,
                "throughput_score": float(alt.throughput_score) if alt.throughput_score is not None else None,
                "cost_score": float(alt.cost_score) if alt.cost_score is not None else None,
                "compliance_score": float(alt.compliance_score) if alt.compliance_score is not None else None,
                "design_metadata": meta or None,
                "sumo_results": {
                    "skipped": bool(sumo.get("skipped")) if isinstance(sumo, dict) else False,
                    "reason": sumo.get("reason") if isinstance(sumo, dict) else None,
                    "runs": sumo.get("runs") if isinstance(sumo, dict) else None,
                } if isinstance(sumo, dict) else None,
            })
        return out

    async def _get_corridor(self, job_id: UUID) -> Corridor | None:
        result = await self.session.execute(select(Corridor).where(Corridor.job_id == job_id))
        return result.scalar_one_or_none()

    async def _get_report(self, job_id: UUID) -> GeneratedReport | None:
        result = await self.session.execute(select(GeneratedReport).where(GeneratedReport.job_id == job_id))
        return result.scalar_one_or_none()

    async def _get_junctions(self, corridor: Corridor | None) -> list[CorridorJunction]:
        if not corridor:
            return []
        result = await self.session.execute(
            select(CorridorJunction).where(CorridorJunction.corridor_id == corridor.id)
        )
        return list(result.scalars().all())

    async def _get_links(self, corridor: Corridor | None) -> list[CorridorLink]:
        if not corridor:
            return []
        result = await self.session.execute(
            select(CorridorLink).where(CorridorLink.corridor_id == corridor.id)
        )
        return list(result.scalars().all())

    async def _get_physics(self, job_id: UUID) -> list[PhysicsResult]:
        result = await self.session.execute(
            select(PhysicsResult).where(PhysicsResult.job_id == job_id)
        )
        return list(result.scalars().all())

    def _build_data_origin(self, params: dict[str, Any]) -> dict[str, Any]:
        document_ids = params.get("document_ids") or []
        dataset_mode = params.get("dataset_mode")
        external_data = params.get("external_data") or {}
        road_type = params.get("road_type")
        future_growth = params.get("future_growth_pct")
        peak_timings = params.get("peak_timings") or []
        peak_time_ranges = params.get("peak_time_ranges") or []

        if dataset_mode:
            mode = dataset_mode
        elif external_data:
            mode = "external"
        elif document_ids:
            mode = "observed"
        else:
            mode = "synthetic"

        sources = ["OSM"]
        sources.extend([f"document:{doc_id}" for doc_id in document_ids])
        for source in external_data.get("sources", []):
            sources.append(f"external:{source}")

        assumptions = []
        if mode == "synthetic":
            assumptions = [
                "Synthetic peak-hour demand derived from corridor class and radius",
                "Weather assumed clear/dry (typical urban conditions)",
                "Seasonality and special events not included unless provided",
            ]
        if road_type:
            assumptions.append(f"Road environment tagged as {road_type}")
        if peak_timings:
            assumptions.append(f"Peak timing windows: {', '.join(peak_timings)}")
        if peak_time_ranges:
            ranges = []
            for entry in peak_time_ranges:
                if not isinstance(entry, dict):
                    continue
                start = entry.get("start")
                end = entry.get("end")
                if start and end:
                    ranges.append(f"{start}-{end}")
            if ranges:
                assumptions.append(f"Custom peak windows: {', '.join(ranges)}")
        if future_growth is not None:
            assumptions.append(f"Future growth factor: {future_growth}% per year")
        if external_data.get("fetched_at"):
            assumptions.append(f"External snapshot timestamp: {external_data.get('fetched_at')}")

        return {
            "mode": mode,
            "sources": sources,
            "assumptions": assumptions,
        }

    def _compute_before_metrics(
        self,
        params: dict[str, Any],
        links: list[CorridorLink],
        physics_results: list[PhysicsResult],
        sumo_run: dict[str, Any] | None = None,
        sumo_config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        radius_m = params.get("radius_m", 2500)

        # Prefer SUMO baseline metrics when available (dynamic + location-specific).
        if isinstance(sumo_run, dict) and sumo_run.get("success") and sumo_config:
            duration_sec = int(sumo_config.get("duration_sec") or 3600)
            hours = max(1e-6, duration_sec / 3600)
            completed_trips = float(sumo_run.get("completed_trips") or 0.0)
            throughput_vph = int(round(float(sumo_run.get("throughput_vph") or (completed_trips / hours))))

            avg_delay = float(sumo_run.get("avg_delay_sec") or 0.0)
            avg_trip_duration = float(sumo_run.get("avg_trip_duration_sec") or 0.0)
            los = str(sumo_run.get("los_grade") or "N/A")

            # We still use LWR queue lengths for spatially grounded queue estimates.
            queue_lengths = [float(p.queue_length_m) for p in physics_results if p.queue_length_m is not None]
            avg_queue_m = mean(queue_lengths) if queue_lengths else max(50.0, float(radius_m) * 0.08)

            congestion_index = sumo_run.get("congestion_index")
            try:
                congestion_index_val = float(congestion_index) if congestion_index is not None else None
            except Exception:
                congestion_index_val = None

            v_c_ratio = 0.9
            if congestion_index_val is not None:
                # Map congestion index (0-1) to a loose v/c estimate for LOS display.
                v_c_ratio = max(0.45, min(1.25, 0.55 + congestion_index_val * 0.9))

            return {
                "delay_sec": round(avg_delay, 1),
                "queue_m": round(avg_queue_m, 1),
                "v_c_ratio": round(v_c_ratio, 2),
                "los": los if los != "N/A" else self._los_from_vc(v_c_ratio),
                "throughput_vph": throughput_vph,
                "travel_time_sec": round(avg_trip_duration, 1) if avg_trip_duration else None,
                "avg_wave_speed": round(mean([float(p.wave_speed) for p in physics_results if p.wave_speed is not None]), 1)
                if any(p.wave_speed is not None for p in physics_results)
                else None,
            }

        queue_lengths = [float(p.queue_length_m) for p in physics_results if p.queue_length_m is not None]
        wave_speeds = [float(p.wave_speed) for p in physics_results if p.wave_speed is not None]
        capacities = [int(l.capacity_vph) for l in links if l.capacity_vph]
        aadts = [int(l.current_aadt) for l in links if l.current_aadt]
        free_speeds = [int(l.free_flow_speed) for l in links if l.free_flow_speed]
        external_speed = None
        external_data = params.get("external_data") or {}
        if isinstance(external_data, dict):
            external_speed = external_data.get("avg_speed_kph")

        avg_queue_m = mean(queue_lengths) if queue_lengths else max(50.0, radius_m * 0.08)
        if free_speeds and external_speed:
            avg_speed_kmh = (mean(free_speeds) + float(external_speed)) / 2
        elif free_speeds:
            avg_speed_kmh = mean(free_speeds)
        elif external_speed:
            avg_speed_kmh = float(external_speed)
        else:
            avg_speed_kmh = 30.0
        avg_delay_sec = max(20.0, (avg_queue_m / (avg_speed_kmh * 1000 / 3600)) * 1.2)

        throughput_vph = int(mean(capacities)) if capacities else int(1800 + radius_m * 0.25)

        v_c_ratio = None
        if capacities and aadts:
            ratios = [a / c for a, c in zip(aadts[: len(capacities)], capacities) if c]
            if ratios:
                v_c_ratio = round(mean(ratios), 2)
        if v_c_ratio is None:
            v_c_ratio = 0.9

        los = self._los_from_vc(v_c_ratio)
        travel_time_sec = avg_delay_sec + (radius_m / (avg_speed_kmh * 1000 / 3600))

        return {
            "delay_sec": round(avg_delay_sec, 1),
            "queue_m": round(avg_queue_m, 1),
            "v_c_ratio": round(v_c_ratio, 2),
            "los": los,
            "throughput_vph": throughput_vph,
            "travel_time_sec": round(travel_time_sec, 1),
            "avg_wave_speed": round(mean(wave_speeds), 1) if wave_speeds else None,
        }

    def _compute_after_metrics(
        self,
        before_metrics: dict[str, Any],
        sumo_run: dict[str, Any] | None = None,
        sumo_config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        # Prefer SUMO scenario metrics when available.
        if isinstance(sumo_run, dict) and sumo_run.get("success") and sumo_config:
            duration_sec = int(sumo_config.get("duration_sec") or 3600)
            hours = max(1e-6, duration_sec / 3600)
            completed_trips = float(sumo_run.get("completed_trips") or 0.0)
            throughput_vph = int(round(float(sumo_run.get("throughput_vph") or (completed_trips / hours))))

            avg_delay = float(sumo_run.get("avg_delay_sec") or 0.0)
            avg_trip_duration = float(sumo_run.get("avg_trip_duration_sec") or 0.0)
            los = str(sumo_run.get("los_grade") or "N/A")

            # Queue estimate: scale baseline queue by delay reduction (keeps spatial context).
            queue_before = float(before_metrics.get("queue_m") or 0.0)
            delay_before = float(before_metrics.get("delay_sec") or 0.0)
            queue_m = queue_before
            if delay_before > 0:
                queue_m = max(10.0, queue_before * (avg_delay / delay_before))

            congestion_index = sumo_run.get("congestion_index")
            try:
                congestion_index_val = float(congestion_index) if congestion_index is not None else None
            except Exception:
                congestion_index_val = None

            v_c_ratio = float(before_metrics.get("v_c_ratio") or 0.9)
            if congestion_index_val is not None:
                v_c_ratio = max(0.4, min(1.2, 0.55 + congestion_index_val * 0.85))

            return {
                "delay_sec": round(avg_delay, 1),
                "queue_m": round(queue_m, 1),
                "v_c_ratio": round(v_c_ratio, 2),
                "los": los if los != "N/A" else self._los_from_vc(v_c_ratio),
                "throughput_vph": throughput_vph,
                "travel_time_sec": round(avg_trip_duration, 1) if avg_trip_duration else None,
            }

        delay = before_metrics.get("delay_sec") or 0
        queue = before_metrics.get("queue_m") or 0
        vc = before_metrics.get("v_c_ratio") or 0.9
        throughput = before_metrics.get("throughput_vph") or 1800
        travel = before_metrics.get("travel_time_sec") or 0

        delay_reduction = 0.35
        queue_reduction = 0.30
        vc_reduction = 0.15
        throughput_gain = 0.25

        after_delay = max(5.0, delay * (1 - delay_reduction))
        after_queue = max(10.0, queue * (1 - queue_reduction))
        after_vc = max(0.4, vc * (1 - vc_reduction))
        after_throughput = int(throughput * (1 + throughput_gain))
        after_travel = max(10.0, travel * (1 - delay_reduction))

        return {
            "delay_sec": round(after_delay, 1),
            "queue_m": round(after_queue, 1),
            "v_c_ratio": round(after_vc, 2),
            "los": self._los_from_vc(after_vc),
            "throughput_vph": after_throughput,
            "travel_time_sec": round(after_travel, 1),
        }

    def _compute_impact_summary(
        self, before_metrics: dict[str, Any], after_metrics: dict[str, Any]
    ) -> dict[str, Any]:
        delay_before = before_metrics.get("delay_sec") or 1
        delay_after = after_metrics.get("delay_sec") or delay_before
        queue_before = before_metrics.get("queue_m") or 1
        queue_after = after_metrics.get("queue_m") or queue_before
        throughput_before = before_metrics.get("throughput_vph") or 1
        throughput_after = after_metrics.get("throughput_vph") or throughput_before

        delay_reduction = max(0.0, (delay_before - delay_after) / delay_before * 100)
        queue_reduction = max(0.0, (queue_before - queue_after) / queue_before * 100)
        throughput_gain = max(0.0, (throughput_after - throughput_before) / throughput_before * 100)

        return {
            "delay_reduction_pct": round(delay_reduction, 1),
            "queue_reduction_pct": round(queue_reduction, 1),
            "throughput_gain_pct": round(throughput_gain, 1),
            "accident_reduction_pct": 45,
        }

    def _compute_accident_risk_points(
        self,
        params: dict[str, Any],
        junctions: list[CorridorJunction],
        links: list[CorridorLink],
        physics_results: list[PhysicsResult],
        accident_reduction_pct: float,
        cap: int | None = None,
    ) -> tuple[list[dict[str, Any]], bool]:
        def _severity_for_score(score: float) -> tuple[str, str]:
            if score >= 0.75:
                return "lethal", "high"
            if score >= 0.55:
                return "lethal_at_high_speed", "medium"
            return "non_lethal", "low"

        points = []
        truncated = False
        if not junctions:
            lat = params.get("lat", 0)
            lon = params.get("lon", 0)
            for i in range(5):
                before_risk = 0.6 + i * 0.05
                after_risk = max(0.1, before_risk * (1 - accident_reduction_pct / 100))
                _, before_severity = _severity_for_score(before_risk)
                _, after_severity = _severity_for_score(after_risk)
                points.append({
                    "id": f"SYN-{i+1}",
                    "lat": lat + (i - 2) * 0.001,
                    "lon": lon + (2 - i) * 0.001,
                    "classification": "lethal_at_high_speed" if i % 2 == 0 else "non_lethal",
                    "severity": before_severity,
                    "before_severity": before_severity,
                    "after_severity": after_severity,
                    "at_risk_users": ["pedestrians", "cyclists"],
                    "before_risk": before_risk,
                    "after_risk": after_risk,
                    "reduction_pct": accident_reduction_pct,
                    "evidence": ["Synthetic baseline"],
                })
            return points, False

        # Build link risk map by junction
        critical_links = {p.link_id for p in physics_results if p.wave_speed is not None and p.wave_speed < -15}
        link_by_from = {l.from_junction: l for l in links}

        for junction in junctions:
            try:
                from geoalchemy2.shape import to_shape

                shape = to_shape(junction.location)
                lat = float(shape.y)
                lon = float(shape.x)
            except Exception:
                continue

            score = 0.3
            evidence = []
            if not junction.control_type or junction.control_type in {"uncontrolled", "yield"}:
                score += 0.2
                evidence.append("Uncontrolled or yield control")
            if junction.lane_count and junction.lane_count >= 4:
                score += 0.2
                evidence.append("High lane count")
            if junction.junction_type in {"4-way", "cross"}:
                score += 0.1
                evidence.append("Multi-leg conflict")
            if junction.nearby_institutions:
                score += 0.15
                evidence.append("Nearby sensitive land use")

            link = link_by_from.get(junction.id)
            if link and link.id in critical_links:
                score += 0.15
                evidence.append("Critical shockwave segment")

            score = min(score, 0.95)

            classification, severity = _severity_for_score(score)
            after_risk = round(score * (1 - accident_reduction_pct / 100), 2)
            _, after_severity = _severity_for_score(after_risk)

            at_risk = ["pedestrians", "cyclists"]
            if classification != "non_lethal":
                at_risk.append("motorists")

            points.append({
                "id": f"J-{junction.id}",
                "lat": lat,
                "lon": lon,
                "classification": classification,
                "severity": severity,
                "before_severity": severity,
                "after_severity": after_severity,
                "at_risk_users": at_risk,
                "before_risk": round(score, 2),
                "after_risk": after_risk,
                "reduction_pct": accident_reduction_pct,
                "evidence": evidence or ["Baseline risk factors"],
            })

        if cap and cap > 0 and len(points) > cap:
            points = sorted(points, key=lambda p: p.get("before_risk", 0), reverse=True)[:cap]
            truncated = True
        else:
            points = sorted(points, key=lambda p: p.get("before_risk", 0), reverse=True)

        return points, truncated

    def _build_recommendations(
        self,
        report: GeneratedReport | None,
        before_metrics: dict[str, Any],
        after_metrics: dict[str, Any],
        accident_points: list[dict[str, Any]],
    ) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
        raw_recs = report.recommendations if report and report.recommendations else []

        if not raw_recs:
            raw_recs = [
                {
                    "id": "R1",
                    "title": "Adaptive Signal Coordination",
                    "type": "efficiency",
                    "priority": "high",
                    "description": "Synchronize signal timing to build a 30s green wave across the corridor.",
                    "benefit": "Reduce delay by 30-40%",
                },
                {
                    "id": "R2",
                    "title": "Protected Pedestrian Crossings",
                    "type": "safety",
                    "priority": "critical",
                    "description": "Add pedestrian refuge islands and leading pedestrian intervals.",
                    "benefit": "Cut conflict points for vulnerable users",
                },
                {
                    "id": "R3",
                    "title": "Compact Geometry + Channelization",
                    "type": "geometry",
                    "priority": "medium",
                    "description": "Use curb extensions and channelized turns to reduce crossing distances.",
                    "benefit": "Improve safety while sustaining throughput",
                },
            ]

        formatted = self.recommendation_formatter.format(raw_recs)
        detailed = [rec.to_dict() for rec in formatted.by_priority()]

        throughput = []
        safety = []
        balanced = []

        for rec in formatted.recommendations:
            if rec.rec_type in {RecommendationType.EFFICIENCY, RecommendationType.SIGNALING, RecommendationType.CAPACITY}:
                throughput.append(rec.to_dict())
            elif rec.rec_type in {RecommendationType.SAFETY, RecommendationType.PEDESTRIAN}:
                safety.append(rec.to_dict())
            else:
                balanced.append(rec.to_dict())

        if not throughput and detailed:
            throughput = detailed[:2]
        if not safety and detailed:
            safety = detailed[:2]
        if not balanced and detailed:
            balanced = detailed[:2]

        return {
            "throughput": throughput,
            "safety": safety,
            "balanced": balanced,
        }, detailed

    def _select_sumo_runs(
        self,
        sumo_scenarios: dict[str, Any] | None,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str]:
        """
        Return (baseline_run, selected_run, selected_key) from stored SUMO scenarios.

        The payload is written by the agent tool (ToolRouter) into job.input_params.
        """
        if not sumo_scenarios or not isinstance(sumo_scenarios, dict):
            return None, None, "balanced"

        aliases = {
            "max_throughput": "throughput",
            "max_safety": "safety",
        }

        def _norm(value: object) -> str:
            key = str(value or "").strip().lower()
            return aliases.get(key, key)

        runs = sumo_scenarios.get("runs")
        if not isinstance(runs, list):
            return None, None, "balanced"

        baseline = next(
            (r for r in runs if isinstance(r, dict) and r.get("scenario") == "baseline" and r.get("success")),
            None,
        )
        selected_key = _norm(sumo_scenarios.get("selected") or "balanced")
        selected = next(
            (
                r
                for r in runs
                if isinstance(r, dict)
                and _norm(r.get("scenario")) == selected_key
                and r.get("success")
            ),
            None,
        )
        return baseline, (selected or baseline), selected_key

    def _build_poi_summary(self, junctions: list[CorridorJunction]) -> dict[str, Any]:
        """Aggregate POIs (currently institutions) discovered near junctions."""
        poi_by_id: dict[str, dict[str, Any]] = {}
        counts: dict[str, int] = {}
        category_counts: dict[str, int] = {}

        for junction in junctions:
            nearby = junction.nearby_institutions
            if not nearby:
                continue
            if not isinstance(nearby, list):
                continue
            for inst in nearby:
                if not isinstance(inst, dict):
                    continue
                osm_id = inst.get("osm_id")
                inst_type = str(inst.get("type") or "unknown")
                inst_category = str(inst.get("category") or "amenity")
                key = f"{osm_id}:{inst_type}"
                if key not in poi_by_id:
                    poi_by_id[key] = inst
                    counts[inst_type] = counts.get(inst_type, 0) + 1
                    category_counts[inst_category] = category_counts.get(inst_category, 0) + 1

        types = sorted(
            [{"type": t, "count": c} for t, c in counts.items()],
            key=lambda x: x["count"],
            reverse=True,
        )

        assumed_impacts: list[str] = []
        if counts.get("school") or counts.get("kindergarten"):
            assumed_impacts.append("School-zone pedestrian surges during morning and afternoon peaks")
        if counts.get("hospital") or counts.get("clinic"):
            assumed_impacts.append("Emergency access + frequent pick-up/drop-off friction near hospitals/clinics")
        if counts.get("college") or counts.get("university"):
            assumed_impacts.append("Student peaks aligned with class start/end windows")
        if counts.get("bus_station") or counts.get("station") or counts.get("tram_stop"):
            assumed_impacts.append("Transit hubs drive recurring peak arrivals + turning friction")
        if counts.get("mall") or counts.get("supermarket") or counts.get("department_store") or counts.get("marketplace"):
            assumed_impacts.append("Retail anchors create weekend/evening demand spikes")
        if counts.get("park") or counts.get("stadium") or counts.get("sports_centre"):
            assumed_impacts.append("Leisure venues add event-based pedestrian surges")
        if counts.get("parking") or counts.get("parking_entrance"):
            assumed_impacts.append("Parking access points increase weaving + curbside friction")

        return {
            "total_pois": len(poi_by_id),
            "types": types,
            "categories": sorted(
                [{"category": t, "count": c} for t, c in category_counts.items()],
                key=lambda x: x["count"],
                reverse=True,
            ),
            "examples": list(poi_by_id.values())[:10],
            "assumed_impacts": assumed_impacts,
        }

    def _build_corridor_svg(self, links: list[CorridorLink], params: dict[str, Any]) -> dict[str, Any] | None:
        try:
            lat = params.get("lat")
            lon = params.get("lon")
            if lat is None or lon is None:
                return None
            render = render_corridor_svg(links, float(lat), float(lon))
            if not render:
                return None
            return {
                "svg": render.svg,
                "link_count": render.link_count,
                "width_m": round(render.width_m, 1),
                "height_m": round(render.height_m, 1),
                "scale": round(render.scale, 3),
            }
        except Exception:
            return None

    def _build_junction_inventory(self, junctions: list[CorridorJunction]) -> list[dict[str, Any]]:
        inventory = []
        for junction in junctions:
            lat = None
            lon = None
            try:
                shape = to_shape(junction.location)
                lat = float(shape.y)
                lon = float(shape.x)
            except Exception:
                pass
            inventory.append({
                "junction_id": junction.id,
                "osm_node_id": junction.osm_node_id,
                "junction_type": junction.junction_type or "unknown",
                "control_type": junction.control_type or "unspecified",
                "lane_count": junction.lane_count or 0,
                "lat": lat,
                "lon": lon,
            })
        return inventory

    def _build_link_inventory(self, links: list[CorridorLink]) -> list[dict[str, Any]]:
        inventory = []
        for link in links:
            inventory.append({
                "link_id": link.id,
                "from_junction": link.from_junction,
                "to_junction": link.to_junction,
                "length_m": round(link.length_m or 0, 1),
                "lanes": link.lane_count or 0,
                "highway_type": link.highway_type or "unknown",
                "speed_kph": round((link.free_flow_speed or 0) * 3.6, 1) if link.free_flow_speed else None,
            })
        return inventory

    def _build_design_matches(
        self,
        selection_summary: dict[str, Any],
        junctions: list[CorridorJunction],
        links: list[CorridorLink],
        sumo_run: dict[str, Any] | None,
        sumo_config: dict[str, Any] | None,
        country: str,
        traffic_side: str,
    ) -> list[dict[str, Any]]:
        try:
            matcher = JunctionMatcher(
                country=country or None,
                traffic_side=(traffic_side if traffic_side in {"left", "right"} else None),
            )
        except Exception:
            return []

        nearest = selection_summary.get("nearest_junction") if isinstance(selection_summary, dict) else None
        if not nearest:
            return []

        junction_id = nearest.get("junction_id")
        if not junction_id:
            return []

        junction = next((j for j in junctions if j.id == junction_id), None)
        if not junction:
            return []

        incoming = [l for l in links if l.to_junction == junction.id]
        outgoing = [l for l in links if l.from_junction == junction.id]
        approach_count = max(3, len(incoming) + len(outgoing))

        avg_speed = None
        speeds = [l.free_flow_speed for l in incoming + outgoing if l.free_flow_speed]
        if speeds:
            avg_speed = round(mean(speeds) * 3.6)
        elif sumo_run:
            try:
                avg_speed = round(float(sumo_run.get("avg_speed_kph") or 40))
            except Exception:
                avg_speed = 40
        else:
            avg_speed = 40

        peak_vph = None
        if sumo_run:
            try:
                duration_sec = float((sumo_config or {}).get("duration_sec") or 3600)
            except Exception:
                duration_sec = 3600
            try:
                completed = float(sumo_run.get("completed_trips") or 0)
            except Exception:
                completed = 0
            if duration_sec > 0:
                peak_vph = int(round(completed / (duration_sec / 3600)))

        conditions = MatchingConditions(
            volume_vph=peak_vph or 1200,
            peak_volume_vph=peak_vph,
            approaches=approach_count,
            speed_kph=avg_speed or 40,
            high_pedestrian_priority=any(
                inst.get("type") in {"school", "hospital", "clinic"}
                for j in junctions
                for inst in (j.nearby_institutions or [])
                if isinstance(inst, dict)
            ),
        )

        matches = matcher.find_matches(conditions, top_n=3)
        results = []
        for match in matches:
            design = match.design
            modifications = getattr(match, "modifications_needed", None)
            if modifications is None:
                modifications = getattr(match, "modifications", None)
            if not isinstance(modifications, list):
                modifications = []
            results.append({
                "design_id": design.id,
                "name": design.name,
                "category": design.category.value,
                "geometry_type": design.geometry_type.value,
                "match_score": round(match.match_score, 3),
                "reasons": match.match_reasons,
                "modifications": modifications,
                "dimensions": design.dimensions.to_dict() if design.dimensions else None,
                "capacity": design.capacity.to_dict() if design.capacity else None,
                "irc_compliance": design.irc_compliance.to_dict() if design.irc_compliance else None,
                "pedestrian_facilities": [p.to_dict() for p in design.pedestrian_facilities],
            })
        return results

    def _estimate_accident_reduction(self, selected_scenario: str, poi_summary: dict[str, Any]) -> int:
        """Heuristic accident reduction estimate driven by the chosen priority + sensitive POIs."""
        scenario = (selected_scenario or "balanced").lower().strip()
        base = {
            "max_safety": 58,
            "safety": 58,
            "balanced": 45,
            "max_throughput": 28,
            "throughput": 28,
            "baseline": 0,
        }.get(scenario, 45)

        poi_types = {t.get("type") for t in (poi_summary.get("types") or []) if isinstance(t, dict)}
        if {"school", "kindergarten"} & poi_types:
            base += 6
        if {"hospital", "clinic"} & poi_types:
            base += 4
        if {"bus_station", "station", "tram_stop"} & poi_types:
            base += 3
        if {"marketplace", "mall", "supermarket", "department_store"} & poi_types:
            base += 2

        return int(max(0, min(base, 72)))

    def _build_selection_summary(
        self,
        params: dict[str, Any],
        junctions: list[CorridorJunction],
        links: list[CorridorLink],
        physics_results: list[PhysicsResult],
    ) -> dict[str, Any]:
        """Summarize what was selected + which junction/links were prioritized."""
        center_lat = params.get("lat")
        center_lon = params.get("lon")

        nearest = None
        nearest_distance_m = None

        if center_lat is not None and center_lon is not None and junctions:
            try:
                from geoalchemy2.shape import to_shape
                from app.application.services.osm_parser import haversine_distance

                best = None
                best_dist = None
                for junction in junctions:
                    try:
                        shape = to_shape(junction.location)
                        lat = float(shape.y)
                        lon = float(shape.x)
                    except Exception:
                        continue
                    dist = haversine_distance(float(center_lat), float(center_lon), lat, lon)
                    if best_dist is None or dist < best_dist:
                        best_dist = dist
                        best = junction
                nearest = best
                nearest_distance_m = round(best_dist, 1) if best_dist is not None else None
            except Exception:
                nearest = None
                nearest_distance_m = None

        selected_junction_id = nearest.id if nearest is not None else None
        connected_links = []
        if selected_junction_id is not None:
            connected_links = [
                l.id for l in links if l.from_junction == selected_junction_id or l.to_junction == selected_junction_id
            ][:20]

        critical_link_ids = [
            int(p.link_id) for p in sorted(
                [p for p in physics_results if p.wave_speed is not None and p.wave_speed < -15],
                key=lambda p: float(p.wave_speed or 0),
            )
        ][:15]

        return {
            "center": {
                "lat": center_lat,
                "lon": center_lon,
                "radius_m": params.get("radius_m"),
            },
            "nearest_junction": {
                "junction_id": selected_junction_id,
                "distance_m": nearest_distance_m,
                "control_type": getattr(nearest, "control_type", None) if nearest is not None else None,
                "junction_type": getattr(nearest, "junction_type", None) if nearest is not None else None,
            } if selected_junction_id is not None else None,
            "connected_links": connected_links,
            "critical_links": critical_link_ids,
        }

    def _build_study_objectives(self, params: dict[str, Any], selected_scenario: str) -> list[str]:
        notes = params.get("analysis_notes") or ""
        objectives = [
            "Reduce corridor delay and queue formation at critical junctions.",
            "Improve safety outcomes for vulnerable road users.",
            "Maintain or improve throughput during peak demand.",
        ]
        scenario = (selected_scenario or "balanced").lower().strip()
        if scenario in {"max_safety", "safety"}:
            objectives.insert(0, "Prioritize safety-first design decisions over throughput.")
        if scenario in {"max_throughput", "throughput"}:
            objectives.insert(0, "Prioritize throughput and travel time reliability.")
        if notes:
            objectives.append(f"User notes: {notes}")
        return objectives

    def _build_scope_limitations(self, params: dict[str, Any], engine_status: dict[str, Any]) -> list[str]:
        limitations = []
        dataset_mode = params.get("dataset_mode")
        if dataset_mode == "synthetic":
            limitations.append("Synthetic demand used where observed counts were unavailable.")
        if not params.get("document_ids"):
            limitations.append("No uploaded observed datasets were provided.")
        if not params.get("external_data"):
            limitations.append("No external snapshot was available at runtime.")
        if engine_status.get("sumo") in {"failed", "not_configured"}:
            limitations.append("SUMO scenario results not available; fallback heuristics applied.")
        if engine_status.get("physics") in {"not_run"}:
            limitations.append("Physics engine results missing; shockwave risk may be understated.")
        return limitations

    def _build_scenario_design(
        self,
        params: dict[str, Any],
        sumo_scenarios: dict[str, Any] | None,
        selected_key: str,
    ) -> list[dict[str, Any]]:
        designs = []
        aliases = {
            "max_throughput": "throughput",
            "max_safety": "safety",
        }

        def _norm(value: object) -> str:
            key = str(value or "").strip().lower()
            return aliases.get(key, key)

        scenarios = [
            ("baseline", "Baseline", "Existing corridor geometry with current controls."),
            ("safety", "Safety", "Prioritizes pedestrian protection and conflict reduction."),
            ("throughput", "Throughput", "Prioritizes vehicle flow and throughput."),
            ("balanced", "Balanced", "Balances safety and throughput objectives."),
        ]
        for key, label, rationale in scenarios:
            designs.append({
                "scenario": key,
                "label": label,
                "rationale": rationale,
                "selected": key == _norm(selected_key or "balanced"),
            })
        if sumo_scenarios and isinstance(sumo_scenarios, dict):
            selected = sumo_scenarios.get("selected")
            if selected:
                designs.append({
                    "scenario": "selected",
                    "label": "Chosen Design",
                    "rationale": f"Selected scenario based on KPI balance and objectives: {_norm(selected)}.",
                    "selected": True,
                })
        return designs

    def _build_stakeholder_impacts(self, poi_summary: dict[str, Any]) -> list[str]:
        impacts = [
            "Pedestrians: crossing safety improvements and shorter exposure time.",
            "Transit: improved bus reliability via reduced queuing at stops.",
            "Emergency vehicles: clearer approach paths and reduced conflict points.",
        ]
        poi_types = {t.get("type") for t in (poi_summary.get("types") or []) if isinstance(t, dict)}
        if {"school", "kindergarten"} & poi_types:
            impacts.append("School zones: reduced crossing conflicts during morning/afternoon peaks.")
        if {"hospital", "clinic"} & poi_types:
            impacts.append("Healthcare access: improved response time for emergency ingress/egress.")
        if {"marketplace", "mall", "supermarket"} & poi_types:
            impacts.append("Retail zones: reduced curbside friction and safer pedestrian movements.")
        return impacts

    def _build_monitoring_plan(self, validation_plan: dict[str, Any]) -> list[str]:
        phases = validation_plan.get("phases") if isinstance(validation_plan, dict) else None
        if not phases:
            return [
                "Monitor queue length, delay, and near-miss events weekly for 30 days.",
                "Re-tune signal timing if LOS degrades below target.",
            ]
        plan = []
        for phase in phases:
            if not isinstance(phase, dict):
                continue
            name = phase.get("name", "Phase")
            start = phase.get("start_day")
            end = phase.get("end_day")
            plan.append(f"{name}: Monitor KPIs from day {start} to {end}.")
        return plan

    def _build_sensitivity_analysis(self, params: dict[str, Any]) -> list[str]:
        growth = params.get("future_growth_pct")
        results = []
        if isinstance(growth, (int, float)):
            results.append(f"Growth stress: +{growth}% annual vehicle growth applied.")
            results.append("If growth exceeds inputs, queues may rise non-linearly at critical junctions.")
        else:
            results.append("Growth stress: default 5% annual growth assumed.")
        return results

    def _build_uncertainty_notes(self, params: dict[str, Any], engine_status: dict[str, Any]) -> list[str]:
        notes = []
        dataset_mode = params.get("dataset_mode")
        if dataset_mode == "synthetic":
            notes.append("Demand volumes are modeled; confidence improves with observed counts.")
        if engine_status.get("sumo") == "computed":
            notes.append("SUMO results reflect stochastic variability; consider repeated runs for variance.")
        return notes

    def _infer_design_type(
        self,
        recommendation_sets: dict[str, list[dict[str, Any]]],
        accident_points: list[dict[str, Any]],
    ) -> str:
        if any(p.get("classification") == "lethal" for p in accident_points):
            return "roundabout"
        if recommendation_sets.get("throughput"):
            return "signal"
        return "signal"

    def _map_junction_type_to_report_design(self, junction_type: str) -> str | None:
        """
        Map DesignAlternative.junction_type (enum-style string) to ReportData design_type tokens.
        """
        jt = (junction_type or "").strip().upper()
        if not jt:
            return None
        if jt.startswith("SIGNAL_"):
            return "signal"
        if jt == "DDI":
            return "ddi"
        if jt == "TURBO_ROUNDABOUT":
            return "turbo"
        if "ROUNDABOUT" in jt:
            return "roundabout"
        if jt == "SPUI":
            return "spui"
        if jt in {"CFI", "MUT", "RCUT", "ECHELON", "BOWTIE", "JUGHANDLE", "GRADE_SEPARATED"}:
            return jt.lower()
        return None

    def _build_data_completeness(self, *, params: dict[str, Any]) -> dict[str, Any]:
        """
        Reader-facing block: what inputs were provided, what's missing, and which subsystems used what.
        """
        provided: list[dict[str, Any]] = []
        missing: list[dict[str, str]] = []

        def add_provided(label: str, value: Any) -> None:
            if value is None:
                return
            if isinstance(value, str) and not value.strip():
                return
            provided.append({"label": label, "value": value})

        add_provided("Location label", params.get("location_label") or params.get("location_name"))
        add_provided("Latitude", params.get("lat"))
        add_provided("Longitude", params.get("lon"))
        add_provided("Analysis radius (m)", params.get("radius_m"))
        add_provided("Road environment", params.get("road_type"))
        add_provided("Future growth (%)", params.get("growth_pct"))
        add_provided("State code (RTO)", params.get("state_code"))
        add_provided("Country", params.get("country"))
        add_provided("Traffic side", params.get("traffic_side"))
        add_provided("Notes", params.get("notes"))

        def add_missing(label: str, why: str) -> None:
            missing.append({"label": label, "why": why})

        if not params.get("turning_movements"):
            add_missing("Turning movement counts (TMC)", "Calibrates approach demand splits and phase requirements.")
        if not params.get("aadt") and not params.get("dhv"):
            add_missing("Traffic volumes (AADT/DHV)", "Required for credible demand scaling and LOS calculations.")
        if not params.get("signal_timings"):
            add_missing("Existing signal timings (if signalized)", "Improves baseline calibration and optimisation.")
        if not params.get("lane_widths"):
            add_missing("Lane widths / kerb-to-kerb widths", "Needed for IFC-grade geometry and accurate takeoff.")
        if not params.get("crash_history"):
            add_missing("Crash history", "Improves safety baseline and conflict-to-crash calibration.")
        if not params.get("row_constraints"):
            add_missing("Right-of-way constraints", "Determines feasibility of high-footprint alternatives.")
        if not params.get("utilities"):
            add_missing("Utility conflicts", "Major driver of cost, schedule, and construction phasing.")

        trust_scores = {
            "osm_network": 0.85,
            "user_uploads": 0.9 if params.get("uploaded_documents") else 0.6,
            "inferred_defaults": 0.7,
        }
        used_by = [
            {"input": "lat/lon/radius", "used_by": ["OSM network extraction", "Existing geometry drawing", "SUMO network build"]},
            {"input": "traffic_side/state_code", "used_by": ["Vehicle mix defaults", "Cost multipliers", "Design standards defaults"]},
            {"input": "growth_pct", "used_by": ["Demand scaling", "Sensitivity notes"]},
            {"input": "notes/uploads", "used_by": ["Assumptions extraction", "Constraints and phasing narrative"]},
        ]

        return {
            "provided": provided,
            "missing": missing,
            "trust_scores": trust_scores,
            "used_by": used_by,
        }

    def _build_drawing_sets(
        self,
        geometry_svgs: dict[str, Any] | None,
        *,
        job_id: str,
    ) -> list[dict[str, Any]]:
        """
        Convert stored SVG keys into a structured list for the report/UI.
        Naming conventions:
          - J{id}_existing_osm
          - J{id}_{design_family_slug}
        """
        if not isinstance(geometry_svgs, dict) or not geometry_svgs:
            return []

        drawings: list[dict[str, Any]] = []
        for key in sorted(k for k in geometry_svgs.keys() if isinstance(k, str)):
            if key.endswith("_existing_osm"):
                drawings.append(
                    {
                        "key": key,
                        "drawing_type": "existing_plan_view",
                        "source": "OSM (corridor links)",
                        "support_level": "OSM_ALIGNED",
                        "dxf_url": f"/api/v1/results/{job_id}/dxf/{key}",
                    }
                )
                continue

            parts = key.split("_")
            design_slug = parts[-1] if len(parts) >= 2 else None
            if not design_slug:
                continue
            drawings.append(
                {
                    "key": key,
                    "drawing_type": "proposed_plan_view",
                    "design_family": design_slug,
                    "support_level": "PARAMETRIC" if design_slug in {"ddi", "signal", "turbo", "roundabout", "spui"} else "SVG_ONLY",
                    "dxf_url": f"/api/v1/results/{job_id}/dxf/{key}",
                }
            )
        return drawings

    def _lookup_design_library(self, design_type: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Retrieve supporting manual excerpts for the selected design type."""
        try:
            from app.application.services.design_library import get_design_library

            road_type = params.get("road_type") or ""
            query = f"{design_type} intersection {road_type} safety throughput"
            library = get_design_library()
            hits = library.search(query, top_k=6)
            return [hit.to_dict() for hit in hits]
        except Exception:
            return []

    def _resolve_support_context(
        self,
        *,
        design_alternatives: list[dict[str, Any]],
        sumo_run: dict[str, Any] | None,
    ) -> dict[str, Any]:
        support_level = None
        mutation_mode = None
        design_name = None
        if design_alternatives:
            ranked = sorted(
                design_alternatives,
                key=lambda item: float(item.get("composite_score") or -1.0),
                reverse=True,
            )
            top = ranked[0]
            meta = top.get("design_metadata") if isinstance(top.get("design_metadata"), dict) else {}
            support_level = str(meta.get("support_level") or "").strip() or None
            sumo_results = top.get("sumo_results") if isinstance(top.get("sumo_results"), dict) else {}
            mutation_mode = str(meta.get("mutation_mode") or sumo_results.get("mutation_mode") or "").strip() or None
            design_name = str(meta.get("display_name") or top.get("junction_type") or "").strip() or None

        if not support_level:
            if isinstance(sumo_run, dict) and sumo_run.get("success"):
                support_level = "SUMO_MUTABLE"
            else:
                support_level = "PARAMETRIC_APPROX"

        support_upper = str(support_level).strip().upper()
        evidence_type = (
            "SIMULATED"
            if support_upper == "SUMO_MUTABLE"
            else "ESTIMATED"
            if support_upper == "PARAMETRIC_APPROX"
            else "VISUAL_ONLY"
            if support_upper == "SVG_ONLY"
            else "ESTIMATED"
        )
        return {
            "support_level": support_upper,
            "mutation_mode": mutation_mode,
            "design_name": design_name,
            "evidence_type": evidence_type,
        }

    def _parse_sumo_metrics_payload(self, sumo_run: dict[str, Any] | None) -> dict[str, Any]:
        if not isinstance(sumo_run, dict):
            return {}
        metrics_json = sumo_run.get("metrics_json")
        if isinstance(metrics_json, str) and metrics_json.strip():
            try:
                parsed = json.loads(metrics_json)
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                return {}
        return {}

    def _fidelity_grade(
        self,
        *,
        centerline_coverage_pct: float | None,
        mean_offset_m: float | None,
        fallback_used: bool,
    ) -> str:
        if fallback_used:
            return "F"
        if centerline_coverage_pct is None or mean_offset_m is None:
            return "F"
        if centerline_coverage_pct >= 95 and mean_offset_m <= 2.0:
            return "A"
        if centerline_coverage_pct >= 90 and mean_offset_m <= 3.5:
            return "B"
        if centerline_coverage_pct >= 80 and mean_offset_m <= 6.0:
            return "C"
        return "F"

    def _build_geometry_fidelity(
        self,
        *,
        params: dict[str, Any],
        sumo_run: dict[str, Any] | None,
    ) -> dict[str, Any]:
        run_metrics = self._parse_sumo_metrics_payload(sumo_run)
        requested_mode = str(params.get("geometry_mode") or "osm_radius").strip().lower() or "osm_radius"
        resolved_mode = str((sumo_run or {}).get("geometry_mode") or requested_mode).strip().lower()
        fallback_used = bool((sumo_run or {}).get("geometry_fallback_used") or run_metrics.get("geometry_fallback_used"))
        fallback_reason = (
            (sumo_run or {}).get("geometry_fallback_reason")
            or run_metrics.get("geometry_fallback_reason")
            or None
        )

        centerline_coverage_pct = run_metrics.get("centerline_coverage_pct")
        mean_offset_m = run_metrics.get("mean_offset_m")
        max_offset_m = run_metrics.get("max_offset_m")
        node_snap_rate_pct = run_metrics.get("node_snap_rate_pct")

        def _to_float(value: Any) -> float | None:
            try:
                if value is None:
                    return None
                return float(value)
            except Exception:
                return None

        centerline_coverage_pct = _to_float(centerline_coverage_pct)
        mean_offset_m = _to_float(mean_offset_m)
        max_offset_m = _to_float(max_offset_m)
        node_snap_rate_pct = _to_float(node_snap_rate_pct)

        if centerline_coverage_pct is None:
            if resolved_mode == "geojson_exact" and not fallback_used:
                centerline_coverage_pct = 100.0
            elif resolved_mode in {"geojson_fallback", "osm_radius"}:
                centerline_coverage_pct = 82.0 if not fallback_used else 70.0
        if mean_offset_m is None:
            if resolved_mode == "geojson_exact" and not fallback_used:
                mean_offset_m = 0.5
            elif resolved_mode in {"geojson_fallback", "osm_radius"}:
                mean_offset_m = 4.2 if not fallback_used else 7.0
        if max_offset_m is None and mean_offset_m is not None:
            max_offset_m = round(mean_offset_m * 2.2, 2)
        if node_snap_rate_pct is None:
            if resolved_mode == "geojson_exact" and not fallback_used:
                node_snap_rate_pct = 99.0
            elif resolved_mode in {"geojson_fallback", "osm_radius"}:
                node_snap_rate_pct = 90.0 if not fallback_used else 78.0

        grade = self._fidelity_grade(
            centerline_coverage_pct=centerline_coverage_pct,
            mean_offset_m=mean_offset_m,
            fallback_used=fallback_used,
        )
        return {
            "geometry_mode": resolved_mode,
            "requested_geometry_mode": requested_mode,
            "geometry_fallback_used": fallback_used,
            "geometry_fallback_reason": fallback_reason,
            "centerline_coverage_pct": round(centerline_coverage_pct, 2) if centerline_coverage_pct is not None else None,
            "mean_offset_m": round(mean_offset_m, 2) if mean_offset_m is not None else None,
            "max_offset_m": round(max_offset_m, 2) if max_offset_m is not None else None,
            "node_snap_rate_pct": round(node_snap_rate_pct, 2) if node_snap_rate_pct is not None else None,
            "fidelity_grade": grade,
        }

    def _build_simulation_validity_matrix(
        self,
        *,
        support_context: dict[str, Any],
        evidence_type: str,
        sumo_run: dict[str, Any] | None,
        geometry_fidelity: dict[str, Any],
    ) -> list[dict[str, Any]]:
        sumo_success = bool((sumo_run or {}).get("success"))
        return [
            {
                "component": "Design performance deltas",
                "support_level": support_context.get("support_level"),
                "evidence_type": evidence_type,
                "status": "verified" if evidence_type == "SIMULATED" and sumo_success else "estimated",
                "note": (
                    "Derived from SUMO_MUTABLE scenario run."
                    if evidence_type == "SIMULATED" and sumo_success
                    else "Not produced by mutable simulation; treat as estimate."
                ),
            },
            {
                "component": "Geometry execution path",
                "support_level": support_context.get("support_level"),
                "evidence_type": "SIMULATED" if sumo_success else "ESTIMATED",
                "status": "simulated" if sumo_success else "not_simulated",
                "note": f"mode={geometry_fidelity.get('geometry_mode')} fallback={geometry_fidelity.get('geometry_fallback_used')}",
            },
            {
                "component": "Geometry fidelity",
                "support_level": support_context.get("support_level"),
                "evidence_type": "SIMULATED" if sumo_success else "ESTIMATED",
                "status": geometry_fidelity.get("fidelity_grade"),
                "note": (
                    f"coverage={geometry_fidelity.get('centerline_coverage_pct')}%, "
                    f"mean_offset={geometry_fidelity.get('mean_offset_m')}m"
                ),
            },
            {
                "component": "Knowledge-backed narrative claims",
                "support_level": support_context.get("support_level"),
                "evidence_type": "RAG_DOC",
                "status": "cited",
                "note": "Claims use document chunk/page citations when available.",
            },
        ]

    def _claim_citations(self, library_hits: list[dict[str, Any]], limit: int = 2) -> list[dict[str, Any]]:
        citations: list[dict[str, Any]] = []
        for hit in library_hits[: max(1, limit)]:
            if not isinstance(hit, dict):
                continue
            doc_id = hit.get("doc_id")
            if not doc_id:
                continue
            citations.append(
                {
                    "doc_id": doc_id,
                    "page": hit.get("page"),
                    "chunk_id": hit.get("chunk_id"),
                    "score": hit.get("score"),
                    "excerpt": str(hit.get("excerpt") or "")[:260],
                }
            )
        return citations

    def _build_report_claims(
        self,
        *,
        before_metrics: dict[str, Any],
        after_metrics: dict[str, Any],
        impact_summary: dict[str, Any],
        library_hits: list[dict[str, Any]],
        evidence_type: str,
        geometry_fidelity: dict[str, Any],
    ) -> list[dict[str, Any]]:
        claims: list[dict[str, Any]] = []
        base_citations = self._claim_citations(library_hits, limit=2)

        delay_red = impact_summary.get("delay_reduction_pct")
        if delay_red is not None:
            claims.append(
                {
                    "claim_id": "C-01",
                    "section": "Performance",
                    "claim_text": f"Average delay changed from {before_metrics.get('delay_sec')} s to {after_metrics.get('delay_sec')} s ({delay_red}% reduction).",
                    "claim_type": "metric",
                    "evidence_type": evidence_type,
                    "citations": base_citations,
                }
            )

        queue_red = impact_summary.get("queue_reduction_pct")
        if queue_red is not None:
            claims.append(
                {
                    "claim_id": "C-02",
                    "section": "Performance",
                    "claim_text": f"Queue length changed from {before_metrics.get('queue_m')} m to {after_metrics.get('queue_m')} m ({queue_red}% reduction).",
                    "claim_type": "metric",
                    "evidence_type": evidence_type,
                    "citations": base_citations,
                }
            )

        claims.append(
            {
                "claim_id": "C-03",
                "section": "Geometry",
                "claim_text": (
                    f"Geometry fidelity grade is {geometry_fidelity.get('fidelity_grade')} "
                    f"with {geometry_fidelity.get('centerline_coverage_pct')}% centerline coverage."
                ),
                "claim_type": "metric",
                "evidence_type": "SIMULATED" if evidence_type == "SIMULATED" else "ESTIMATED",
                "citations": base_citations,
            }
        )

        claims.append(
            {
                "claim_id": "C-04",
                "section": "Safety",
                "claim_text": "Narrative safety guidance is supported by retrieved design-library references.",
                "claim_type": "knowledge",
                "evidence_type": "RAG_DOC",
                "citations": base_citations,
            }
        )
        return claims

    def _compute_citation_coverage_pct(self, report_claims: list[dict[str, Any]]) -> float:
        if not report_claims:
            return 0.0
        total = len(report_claims)
        with_citation = 0
        for claim in report_claims:
            citations = claim.get("citations") if isinstance(claim, dict) else None
            if isinstance(citations, list) and citations:
                with_citation += 1
        return round((with_citation / total) * 100.0, 1)

    def _compute_cost_summary(
        self,
        params: dict[str, Any],
        design_type: str,
        validation_plan: dict[str, Any],
        before_metrics: dict[str, Any],
        after_metrics: dict[str, Any],
    ) -> dict[str, Any]:
        # The built-in cost model is currently India-specific (PWD/DSR style material + labor).
        # For non-India jurisdictions, don't emit fake numbers; surface "not available" instead.
        country = str(params.get("country") or "").strip().lower()
        if country and country != "india":
            return {
                "trial_cost": None,
                "permanent_cost": None,
                "annual_benefit": None,
                "benefit_cost_ratio": None,
                "payback_years": None,
                "cost_methodology": "Cost estimation not available outside India (India DSR model only).",
            }

        radius_m = params.get("radius_m", 2500)
        area_sqm = min(3000.0, max(700.0, (radius_m / 2) ** 2 * 0.3))

        state_code = str(params.get("state_code") or "MH").strip().upper() or "MH"

        # Canonical mapping to the CostEstimator vocabulary.
        token = str(design_type or "").strip().lower()
        if token == "ddi":
            cost_design = "DDI"
        elif token == "signal":
            cost_design = "Signal"
        elif token == "roundabout":
            cost_design = "Roundabout"
        elif token == "turbo":
            cost_design = "Turbo Roundabout"
        elif token == "spui":
            cost_design = "SPUI"
        else:
            cost_design = token.upper() if token else "Signal"

        estimate = self.cost_estimator.estimate_junction_redesign(
            design_type=cost_design,
            area_sqm=area_sqm,
            num_approaches=4,
            state_code=state_code,
            city_name=params.get("city_name", ""),
            job_id=str(params.get("job_id") or "") or None,
        )

        trial_cost = validation_plan.get("total_cost")
        permanent_cost = estimate.grand_total

        # Benefit quantification is jurisdiction- and calibration-dependent; only report construction
        # cost by default to avoid producing misleading ROI numbers.
        return {
            "trial_cost": round(float(trial_cost), 0) if isinstance(trial_cost, (int, float)) and trial_cost > 0 else None,
            "permanent_cost": round(float(permanent_cost), 0) if isinstance(permanent_cost, (int, float)) and permanent_cost > 0 else None,
            "annual_benefit": None,
            "benefit_cost_ratio": None,
            "payback_years": None,
            "cost_methodology": estimate.confidence_note or "Construction cost estimated via India DSR-style material/labor model with inflation adjustment.",
            "cost_breakdown": {
                "design_type": cost_design,
                "state_code": estimate.state_code,
                "state_name": estimate.state_name,
                "city_name": estimate.city_name,
                "dsr_year": estimate.dsr_year,
                "dsr_source": estimate.dsr_source,
                "material_total": round(float(estimate.material_total or 0.0), 0),
                "labor_total": round(float(estimate.labor_total or 0.0), 0),
                "subtotal": round(float(estimate.subtotal or 0.0), 0),
                "overhead_pct": float(estimate.overhead_percentage or 0.0),
                "contingency_pct": float(estimate.contingency_percentage or 0.0),
                "grand_total": round(float(estimate.grand_total or 0.0), 0),
                "confidence_level": estimate.confidence_level,
                "confidence_note": estimate.confidence_note,
                "categories": [
                    {
                        "category": b.category,
                        "description": b.description,
                        "material_cost": round(float(b.material_cost or 0.0), 0),
                        "labor_cost": round(float(b.labor_cost or 0.0), 0),
                        "subtotal": round(float(b.subtotal or 0.0), 0),
                        "percentage": round(float(b.percentage or 0.0), 1),
                    }
                    for b in (estimate.breakdown or [])
                ],
            },
        }

    def _compute_calculations(
        self,
        physics_results: list[PhysicsResult],
        links: list[CorridorLink],
    ) -> dict[str, Any]:
        wave_speeds = [float(p.wave_speed) for p in physics_results if p.wave_speed is not None]
        queues = [float(p.queue_length_m) for p in physics_results if p.queue_length_m is not None]

        return {
            "critical_link_count": len([p for p in physics_results if p.wave_speed is not None and p.wave_speed < -15]),
            "avg_wave_speed": round(mean(wave_speeds), 2) if wave_speeds else None,
            "avg_queue_m": round(mean(queues), 2) if queues else None,
            "link_count": len(links),
        }

    def _los_from_vc(self, vc_ratio: float) -> str:
        if vc_ratio <= 0.6:
            return "A"
        if vc_ratio <= 0.7:
            return "B"
        if vc_ratio <= 0.8:
            return "C"
        if vc_ratio <= 0.9:
            return "D"
        if vc_ratio <= 1.0:
            return "E"
        return "F"
