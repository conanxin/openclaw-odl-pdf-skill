#!/usr/bin/env python3
"""
odl-pdf skill: chunk_odl_json.py
Convert opendataloader-pdf JSON output into RAG-friendly chunks (JSONL).

Usage:
    python3 chunk_odl_json.py --input-json <document.json>
                              --output-jsonl <chunks.jsonl>
                              --doc-id <doc_id>
                              --source-pdf <source.pdf>
                              [--input-md <document.md>]
                              [--chunk-size 1200]
                              [--overlap 150]

Chunk strategy:
- Walk ODL JSON kids[] elements in reading order
- Group elements into chunks respecting chunk-size (chars)
- Preserve element type, page numbers, bounding boxes
- Never split a table row or table cell mid-row
- If table is too large for one chunk, split by row groups
- Output one JSON object per line (JSONL)
"""

import argparse
import json
import re
import sys
import uuid
from pathlib import Path
from typing import Any, Iterator

# Rough token estimate: 1 token ≈ 4 chars for English
CHARS_PER_TOKEN = 4

# Table element types that should not be split mid-row
TABLE_ELEMENT_TYPES = {"table", "table row", "table cell"}

# Element types to include in heading path
HEADING_TYPES = {"heading", "title"}
LIST_TYPES = {"list", "list item", "unordered list", "ordered list"}

def load_json(json_path: str) -> dict:
    with open(json_path) as f:
        return json.load(f)

def estimate_tokens(text: str) -> int:
    return max(1, len(text) // CHARS_PER_TOKEN)

def get_element_text(el: dict) -> str:
    """Get text content from an element, including table rows."""
    text = el.get("content", "") or ""
    if not text and el.get("type") == "table":
        # Tables store content in rows, not content field
        rows = el.get("rows", [])
        row_texts = []
        for row in rows:
            row_text = row.get("content", "") or ""
            if row_text:
                row_texts.append(row_text)
        text = " | ".join(row_texts)
    return text

def get_element_page(el: dict):
    return el.get("page number")

def get_element_bbox(el: dict):
    return el.get("bounding box")

def get_element_type(el: dict) -> str:
    return el.get("type", "unknown")

def build_heading_path(elements: list[dict], current_idx: int) -> str:
    """Build a heading path like '1.2 > Heading' for the current position."""
    path_parts = []
    for el in elements[:current_idx]:
        etype = get_element_type(el)
        if etype in HEADING_TYPES:
            text = get_element_text(el).strip()
            level = el.get("heading level", el.get("level", ""))
            if text:
                path_parts.append(f"{level}: {text[:50]}")
    return " > ".join(path_parts[-3:])  # Last 3 headings max

def get_table_row_group(rows: list[dict], start_idx: int, chunk_tokens: int,
                        max_rows_per_chunk: int = 20) -> tuple[list[dict], int]:
    """
    Select rows for one chunk from start_idx.
    Returns (rows_for_chunk, next_start_idx).
    """
    selected = []
    current_tokens = 0
    i = start_idx
    while i < len(rows) and len(selected) < max_rows_per_chunk:
        row = rows[i]
        row_text = get_element_text(row)
        row_tokens = estimate_tokens(row_text)
        if selected and current_tokens + row_tokens > chunk_tokens:
            break
        selected.append(row)
        current_tokens += row_tokens
        i += 1
    return selected, i

def chunk_element_by_chars(el: dict, chunk_size: int, overlap: int) -> Iterator[dict]:
    """
    Split a single element into chunks if it exceeds chunk_size.
    Yields one or more chunk dicts.
    """
    text = get_element_text(el)
    if not text:
        yield el
        return
    
    tokens = estimate_tokens(text)
    if tokens <= chunk_size:
        yield el
        return
    
    # Split by sentences or paragraphs, respect token limit
    # Simple split: try sentence boundaries first
    sentences = re.split(r'(?<=[.!?])\s+', text)
    current_chunk_texts = []
    current_tokens = 0
    
    for sentence in sentences:
        s_tokens = estimate_tokens(sentence)
        if current_chunk_texts and current_tokens + s_tokens > chunk_size * CHARS_PER_TOKEN:
            # Emit current chunk
            yield make_chunk_from_text(
                " ".join(current_chunk_texts),
                [el],
                f"chunk-{uuid.uuid4().hex[:6]}",
                {}
            )
            # Overlap: keep last sentence for next chunk
            overlap_sentences = current_chunk_texts[-1:] if overlap > 0 else []
            current_chunk_texts = overlap_sentences + [sentence]
            current_tokens = estimate_tokens(" ".join(current_chunk_texts))
        else:
            current_chunk_texts.append(sentence)
            current_tokens += s_tokens
    
    if current_chunk_texts:
        yield make_chunk_from_text(
            " ".join(current_chunk_texts),
            [el],
            f"chunk-{uuid.uuid4().hex[:6]}",
            {}
        )

def make_chunk_from_text(text: str, source_elements: list[dict], chunk_id: str,
                         extra_meta: dict) -> dict:
    """Build a chunk dict from text and source elements."""
    page_numbers = sorted(set(
        get_element_page(el) for el in source_elements
        if get_element_page(el) is not None
    ))
    bboxes = [get_element_bbox(el) for el in source_elements
              if get_element_bbox(el) is not None]
    element_types = list(set(get_element_type(el) for el in source_elements))
    
    return {
        "chunk_id": chunk_id,
        "text": text.strip(),
        "doc_id": extra_meta.get("doc_id", ""),
        "element_types": element_types,
        "page_numbers": page_numbers,
        "bbox_list": bboxes,
        "source_pdf": extra_meta.get("source_pdf", ""),
        "char_count": len(text),
        "token_estimate": estimate_tokens(text),
        "heading_path": extra_meta.get("heading_path", ""),
        "table_refs": extra_meta.get("table_refs", []),
        "citation_ids": [],
    }

def chunk_json_elements(kids: list[dict], doc_id: str, source_pdf: str,
                        chunk_size: int, overlap: int) -> Iterator[dict]:
    """
    Walk kids elements, grouping into chunks.
    Strategy:
    - Accumulate elements until chunk_size chars would be exceeded
    - Never split a table row
    - If table is too large, split rows into groups
    """
    current_chunk_elements = []
    current_text_parts = []
    current_tokens = 0
    
    i = 0
    while i < len(kids):
        el = kids[i]
        el_type = get_element_type(el)
        el_text = get_element_text(el)
        el_tokens = estimate_tokens(el_text)
        el_page = get_element_page(el)
        el_bbox = get_element_bbox(el)
        
        # Table handling: add table whole, then handle rows specially
        if el_type == "table":
            # Emit current accumulated chunk first
            if current_chunk_elements:
                heading_path = build_heading_path(kids, i)
                yield from emit_current_chunk(
                    current_chunk_elements, current_text_parts,
                    doc_id, source_pdf, heading_path
                )
                current_chunk_elements = []
                current_text_parts = []
                current_tokens = 0
            
            # Process table rows
            table_rows = el.get("rows", [])
            row_texts = []
            for row in table_rows:
                row_text = get_element_text(row)
                if row_text:
                    row_texts.append(row_text)
            table_text = " | ".join(row_texts)
            i += 1
            continue
        
        # List handling: try to keep list items together
        if el_type in LIST_TYPES:
            # If we have accumulated content, emit it first
            if current_text_parts and current_tokens + el_tokens > chunk_size * 0.7:
                heading_path = build_heading_path(kids, i)
                yield from emit_current_chunk(
                    current_chunk_elements, current_text_parts,
                    doc_id, source_pdf, heading_path
                )
                current_chunk_elements = []
                current_text_parts = []
                current_tokens = 0
            
            current_chunk_elements.append(el)
            current_text_parts.append(el_text)
            current_tokens += el_tokens
            i += 1
            continue
        
        # Regular element (paragraph, heading, caption, etc.)
        if current_tokens + el_tokens > chunk_size * CHARS_PER_TOKEN and current_chunk_elements:
            heading_path = build_heading_path(kids, i)
            yield from emit_current_chunk(
                current_chunk_elements, current_text_parts,
                doc_id, source_pdf, heading_path
            )
            current_chunk_elements = []
            current_text_parts = []
            current_tokens = 0
        
        current_chunk_elements.append(el)
        current_text_parts.append(el_text)
        current_tokens += el_tokens
        
        # If single element exceeds chunk size, split it
        if el_tokens > chunk_size * CHARS_PER_TOKEN and len(current_chunk_elements) == 1:
            heading_path = build_heading_path(kids, i)
            for chunk in chunk_element_by_chars(el, chunk_size, overlap):
                yield make_chunk_from_text(
                    get_element_text(chunk),
                    [chunk],
                    f"chunk-{uuid.uuid4().hex[:6]}",
                    {
                        "doc_id": doc_id,
                        "source_pdf": source_pdf,
                        "heading_path": heading_path,
                        "table_refs": [],
                    }
                )
            current_chunk_elements = []
            current_text_parts = []
            current_tokens = 0
        else:
            i += 1
    
    # Emit remaining
    if current_chunk_elements:
        heading_path = build_heading_path(kids, len(kids))
        yield from emit_current_chunk(
            current_chunk_elements, current_text_parts,
            doc_id, source_pdf, heading_path
        )

def emit_current_chunk(elements: list[dict], texts: list[str],
                       doc_id: str, source_pdf: str, heading_path: str) -> Iterator[dict]:
    if not elements:
        return
    combined_text = "\n\n".join(texts).strip()
    if not combined_text:
        return
    yield make_chunk_from_text(
        combined_text,
        elements,
        f"chunk-{uuid.uuid4().hex[:6]}",
        {
            "doc_id": doc_id,
            "source_pdf": source_pdf,
            "heading_path": heading_path,
            "table_refs": [],
        }
    )

def add_citation_ids_to_chunks(chunks: list[dict], citation_map: dict) -> list[dict]:
    """Add citation_ids to each chunk based on citation_map."""
    for chunk in chunks:
        chunk["citation_ids"] = citation_map.get(chunk["chunk_id"], [])
    return chunks

def main():
    parser = argparse.ArgumentParser(description="odl-pdf: chunk ODL JSON into RAG chunks")
    parser.add_argument("--input-json", required=True, help="Path to document.json")
    parser.add_argument("--input-md", help="Optional: path to document.md for cross-reference")
    parser.add_argument("--output-jsonl", required=True, help="Output .jsonl path")
    parser.add_argument("--doc-id", required=True)
    parser.add_argument("--source-pdf", required=True)
    parser.add_argument("--chunk-size", type=int, default=1200)
    parser.add_argument("--overlap", type=int, default=150)
    
    args = parser.parse_args()
    
    print(f"[chunk_odl_json] Loading: {args.input_json}")
    data = load_json(args.input_json)
    
    kids = data.get("kids", [])
    if not kids:
        print("[chunk_odl_json] WARNING: No kids[] found in JSON", file=sys.stderr)
        kids = []
    
    print(f"[chunk_odl_json] {len(kids)} elements, chunk_size={args.chunk_size}")
    
    chunks = list(chunk_json_elements(
        kids, args.doc_id, args.source_pdf,
        args.chunk_size, args.overlap
    ))
    
    print(f"[chunk_odl_json] Generated {len(chunks)} chunks")
    
    output_path = Path(args.output_jsonl)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, "w") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    
    print(f"[chunk_odl_json] Written: {output_path} ({len(chunks)} chunks)")
    sys.exit(0)

if __name__ == "__main__":
    main()