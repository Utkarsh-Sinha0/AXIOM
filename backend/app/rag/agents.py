"""
AXIOM Urban V3.0 - Domain-Specific RAG Agents

Provides specialized retrieval agents for safety, cost, and performance
analysis.  A ``DesignAnalysisCoordinator`` orchestrates all three agents
and synthesizes their output into a single context block that can be
injected into the Gemini system prompt.
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Structured analysis results
# ---------------------------------------------------------------------------

@dataclass
class DomainAnalysis:
    """Result from a single domain agent."""
    domain: str
    summary: str
    references: List[Dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.0


@dataclass
class ComprehensiveAnalysis:
    """Synthesised output from all domain agents."""
    safety: DomainAnalysis
    cost: DomainAnalysis
    performance: DomainAnalysis

    def to_context_string(self) -> str:
        """Format as a RAG context block for the LLM system prompt."""
        sections = []
        for analysis in (self.safety, self.cost, self.performance):
            header = f"### {analysis.domain} Analysis"
            body = analysis.summary
            refs = ""
            if analysis.references:
                ref_lines = []
                for r in analysis.references:
                    src = r.get("source", "unknown")
                    page = r.get("page", "N/A")
                    score = r.get("score", 0)
                    ref_lines.append(f"  - [{src}, p.{page}] (relevance {score:.2f})")
                refs = "\nReferences:\n" + "\n".join(ref_lines)
            sections.append(f"{header}\n{body}{refs}")
        return "\n\n".join(sections)


# ---------------------------------------------------------------------------
# Base agent
# ---------------------------------------------------------------------------

class _BaseDomainAgent:
    """Shared logic for domain agents."""

    domain: str = "base"

    # Queries issued against the RAG retriever
    _queries: List[str] = []

    # Optional source filter passed to ``retriever.retrieve()``
    _source_filter: Optional[str] = None

    def __init__(self, retriever: Any) -> None:
        self.retriever = retriever

    def analyze(self, design_type: str, corridor_context: Optional[Dict[str, Any]] = None) -> DomainAnalysis:
        """Retrieve domain-specific context and build a summary."""
        all_results: List[Dict[str, Any]] = []

        for query_template in self._queries:
            query = query_template.format(
                design_type=design_type,
                road_type=(corridor_context or {}).get("road_type", "urban"),
                country=(corridor_context or {}).get("country", "India"),
            )
            try:
                results = self.retriever.retrieve(
                    query,
                    top_k=3,
                    source_filter=self._source_filter,
                )
                all_results.extend(results)
            except Exception:
                logger.warning("RAG query failed for domain=%s query=%s", self.domain, query)

        if not all_results:
            return DomainAnalysis(
                domain=self.domain,
                summary=f"No {self.domain.lower()} references found in knowledge base.",
                confidence=0.0,
            )

        # Deduplicate by content hash, keep highest score
        seen: Dict[str, Dict[str, Any]] = {}
        for r in all_results:
            key = r.get("content", "")[:120]
            if key not in seen or r.get("score", 0) > seen[key].get("score", 0):
                seen[key] = r
        unique = sorted(seen.values(), key=lambda r: r.get("score", 0), reverse=True)[:5]

        avg_score = sum(r.get("score", 0) for r in unique) / len(unique) if unique else 0.0

        summary_parts = []
        for r in unique:
            snippet = r.get("content", "")[:300].strip()
            if snippet:
                summary_parts.append(f"- {snippet}")

        return DomainAnalysis(
            domain=self.domain,
            summary="\n".join(summary_parts) or "No relevant content extracted.",
            references=[
                {"source": r.get("source", ""), "page": r.get("page", "N/A"), "score": round(r.get("score", 0), 3)}
                for r in unique
            ],
            confidence=round(avg_score, 3),
        )


# ---------------------------------------------------------------------------
# Specialised agents
# ---------------------------------------------------------------------------

class SafetyAgent(_BaseDomainAgent):
    """Retrieves safety standards (IRC:106, AASHTO) for a design type."""

    domain = "Safety"
    _queries = [
        "safety standards {design_type} intersection {country}",
        "pedestrian safety {design_type} crosswalk conflict points",
        "IRC 106 {design_type} at grade intersection safety",
    ]
    _source_filter = None  # search all sources


class CostAgent(_BaseDomainAgent):
    """Retrieves cost estimation references for a design type."""

    domain = "Cost"
    _queries = [
        "construction cost estimation {design_type} intersection",
        "right of way acquisition cost {road_type} road",
        "benefit cost ratio traffic improvement {country}",
    ]
    _source_filter = None


class PerformanceAgent(_BaseDomainAgent):
    """Retrieves capacity and throughput references (HCM, FHWA)."""

    domain = "Performance"
    _queries = [
        "capacity throughput {design_type} intersection level of service",
        "Highway Capacity Manual {design_type} delay analysis",
        "signal timing optimization {road_type} {design_type}",
    ]
    _source_filter = None


# ---------------------------------------------------------------------------
# Coordinator
# ---------------------------------------------------------------------------

class DesignAnalysisCoordinator:
    """
    Orchestrates the three domain agents and produces a
    ``ComprehensiveAnalysis`` result.

    Usage::

        from app.rag.retriever import get_retriever

        retriever = get_retriever()
        coordinator = DesignAnalysisCoordinator(retriever)
        analysis = coordinator.analyze("roundabout", {"road_type": "urban", "country": "India"})
        context_str = analysis.to_context_string()
    """

    def __init__(self, retriever: Any) -> None:
        self.safety_agent = SafetyAgent(retriever)
        self.cost_agent = CostAgent(retriever)
        self.performance_agent = PerformanceAgent(retriever)

    def analyze(
        self,
        design_type: str,
        corridor_context: Optional[Dict[str, Any]] = None,
    ) -> ComprehensiveAnalysis:
        safety = self.safety_agent.analyze(design_type, corridor_context)
        cost = self.cost_agent.analyze(design_type, corridor_context)
        performance = self.performance_agent.analyze(design_type, corridor_context)
        return ComprehensiveAnalysis(safety=safety, cost=cost, performance=performance)
