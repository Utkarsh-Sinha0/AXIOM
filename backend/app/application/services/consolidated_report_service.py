"""AXIOM Urban V4.0 - Consolidated report service."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.pdf_generator import PDFGenerator
from app.application.services.report_data import ReportDataBuilder
from app.core.config import get_settings
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.reports import ConsolidatedReport, GeneratedReport


class ConsolidatedReportService:
    """Build and persist a multi-point master PDF report."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.settings = get_settings()
        self.pdf_generator = PDFGenerator()

    async def build(
        self,
        *,
        points: list[dict[str, Any]],
        include_annexes: bool = True,
    ) -> dict[str, Any]:
        if not points:
            raise ValueError("points list cannot be empty")

        normalized_points: list[dict[str, Any]] = []
        seen_ids: set[UUID] = set()
        for index, point in enumerate(points):
            raw_job_id = point.get("job_id")
            if not raw_job_id:
                raise ValueError(f"points[{index}].job_id is required")
            try:
                job_id = UUID(str(raw_job_id))
            except Exception as exc:
                raise ValueError(f"points[{index}].job_id is invalid UUID") from exc
            if job_id in seen_ids:
                continue
            seen_ids.add(job_id)
            normalized_points.append(
                {
                    "job_id": job_id,
                    "location_label": str(point.get("location_label") or f"J{len(normalized_points) + 1}").strip(),
                }
            )

        point_rows: list[dict[str, Any]] = []
        data_builder = ReportDataBuilder(self.session)

        for point in normalized_points:
            job = await self.session.get(AnalysisJob, point["job_id"])
            if not job:
                raise ValueError(f"Analysis job {point['job_id']} was not found")
            if job.status != "completed":
                raise ValueError(f"Analysis job {point['job_id']} is not completed")

            report = await self.session.scalar(
                select(GeneratedReport).where(GeneratedReport.job_id == point["job_id"])
            )
            report_data = await data_builder.build(point["job_id"])
            point_rows.append(
                {
                    "job_id": str(point["job_id"]),
                    "location_label": point["location_label"],
                    "summary": (report.summary_markdown if report else None) or "Summary unavailable.",
                    "compliance_score": int(report.compliance_score) if report else None,
                    "report_data": report_data,
                }
            )

        if not point_rows:
            raise ValueError("No completed point reports were available")

        point_count = len(point_rows)
        kpi_rows = [self._build_kpi_row(point) for point in point_rows]
        fidelity_rows = [self._build_fidelity_row(point) for point in point_rows]
        risk_rows = sorted(kpi_rows, key=lambda row: row.get("delay_reduction_pct") or -10_000, reverse=True)
        citation_summary = self._build_citation_summary(point_rows)
        summary = (
            f"Consolidated report generated for {point_count} location(s). "
            f"Citation coverage: {citation_summary['coverage_pct']}%."
        )

        context = {
            "report_title": "AXIOM Urban Consolidated Report",
            "generated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "point_count": point_count,
            "summary": summary,
            "include_annexes": bool(include_annexes),
            "points": point_rows,
            "kpi_rows": kpi_rows,
            "fidelity_rows": fidelity_rows,
            "risk_rows": risk_rows,
            "citation_summary": citation_summary,
        }

        pdf_bytes = await self.pdf_generator.generate(template="report_master.html", context=context)
        html_content = await self.pdf_generator.generate_html(template="report_master.html", context=context)

        report_id = uuid.uuid4()
        report_basename = f"consolidated_{report_id}"
        reports_dir = Path(self.settings.reports_dir)
        reports_dir.mkdir(parents=True, exist_ok=True)

        pdf_path = reports_dir / f"{report_basename}.pdf"
        html_path = reports_dir / f"{report_basename}.html"
        pdf_path.write_bytes(pdf_bytes)
        html_path.write_text(html_content, encoding="utf-8")

        record = ConsolidatedReport(
            id=report_id,
            job_ids_json=[row["job_id"] for row in point_rows],
            pdf_path=str(pdf_path),
            html_path=str(html_path),
            file_size_kb=max(1, len(pdf_bytes) // 1024),
            summary=summary,
        )
        self.session.add(record)
        await self.session.commit()

        return {
            "report_id": str(report_id),
            "pdf_url": f"/static/reports/{report_basename}.pdf",
            "point_count": point_count,
            "summary": summary,
        }

    async def get(self, report_id: UUID) -> ConsolidatedReport | None:
        return await self.session.get(ConsolidatedReport, report_id)

    def _build_kpi_row(self, point: dict[str, Any]) -> dict[str, Any]:
        impact = point.get("report_data", {}).get("impact_summary") if isinstance(point.get("report_data"), dict) else {}
        return {
            "location_label": point.get("location_label"),
            "job_id": point.get("job_id"),
            "compliance_score": point.get("compliance_score"),
            "delay_reduction_pct": impact.get("delay_reduction_pct"),
            "queue_reduction_pct": impact.get("queue_reduction_pct"),
            "throughput_gain_pct": impact.get("throughput_gain_pct"),
            "accident_reduction_pct": impact.get("accident_reduction_pct"),
        }

    def _build_fidelity_row(self, point: dict[str, Any]) -> dict[str, Any]:
        fidelity = point.get("report_data", {}).get("geometry_fidelity") if isinstance(point.get("report_data"), dict) else {}
        return {
            "location_label": point.get("location_label"),
            "mode": fidelity.get("geometry_mode") or "osm_radius",
            "grade": fidelity.get("fidelity_grade") or "F",
            "coverage_pct": fidelity.get("centerline_coverage_pct"),
            "mean_offset_m": fidelity.get("mean_offset_m"),
            "max_offset_m": fidelity.get("max_offset_m"),
            "node_snap_rate_pct": fidelity.get("node_snap_rate_pct"),
            "fallback": bool(fidelity.get("geometry_fallback_used")),
        }

    def _build_citation_summary(self, points: list[dict[str, Any]]) -> dict[str, Any]:
        claim_total = 0
        claim_with_citation = 0
        for point in points:
            claims = point.get("report_data", {}).get("report_claims") if isinstance(point.get("report_data"), dict) else []
            if not isinstance(claims, list):
                continue
            for claim in claims:
                claim_total += 1
                citations = claim.get("citations") if isinstance(claim, dict) else None
                if isinstance(citations, list) and citations:
                    claim_with_citation += 1

        coverage_pct = 0.0
        if claim_total > 0:
            coverage_pct = round((claim_with_citation / claim_total) * 100.0, 1)
        return {
            "claims_total": claim_total,
            "claims_with_citation": claim_with_citation,
            "coverage_pct": coverage_pct,
        }

