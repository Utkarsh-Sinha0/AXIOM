"""
RAG Indexer - Builds embedding and BM25 indices
"""

import json
import pickle
import numpy as np
from pathlib import Path
from typing import List, Dict
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi

_RAG_DIR = Path(__file__).resolve().parent
CHUNKS_FILE = _RAG_DIR / "chunks.jsonl"
INDEX_DIR = _RAG_DIR / "index"


def load_chunks() -> List[Dict]:
    """Load chunks from JSONL."""
    chunks = []
    with open(CHUNKS_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            chunks.append(json.loads(line))
    return chunks


def build_embedding_index(chunks: List[Dict], model_name: str = "all-MiniLM-L6-v2"):
    """Build semantic embedding index."""
    print(f"Loading embedding model: {model_name}")
    model = SentenceTransformer(model_name)
    
    texts = [c["content"] for c in chunks]
    print(f"Embedding {len(texts)} chunks...")
    
    embeddings = model.encode(texts, show_progress_bar=True, batch_size=64)
    
    return embeddings, model


def build_bm25_index(chunks: List[Dict]):
    """Build BM25 keyword index."""
    print("Building BM25 index...")
    
    # Tokenize
    tokenized = [c["content"].lower().split() for c in chunks]
    bm25 = BM25Okapi(tokenized)
    
    return bm25


def main():
    print("="*60)
    print("BUILDING RAG INDEX")
    print("="*60)
    
    # Load chunks
    chunks = load_chunks()
    print(f"Loaded {len(chunks)} chunks")
    
    # Build indices
    embeddings, model = build_embedding_index(chunks)
    bm25 = build_bm25_index(chunks)
    
    # Save
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    
    # Save embeddings as numpy
    np.save(INDEX_DIR / "embeddings.npy", embeddings)
    
    # Save chunks metadata
    with open(INDEX_DIR / "chunks.json", 'w', encoding='utf-8') as f:
        json.dump(chunks, f)
    
    # Save BM25
    with open(INDEX_DIR / "bm25.pkl", 'wb') as f:
        pickle.dump(bm25, f)
    
    print(f"\n{'='*60}")
    print(f"Index saved to: {INDEX_DIR}")
    print(f"  - embeddings.npy ({embeddings.shape})")
    print(f"  - chunks.json ({len(chunks)} chunks)")
    print(f"  - bm25.pkl")
    print("="*60)


if __name__ == "__main__":
    main()
