"""
RAG Retriever - Hybrid semantic + BM25 retrieval
"""

import json
import os
import pickle
import numpy as np
from pathlib import Path
from typing import List, Dict, Optional
from sentence_transformers import SentenceTransformer

from app.core.config import get_settings

_DEFAULT_INDEX = Path(__file__).resolve().parent / "index"
INDEX_DIR = Path(os.getenv("RAG_INDEX_DIR", str(_DEFAULT_INDEX)))


class HybridRetriever:
    """Hybrid retriever combining semantic and BM25 search."""
    
    def __init__(self, alpha: float = 0.7):
        """
        Args:
            alpha: Weight for semantic score (1-alpha for BM25)
        """
        self.alpha = alpha
        self._model = None
        self._embeddings = None
        self._chunks = None
        self._bm25 = None
        self._loaded = False
    
    def _load(self):
        """Lazy load index files."""
        if self._loaded:
            return

        settings = get_settings()
        if not getattr(settings, "rag_enabled", True):
            # Fast no-op mode (used by tests and minimal deployments).
            self._embeddings = np.zeros((0, 1), dtype=np.float32)
            self._chunks = []
            self._bm25 = None
            self._model = None
            self._loaded = True
            return

        embeddings_path = INDEX_DIR / "embeddings.npy"
        chunks_path = INDEX_DIR / "chunks.json"
        bm25_path = INDEX_DIR / "bm25.pkl"

        if not embeddings_path.exists() or not chunks_path.exists() or not bm25_path.exists():
            # Index not built yet.  Operate in no-op mode so the pipeline
            # continues without RAG context rather than crashing.
            import logging
            logging.getLogger(__name__).warning(
                "RAG index files missing (%s). Run `python -m app.rag.indexer` to build. "
                "Continuing without RAG context.",
                INDEX_DIR,
            )
            self._embeddings = np.zeros((0, 1), dtype=np.float32)
            self._chunks = []
            self._bm25 = None
            self._model = None
            self._loaded = True
            return

        print("Loading RAG index...")
        
        # Load embeddings
        self._embeddings = np.load(embeddings_path)
        
        # Load chunks
        with open(chunks_path, 'r', encoding='utf-8') as f:
            self._chunks = json.load(f)
        
        # Load BM25
        with open(bm25_path, 'rb') as f:
            self._bm25 = pickle.load(f)
        
        # Load embedding model
        self._model = SentenceTransformer(getattr(settings, "rag_embedding_model", "all-MiniLM-L6-v2"))
        
        self._loaded = True
        print(f"Loaded {len(self._chunks)} chunks")
    
    def retrieve(self, query: str, top_k: int = 5, source_filter: Optional[str] = None) -> List[Dict]:
        """
        Retrieve relevant chunks using hybrid scoring.
        
        Args:
            query: Search query
            top_k: Number of results to return
            source_filter: Optional filter by source book
            
        Returns:
            List of chunks with scores
        """
        self._load()
        if not self._chunks or self._model is None or self._embeddings is None or self._bm25 is None:
            return []
        
        # Get semantic scores
        query_embedding = self._model.encode([query])[0]
        semantic_scores = np.dot(self._embeddings, query_embedding) / (
            np.linalg.norm(self._embeddings, axis=1) * np.linalg.norm(query_embedding) + 1e-8
        )
        
        # Normalize to [0, 1]
        semantic_scores = (semantic_scores - semantic_scores.min()) / (semantic_scores.max() - semantic_scores.min() + 1e-8)
        
        # Get BM25 scores
        query_tokens = query.lower().split()
        bm25_scores = np.array(self._bm25.get_scores(query_tokens))
        
        # Normalize BM25
        if bm25_scores.max() > 0:
            bm25_scores = bm25_scores / bm25_scores.max()
        
        # Hybrid score
        hybrid_scores = self.alpha * semantic_scores + (1 - self.alpha) * bm25_scores
        
        # Apply source filter if provided
        if source_filter:
            for i, chunk in enumerate(self._chunks):
                if source_filter.lower() not in chunk["source"].lower():
                    hybrid_scores[i] = -1
        
        # Get top-k indices
        top_indices = np.argsort(hybrid_scores)[::-1][:top_k]
        
        # Build results
        results = []
        for idx in top_indices:
            if hybrid_scores[idx] < 0:
                continue
            chunk = self._chunks[idx].copy()
            chunk["score"] = float(hybrid_scores[idx])
            chunk["semantic_score"] = float(semantic_scores[idx])
            chunk["bm25_score"] = float(bm25_scores[idx])
            results.append(chunk)
        
        return results
    
    def format_context(self, results: List[Dict]) -> str:
        """Format retrieved chunks as context for LLM."""
        if not results:
            return "No relevant information found."
        
        context_parts = []
        for i, r in enumerate(results, 1):
            source = r["source"].replace("-", " ").replace("_", " ")
            page = r.get("page", "N/A")
            chunk_type = r.get("type", "text")
            
            context_parts.append(
                f"[{i}] Source: {source}, Page {page} ({chunk_type})\n{r['content']}"
            )
        
        return "\n\n".join(context_parts)


# Singleton instance for efficiency
_retriever = None

def get_retriever() -> HybridRetriever:
    """Get singleton retriever instance."""
    global _retriever
    if _retriever is None:
        _retriever = HybridRetriever()
    return _retriever


if __name__ == "__main__":
    # Test
    retriever = get_retriever()
    
    test_queries = [
        "minimum lane width highway",
        "pedestrian crossing design",
        "signal timing intersection"
    ]
    
    for query in test_queries:
        print(f"\n{'='*60}")
        print(f"Query: {query}")
        print("="*60)
        
        results = retriever.retrieve(query, top_k=3)
        for r in results:
            print(f"\n[{r['source']}] Page {r.get('page', 'N/A')} (Score: {r['score']:.3f})")
            print(f"  {r['content'][:200]}...")
