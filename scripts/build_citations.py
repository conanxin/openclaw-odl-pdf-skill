#!/usr/bin/env python3
"""
odl-pdf skill: build_citations.py
Build citation metadata from opendataloader-pdf JSON + chunk JSONL.

Creates a citations.jsonl that maps citation_ids to source elements,
enabling citation-backed RAG responses.

Usage:
    python3 build_citations.py --input-json <document.json>
                               --chunks-jsonl <chunks.jsonl>
                               --output <citations.jsonl>
                               --doc-id <doc_id>
                               --source-pdf <source.pdf>
"""

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any

def load_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)

def load_jsonl(path: str) -> list[dict]:
    results = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                results.append(json.loads(line))
    return results

def build_citations(odl_json: dict, chunks: list[dict], doc_id: str,
                    source_pdf: str) -> list[dict]:
    """
    Build a flat citation list from the ODL JSON elements.
    
    Each citation represents one element (or sub-element) that can be cited.
    Citations reference the chunks that contain them.
    """
    kids = odl_json.get("kids", [])
    if not kids:
        print(f"[build_citations] WARNING: No kids[] in JSON", file=sys.stderr)
        return []
    
    # Build a chunk_id → chunk index map
    chunk_text_to_chunks = {}  # text_prefix → list of chunk_ids
    for chunk in chunks:
        text = chunk.get("text", "")
        key = text[:100] if text else ""  # Use first 100 chars as rough key
        if key not in chunk_text_to_chunks:
            chunk_text_to_chunks[key] = []
        chunk_text_to_chunks[key].append(chunk["chunk_id"])
    
    citations = []
    
    for idx, el in enumerate(kids):
        el_type = el.get("type", "unknown")
        el_id = el.get("id", idx)
        el_page = el.get("page number")
        el_bbox = el.get("bounding box")
        el_text = el.get("content", "") or ""
        
        # Build a text preview (first 80 chars)
        text_preview = el_text[:80].strip() + ("..." if len(el_text) > 80 else "")
        
        # Try to find which chunk(s) contain this element's text
        # Strategy: match by text prefix
        matching_chunk_ids = []
        if el_text:
            for chunk in chunks:
                if el_text[:100] in chunk.get("text", ""):
                    matching_chunk_ids.append(chunk["chunk_id"])
        
        # Fallback: match by first 50 chars
        if not matching_chunk_ids and el_text:
            prefix = el_text[:50]
            for chunk in chunks:
                if prefix in chunk.get("text", ""):
                    matching_chunk_ids.append(chunk["chunk_id"])
        
        # Dedupe
        matching_chunk_ids = list(dict.fromkeys(matching_chunk_ids))
        
        citation = {
            "citation_id": f"cite-{doc_id}-{el_id}",
            "doc_id": doc_id,
            "source_pdf": source_pdf,
            "page_number": el_page,
            "bbox": el_bbox,
            "element_type": el_type,
            "element_index": idx,
            "element_id": el_id,
            "text_preview": text_preview,
            "full_text": el_text,
            "chunk_ids": matching_chunk_ids,
            "has_bbox": el_bbox is not None,
        }
        
        citations.append(citation)
    
    return citations

def write_jsonl(items: list[dict], output_path: str) -> None:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

def main():
    parser = argparse.ArgumentParser(description="odl-pdf: build citation metadata")
    parser.add_argument("--input-json", required=True, help="Path to document.json")
    parser.add_argument("--chunks-jsonl", required=True, help="Path to chunks.jsonl")
    parser.add_argument("--output", required=True, help="Output citations.jsonl path")
    parser.add_argument("--doc-id", required=True)
    parser.add_argument("--source-pdf", required=True)
    
    args = parser.parse_args()
    
    print(f"[build_citations] Loading ODL JSON: {args.input_json}")
    odl_json = load_json(args.input_json)
    
    print(f"[build_citations] Loading chunks: {args.chunks_jsonl}")
    chunks = load_jsonl(args.chunks_jsonl)
    
    citations = build_citations(odl_json, chunks, args.doc_id, args.source_pdf)
    
    print(f"[build_citations] Built {len(citations)} citations")
    
    write_jsonl(citations, args.output)
    
    bbox_count = sum(1 for c in citations if c.get("has_bbox"))
    print(f"[build_citations] Written: {args.output}")
    print(f"[build_citations]   - Total citations: {len(citations)}")
    print(f"[build_citations]   - With bbox: {bbox_count}")
    print(f"[build_citations]   - With chunk refs: {sum(1 for c in citations if c['chunk_ids'])}")
    
    sys.exit(0)

if __name__ == "__main__":
    main()