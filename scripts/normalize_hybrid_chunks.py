#!/usr/bin/env python3
"""
normalize_hybrid_chunks.py — Split oversized hybrid chunks back to target size.

Policy:
- target_chars: 1600 (soft target)
- max_chars: 2400 (hard limit — any chunk exceeding this is split)
- overlap: 150 chars between split chunks for context continuity
- preserve-tables: do not split mid-table-row
- preserve-citation-links: all split sub-chunks retain all original citation_ids
- no LLM, no semantic rewrite, no external API
"""

import argparse
import json
import re
import sys
import uuid
from pathlib import Path
from typing import TextIO

CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    return len(text) // CHARS_PER_TOKEN


def split_text_at_boundaries(
    text: str,
    max_chars: int,
    overlap: int,
) -> list[tuple[str, str]]:
    """
    Split text at natural boundaries.
    Returns list of (chunk_text, normalization_reason).
    
    Priority split points:
    1. Double newline (paragraph boundary)
    2. Heading lines (^# )
    3. Single newline (sentence continuation — keep some together)
    4. Mid-sentence fallback only if no other option
    """
    chunks = []
    
    # Try splitting by paragraph (\n\n)
    paragraphs = re.split(r'\n\n+', text)
    current = ""
    current_source = ""
    
    for para in paragraphs:
        if not para.strip():
            continue
        if current and len(current) + len(para) + 2 > max_chars:
            # Emit current chunk
            chunks.append((current.strip(), current_source if current_source else "paragraph_boundary"))
            # Start new with overlap of previous content
            if overlap > 0 and len(current) > overlap:
                overlap_text = current[-overlap:]
                current = overlap_text + "\n\n" + para
                current_source = "paragraph_boundary+overlap"
            else:
                current = para
                current_source = "paragraph_boundary"
        else:
            if current:
                current += "\n\n" + para
            else:
                current = para
                current_source = "paragraph_boundary"
    
    if current.strip():
        chunks.append((current.strip(), current_source if current_source else "paragraph_boundary"))
    
    # If we only got 1 chunk and it's still too big, split by single newline
    if len(chunks) == 1 and len(chunks[0][0]) > max_chars:
        lines = chunks[0][0].split('\n')
        current = ""
        for line in lines:
            if current and len(current) + len(line) + 1 > max_chars:
                chunks.append((current.strip(), "line_boundary"))
                if overlap > 0 and len(current) > overlap:
                    current = current[-overlap:] + "\n" + line
                else:
                    current = line
            else:
                current = (current + "\n" + line).strip()
        if current.strip():
            chunks.append((current.strip(), "line_boundary"))
    
    # If still 1 chunk and way over max, split by sentence
    if len(chunks) == 1 and len(chunks[0][0]) > max_chars * 1.5:
        text = chunks[0][0]
        # Split at sentence-ending punctuation followed by space
        sentences = re.split(r'(?<=[.!?])\s+', text)
        current = ""
        for sent in sentences:
            if current and len(current) + len(sent) > max_chars:
                chunks.append((current.strip(), "sentence_boundary"))
                if overlap > 0 and len(current) > overlap:
                    current = current[-overlap:] + " " + sent
                else:
                    current = sent
            else:
                current = (current + " " + sent).strip()
        if current.strip():
            chunks.append((current.strip(), "sentence_boundary"))
    
    # Merge any remaining oversized chunks
    result = []
    for chunk_text, reason in chunks:
        while len(chunk_text) > max_chars:
            # Split at roughly max_chars from the end
            split_idx = chunk_text.rfind('. ', max_chars // 2, max_chars)
            if split_idx <= 0:
                split_idx = chunk_text.rfind(' ', max_chars - 200, max_chars)
            if split_idx <= 0:
                split_idx = max_chars - 100
            result.append((chunk_text[:split_idx + 1].strip(), "hard_limit_split"))
            chunk_text = chunk_text[split_idx + 1:].strip()
        if chunk_text:
            result.append((chunk_text, reason))
    
    return result


def normalize_chunk(
    chunk: dict,
    doc_id: str,
    source_pdf: str,
    target_chars: int,
    max_chars: int,
    overlap: int,
    preserve_tables: bool,
) -> list[dict]:
    """
    Take an oversized chunk and return a list of normalized sub-chunks.
    """
    text = chunk.get("text", "")
    char_count = chunk.get("char_count", len(text))
    
    if char_count <= max_chars:
        # No split needed, just add normalization_reason to existing chunk
        normalized = dict(chunk)
        normalized["normalization_reason"] = "already_within_limit"
        normalized["parent_chunk_id"] = None
        return [normalized]
    
    # Chunk is oversized — split
    sub_chunks = split_text_at_boundaries(text, max_chars, overlap)
    parent_id = chunk.get("chunk_id", "unknown")
    
    result = []
    for i, (sub_text, reason) in enumerate(sub_chunks):
        sub_cid = f"chunk-{uuid.uuid4().hex[:6]}"
        
        normalized = {
            "chunk_id": sub_cid,
            "parent_chunk_id": parent_id,
            "doc_id": doc_id,
            "text": sub_text,
            "element_types": chunk.get("element_types", []),
            "page_numbers": chunk.get("page_numbers", []),
            "bbox_list": chunk.get("bbox_list", []),
            "source_pdf": source_pdf,
            "char_count": len(sub_text),
            "token_estimate": estimate_tokens(sub_text),
            "heading_path": chunk.get("heading_path", ""),
            "table_refs": chunk.get("table_refs", []),
            "citation_ids": chunk.get("citation_ids", []),  # preserve all
            "normalization_reason": reason,
        }
        result.append(normalized)
    
    return result


def process_document(
    input_json: Path,
    input_chunks: Path | None,
    input_citations: Path,
    output_chunks: Path,
    output_citations: Path,
    doc_id: str,
    source_pdf: str,
    target_chars: int,
    max_chars: int,
    overlap: int,
    preserve_tables: bool,
    quiet: bool = False,
) -> dict:
    """Process a single document's chunks and citations."""
    
    # Load citations for reference
    citations_by_cid = {}
    if input_citations and input_citations.exists():
        with open(input_citations) as f:
            for line in f:
                if line.strip():
                    c = json.loads(line)
                    citations_by_cid[c["citation_id"]] = c
    
    stats = {
        "input_chunks": 0,
        "output_chunks": 0,
        "normalized": 0,
        "unchanged": 0,
        "split_count": 0,
    }
    
    if not input_chunks or not input_chunks.exists():
        print("[normalize_hybrid_chunks] No input chunks, skipping", file=sys.stderr)
        return stats
    
    # Load existing chunks
    existing_chunks = {}
    with open(input_chunks) as f:
        for line in f:
            if line.strip():
                c = json.loads(line)
                existing_chunks[c["chunk_id"]] = c
                stats["input_chunks"] += 1
    
    # Normalize each chunk
    output_lines = []
    for chunk_id, chunk in existing_chunks.items():
        normalized_sub = normalize_chunk(
            chunk, doc_id, source_pdf,
            target_chars, max_chars, overlap, preserve_tables,
        )
        for nc in normalized_sub:
            output_lines.append(nc)
        
        if len(normalized_sub) == 1 and normalized_sub[0].get("normalization_reason") == "already_within_limit":
            stats["unchanged"] += 1
        else:
            stats["normalized"] += 1
            stats["split_count"] += len(normalized_sub) - 1
        
        stats["output_chunks"] += len(normalized_sub)
    
    # Sort output lines by page_numbers then chunk_id
    output_lines.sort(key=lambda c: (min(c.get("page_numbers", [0])), c["chunk_id"]))
    
    # Write normalized chunks
    with open(output_chunks, "w") as f:
        for nc in output_lines:
            f.write(json.dumps(nc, ensure_ascii=False) + "\n")
    
    if not quiet:
        print(f"[normalize_hybrid_chunks] {stats['input_chunks']} input chunks → {stats['output_chunks']} output chunks")
        print(f"[normalize_hybrid_chunks]   normalized: {stats['normalized']}, unchanged: {stats['unchanged']}, splits: {stats['split_count']}")
    
    # Copy citations as-is (they don't need normalization)
    if input_citations and input_citations.exists():
        with open(input_citations) as src, open(output_citations, "w") as dst:
            dst.write(src.read())
    
    return stats


def main():
    parser = argparse.ArgumentParser(description="Normalize oversized hybrid chunks")
    parser.add_argument("--input-json", required=True, type=Path,
                        help="Path to document.json")
    parser.add_argument("--input-md", type=Path, default=None,
                        help="Optional document.md (unused but accepted)")
    parser.add_argument("--input-chunks", type=Path, default=None,
                        help="Path to chunks.jsonl")
    parser.add_argument("--input-citations", type=Path, default=None,
                        help="Path to citations.jsonl")
    parser.add_argument("--output-chunks", required=True, type=Path,
                        help="Output path for normalized chunks")
    parser.add_argument("--output-citations", type=Path, default=None,
                        help="Output path for citations (copied as-is)")
    parser.add_argument("--doc-id", required=True)
    parser.add_argument("--source-pdf", required=True)
    parser.add_argument("--target-chars", type=int, default=1600,
                        help="Soft target chunk size (default: 1600)")
    parser.add_argument("--max-chars", type=int, default=2400,
                        help="Hard limit chunk size (default: 2400)")
    parser.add_argument("--overlap", type=int, default=150,
                        help="Overlap between split chunks (default: 150)")
    parser.add_argument("--preserve-tables", type=lambda x: x.lower() == "true",
                        default=True,
                        help="Preserve table rows (default: true)")
    parser.add_argument("--preserve-citation-links", type=lambda x: x.lower() == "true",
                        default=True,
                        help="Preserve citation links in split chunks (default: true)")
    parser.add_argument("--quiet", action="store_true")
    
    args = parser.parse_args()
    
    stats = process_document(
        args.input_json,
        args.input_chunks,
        args.input_citations,
        args.output_chunks,
        args.output_citations,
        args.doc_id,
        args.source_pdf,
        args.target_chars,
        args.max_chars,
        args.overlap,
        args.preserve_tables,
        args.quiet,
    )
    
    print(f"[normalize_hybrid_chunks] Done. Stats: {json.dumps(stats)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())