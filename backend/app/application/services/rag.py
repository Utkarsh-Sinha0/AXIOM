"""
AXIOM Urban - RAG Context Builder

Wraps the HybridRetriever to build stage-specific RAG context
for the Gemini agent orchestrator.
"""

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


class RAGContextBuilder:
    """
    Builds RAG-augmented context strings for the agent orchestrator.

    Wraps ``app.rag.retriever.HybridRetriever`` and provides a
    high-level ``build_context_for_design()`` method that fetches
    relevant IRC/AASHTO standards for a given design context.
    """

    def __init__(self) -> None:
        self._retriever = None

    def _get_retriever(self):
        """Lazy-load the HybridRetriever singleton."""
        if self._retriever is not None:
            return self._retriever
        try:
            from app.rag.retriever import get_retriever
            self._retriever = get_retriever()
        except Exception:
            logger.warning("RAG retriever unavailable; context will be empty.")
            self._retriever = None
        return self._retriever

    def build_context_for_design(
        self,
        design_type: str,
        corridor_context: Optional[dict[str, Any]] = None,
        top_k: int = 5,
        multi_agent: bool = False,
    ) -> str:
        """
        Build a RAG context string for a junction design evaluation.

        Args:
            design_type: Type of design (e.g. "roundabout", "DDI", "junction design")
            corridor_context: Optional dict with road_type, urban_rural, country
            top_k: Number of RAG chunks to retrieve
            multi_agent: If True, use domain-specific agents (safety, cost,
                         performance) for richer context.

        Returns:
            Formatted context string, or empty string if RAG unavailable.
        """
        retriever = self._get_retriever()
        if retriever is None:
            return ""

        # ---- Multi-agent path ----
        if multi_agent:
            return self._build_multi_agent_context(
                retriever, design_type, corridor_context
            )

        # ---- Single-retriever path (default) ----
        # Build a targeted query from the design type and corridor context
        query_parts = [f"{design_type} design standards"]
        if corridor_context:
            road_type = corridor_context.get("road_type", "")
            country = corridor_context.get("country", "")
            traffic_side = corridor_context.get("traffic_side", "")
            if road_type:
                query_parts.append(road_type)
            if country:
                query_parts.append(f"{country} roads")
                if str(country).strip().lower() == "india":
                    query_parts.append("IRC")
                else:
                    # Keep broad; retriever may contain multiple references.
                    query_parts.append("AASHTO MUTCD")
            if traffic_side in {"left", "right"}:
                query_parts.append("left-hand traffic" if traffic_side == "left" else "right-hand traffic")

        query = " ".join(query_parts)

        try:
            results = retriever.retrieve(query, top_k=top_k)
            if not results:
                return ""
            context = retriever.format_context(results)
            return (
                "## Relevant Design Standards (RAG Context)\n\n"
                f"{context}\n"
            )
        except Exception:
            logger.warning("RAG retrieval failed; continuing without context.")
            return ""

    # ------------------------------------------------------------------

    @staticmethod
    def _build_multi_agent_context(
        retriever: Any,
        design_type: str,
        corridor_context: Optional[dict[str, Any]],
    ) -> str:
        """Use domain-specific RAG agents for richer context."""
        try:
            from app.rag.agents import DesignAnalysisCoordinator

            coordinator = DesignAnalysisCoordinator(retriever)
            analysis = coordinator.analyze(design_type, corridor_context)
            context = analysis.to_context_string()
            if context:
                return (
                    "## Multi-Agent Design Analysis (RAG Context)\n\n"
                    f"{context}\n"
                )
            return ""
        except Exception:
            logger.warning("Multi-agent RAG failed; falling back to empty context.")
            return ""
