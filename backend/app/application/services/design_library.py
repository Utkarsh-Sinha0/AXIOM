"""
AXIOM Urban - Design Library Retrieval

Prefers Hybrid RAG retrieval when available, with a keyword fallback over
knowledge_base/* extracted text artifacts.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

try:
    from app.rag.retriever import get_retriever
except Exception:
    get_retriever = None


@dataclass(frozen=True)
class LibraryHit:
    doc_id: str
    title: str
    score: float
    excerpt: str
    page: int | None = None
    chunk_id: str | None = None
    semantic_score: float | None = None
    bm25_score: float | None = None
    source_path: str | None = None

    def to_dict(self) -> dict:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "score": round(self.score, 3),
            "excerpt": self.excerpt,
            "page": self.page,
            "chunk_id": self.chunk_id,
            "semantic_score": round(self.semantic_score, 3) if self.semantic_score is not None else None,
            "bm25_score": round(self.bm25_score, 3) if self.bm25_score is not None else None,
            "source_path": self.source_path,
        }


class DesignLibrary:
    """
    Loads extracted `content.txt` from knowledge_base/* directories and provides
    a keyword fallback when Hybrid RAG is unavailable.
    """

    def __init__(self, base_dir: str | None = None) -> None:
        self.base_dir = self._resolve_base_dir(base_dir)
        self._docs: list[tuple[str, str, str]] = []
        self._loaded = False

    def _resolve_base_dir(self, base_dir: str | None) -> Path:
        if base_dir:
            return Path(base_dir).expanduser().resolve()

        env_dir = os.getenv("KNOWLEDGE_BASE_DIR")
        if env_dir:
            return Path(env_dir).expanduser().resolve()

        # Try repo-root layout: <repo>/knowledge_base
        here = Path(__file__).resolve()
        candidate_repo_root = here.parents[4] / "knowledge_base"
        if candidate_repo_root.exists():
            return candidate_repo_root

        # Try container-mounted layout: <backend>/knowledge_base (mounted at /app/knowledge_base)
        candidate_backend_root = here.parents[3] / "knowledge_base"
        return candidate_backend_root

    def _load(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if not self.base_dir.exists():
            return

        docs: list[tuple[str, str, str]] = []
        for child in sorted(self.base_dir.iterdir()):
            if not child.is_dir():
                continue
            content = child / "content.txt"
            if not content.exists():
                continue
            try:
                text = content.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            doc_id = child.name
            title = doc_id.replace("_", " ").replace("-", " ").strip()
            docs.append((doc_id, title, text))

        self._docs = docs

    def _rag_search(self, query: str, top_k: int) -> list[LibraryHit]:
        if get_retriever is None:
            return []
        try:
            retriever = get_retriever()
            rag_results = retriever.retrieve(query, top_k=top_k)
        except Exception:
            return []
        if not rag_results:
            return []

        hits: list[LibraryHit] = []
        for result in rag_results:
            source = str(result.get("source") or "unknown")
            title = source.replace("_", " ").replace("-", " ").strip()
            page = result.get("page")
            content = str(result.get("content") or "").strip()
            excerpt = f"(Page {page}) {content}" if page is not None else content
            chunk_id = result.get("chunk_id") or result.get("id")
            semantic_score = result.get("semantic_score")
            bm25_score = result.get("bm25_score")
            source_path = result.get("source_path")
            hits.append(
                LibraryHit(
                    doc_id=source,
                    title=title or source,
                    score=float(result.get("score") or 0.0),
                    excerpt=excerpt,
                    page=int(page) if isinstance(page, (int, float)) else None,
                    chunk_id=str(chunk_id) if chunk_id is not None else None,
                    semantic_score=float(semantic_score) if isinstance(semantic_score, (int, float)) else None,
                    bm25_score=float(bm25_score) if isinstance(bm25_score, (int, float)) else None,
                    source_path=str(source_path) if source_path else None,
                )
            )
        return hits

    def _keyword_search(self, query: str, top_k: int) -> list[LibraryHit]:
        self._load()
        if not self._docs:
            return []

        tokens = [t.lower() for t in re.findall(r"[a-zA-Z0-9]{3,}", query)]
        if not tokens:
            return []

        hits: list[LibraryHit] = []
        for rank, (doc_id, title, text) in enumerate(self._docs):
            lower = text.lower()
            score = sum(lower.count(tok) for tok in tokens)
            if score <= 0:
                continue

            positions = [(lower.find(tok), tok) for tok in tokens]
            positions = [(pos, tok) for pos, tok in positions if pos >= 0]
            idx = min(positions, key=lambda p: p[0])[0] if positions else 0
            start = max(0, idx - 180)
            end = min(len(text), idx + 220)
            excerpt = text[start:end].replace("\n", " ").strip()
            hits.append(
                LibraryHit(
                    doc_id=doc_id,
                    title=title,
                    score=float(score),
                    excerpt=excerpt,
                    chunk_id=f"kw-{rank}",
                    bm25_score=float(score),
                )
            )

        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[: max(1, top_k)]

    def search(self, query: str, top_k: int = 3) -> list[LibraryHit]:
        query = (query or "").strip()
        if not query:
            return []

        rag_hits = self._rag_search(query, top_k)
        if rag_hits:
            return rag_hits

        return self._keyword_search(query, top_k)


_design_library: DesignLibrary | None = None


def get_design_library() -> DesignLibrary:
    global _design_library
    if _design_library is None:
        _design_library = DesignLibrary()
    return _design_library
