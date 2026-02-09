"""
RAG Chunker - Table-Aware Document Chunking
Splits text and tables into retrievable chunks with metadata.
"""

import json
import csv
import re
from pathlib import Path
from typing import List, Dict, Any

KB_DIR = Path(r"d:\axiom-urban-master\knowledge_base")
OUTPUT_FILE = Path(r"d:\axiom-urban-master\backend\app\rag\chunks.jsonl")


def chunk_text(content: str, source: str, chunk_size: int = 1000, overlap: int = 200) -> List[Dict]:
    """Split text into overlapping chunks."""
    chunks = []
    
    # Split by page markers if present
    pages = re.split(r'={3,}\s*PAGE\s*\d+\s*={3,}', content)
    
    for page_idx, page_content in enumerate(pages):
        if not page_content.strip():
            continue
            
        # Further split large pages
        words = page_content.split()
        current_chunk = []
        current_len = 0
        
        for word in words:
            current_chunk.append(word)
            current_len += len(word) + 1
            
            if current_len >= chunk_size:
                chunk_text = " ".join(current_chunk)
                chunks.append({
                    "type": "text",
                    "content": chunk_text.strip(),
                    "source": source,
                    "page": page_idx + 1,
                    "chunk_id": f"{source}_p{page_idx+1}_c{len(chunks)}"
                })
                # Keep overlap
                overlap_words = int(overlap / 5)  # Approximate words
                current_chunk = current_chunk[-overlap_words:]
                current_len = sum(len(w) + 1 for w in current_chunk)
        
        # Add remaining
        if current_chunk:
            chunk_text = " ".join(current_chunk)
            if len(chunk_text.strip()) > 50:  # Skip tiny chunks
                chunks.append({
                    "type": "text",
                    "content": chunk_text.strip(),
                    "source": source,
                    "page": page_idx + 1,
                    "chunk_id": f"{source}_p{page_idx+1}_c{len(chunks)}"
                })
    
    return chunks


def chunk_table(csv_path: Path, source: str) -> List[Dict]:
    """Convert table rows to chunks with headers."""
    chunks = []
    
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            rows = list(reader)
            
        if len(rows) < 2:
            return []
            
        headers = rows[0]
        
        # Extract page number from filename
        page_match = re.search(r'page_(\d+)', csv_path.name)
        page_num = int(page_match.group(1)) if page_match else 0
        
        for row_idx, row in enumerate(rows[1:], 1):
            if not any(cell.strip() for cell in row):
                continue
                
            # Create row as key-value pairs with headers
            row_content = " | ".join([f"{h}: {v}" for h, v in zip(headers, row) if v.strip()])
            
            if row_content.strip():
                chunks.append({
                    "type": "table",
                    "content": row_content,
                    "source": source,
                    "page": page_num,
                    "table_file": csv_path.name,
                    "row": row_idx,
                    "chunk_id": f"{source}_table_{csv_path.stem}_r{row_idx}"
                })
                
    except Exception as e:
        print(f"Error processing {csv_path}: {e}")
        
    return chunks


def process_book(book_dir: Path) -> List[Dict]:
    """Process a single book directory."""
    chunks = []
    source = book_dir.name
    
    # Process text
    content_file = book_dir / "content.txt"
    if content_file.exists():
        with open(content_file, 'r', encoding='utf-8') as f:
            content = f.read()
        chunks.extend(chunk_text(content, source))
        print(f"  Text: {len(chunks)} chunks")
    
    # Process tables
    table_count = 0
    for tables_dir in [book_dir / "tables", book_dir / "tables_vision"]:
        if tables_dir.exists():
            for csv_file in tables_dir.glob("*.csv"):
                table_chunks = chunk_table(csv_file, source)
                chunks.extend(table_chunks)
                table_count += len(table_chunks)
    
    print(f"  Tables: {table_count} row chunks")
    return chunks


def main():
    print("="*60)
    print("CHUNKING KNOWLEDGE BASE")
    print("="*60)
    
    all_chunks = []
    
    for book_dir in KB_DIR.iterdir():
        if not book_dir.is_dir():
            continue
        print(f"\nProcessing: {book_dir.name}")
        chunks = process_book(book_dir)
        all_chunks.extend(chunks)
    
    # Save to JSONL
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        for chunk in all_chunks:
            f.write(json.dumps(chunk) + "\n")
    
    print(f"\n{'='*60}")
    print(f"TOTAL CHUNKS: {len(all_chunks)}")
    print(f"Saved to: {OUTPUT_FILE}")
    print("="*60)


if __name__ == "__main__":
    main()
