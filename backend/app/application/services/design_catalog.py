"""
AXIOM Urban - Design Catalog Service

Loads a curated catalog of proven junction design families and exposes:
- support levels (SUMO_MUTABLE vs PARAMETRIC_APPROX vs SVG_ONLY)
- driving-side applicability (LHT/RHT)
- optional RAG-backed references (via DesignLibrary)

This is intentionally data-driven so new designs can be added without
changing matcher / UI contracts.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

SupportLevel = Literal["SUMO_MUTABLE", "PARAMETRIC_APPROX", "SVG_ONLY"]


def _support_tier(level: str) -> str:
    # User taxonomy: 1A/2A/3A
    if level == "SUMO_MUTABLE":
        return "1A"
    if level == "PARAMETRIC_APPROX":
        return "2A"
    return "3A"


@dataclass(frozen=True)
class CatalogDesign:
    design_family_id: str
    display_name: str
    kind: str
    group: str
    support_level: SupportLevel
    driving_sides: list[str]
    legacy_junction_type: str | None
    summary: str | None
    applicability: dict[str, Any]
    references_query: str | None

    @staticmethod
    def from_dict(raw: dict[str, Any]) -> "CatalogDesign":
        return CatalogDesign(
            design_family_id=str(raw.get("design_family_id") or "").strip(),
            display_name=str(raw.get("display_name") or "").strip(),
            kind=str(raw.get("kind") or "").strip(),
            group=str(raw.get("group") or "").strip(),
            support_level=str(raw.get("support_level") or "SVG_ONLY"),  # type: ignore[assignment]
            driving_sides=list(raw.get("driving_sides") or []),
            legacy_junction_type=(str(raw.get("legacy_junction_type")).strip() if raw.get("legacy_junction_type") else None),
            summary=(str(raw.get("summary")).strip() if raw.get("summary") else None),
            applicability=dict(raw.get("applicability") or {}),
            references_query=(str(raw.get("references_query")).strip() if raw.get("references_query") else None),
        )

    def to_api_dict(self, *, include_references: bool, country: str, traffic_side: str) -> dict[str, Any]:
        out: dict[str, Any] = {
            "design_family_id": self.design_family_id,
            "display_name": self.display_name,
            "kind": self.kind,
            "group": self.group,
            "support_level": self.support_level,
            "support_tier": _support_tier(self.support_level),
            "driving_sides": self.driving_sides,
            "legacy_junction_type": self.legacy_junction_type,
            "summary": self.summary,
            "applicability": self.applicability,
        }

        if include_references and self.references_query:
            try:
                from app.application.services.design_library import get_design_library

                library = get_design_library()
                query = self.references_query
                if country:
                    query = f"{query} {country}"
                hits = library.search(query, top_k=2)
                out["references"] = [h.to_dict() for h in hits]
            except Exception:
                out["references"] = []

        # Always expose how the catalog was filtered, so clients can explain.
        out["effective_country"] = country
        out["effective_traffic_side"] = traffic_side
        return out


class DesignCatalogService:
    def __init__(self, catalog_path: str | None = None) -> None:
        self.catalog_path = self._resolve_catalog_path(catalog_path)
        self._cache: dict[str, Any] | None = None

    def _resolve_catalog_path(self, catalog_path: str | None) -> Path:
        if catalog_path:
            return Path(catalog_path).expanduser().resolve()
        here = Path(__file__).resolve()
        # <repo>/backend/app/application/services/design_catalog.py -> <repo>/backend/app/design_catalog/...
        return here.parents[3] / "design_catalog" / "junction_designs.json"

    def _load(self) -> dict[str, Any]:
        if self._cache is not None:
            return self._cache
        data = json.loads(self.catalog_path.read_text(encoding="utf-8"))
        self._cache = data
        return data

    def list_designs(
        self,
        *,
        country: str,
        traffic_side: str,
        include_references: bool = False,
    ) -> dict[str, Any]:
        data = self._load()
        designs_raw = data.get("designs") or []
        designs: list[CatalogDesign] = []
        for raw in designs_raw:
            if not isinstance(raw, dict):
                continue
            design = CatalogDesign.from_dict(raw)
            if not design.design_family_id or not design.display_name:
                continue
            if traffic_side in {"left", "right"}:
                # Catalog entries declare driving_sides as ["left", "right"].
                if traffic_side not in set(design.driving_sides or []):
                    continue
            designs.append(design)

        return {
            "version": int(data.get("version") or 1),
            "scope": str(data.get("scope") or "junction_forms"),
            "country": country,
            "traffic_side": traffic_side,
            "designs": [
                d.to_api_dict(
                    include_references=include_references,
                    country=country,
                    traffic_side=traffic_side,
                )
                for d in designs
            ],
        }


@lru_cache
def get_design_catalog() -> DesignCatalogService:
    return DesignCatalogService()
