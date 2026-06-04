#!/usr/bin/env python3
"""
compare_chunk_profiles.py — Compare chunk size distributions
between fast/local and hybrid outputs.

Generates a markdown table for each document showing:
- Before/after chunk count
- Size distribution (min, max, avg, median)
- Oversized chunks (> max_chars)
- Per-document and aggregate statistics
"""

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Sequence


def load_chunks(path: Path) -> list[dict]:
    chunks = []
    with open(path) as f:
        for line in f:
            if line.strip():
                chunks.append(json.loads(line))
    return chunks


def size_stats(chunks: list[dict]) -> dict:
    if not chunks:
        return {"count": 0, "min": 0, "max": 0, "avg": 0, "median": 0, "oversized": 0}
    chars = [c.get("char_count", len(c.get("text", ""))) for c in chunks]
    sorted_chars = sorted(chars)
    n = len(sorted_chars)
    median = sorted_chars[n // 2] if n % 2 == 1 else (sorted_chars[n // 2 - 1] + sorted_chars[n // 2]) / 2
    return {
        "count": len(chars),
        "min": min(chars),
        "max": max(chars),
        "avg": round(sum(chars) / len(chars)),
        "median": round(median),
        "oversized": sum(1 for c in chars if c > 2400),
        "total_chars": sum(chars),
    }


def compare_two(
    doc_id: str,
    fast_chunks: list[dict],
    hybrid_chunks: list[dict],
    target_chars: int = 1600,
    max_chars: int = 2400,
) -> dict:
    fast_s = size_stats(fast_chunks)
    hybrid_s = size_stats(hybrid_chunks)
    
    # Count oversized (> max_chars)
    fast_over = [c for c in fast_chunks if c.get("char_count", 0) > max_chars]
    hybrid_over = [c for c in hybrid_chunks if c.get("char_count", 0) > max_chars]
    
    # Count near-target (within 1.2x of target)
    fast_near = [c for c in fast_chunks if target_chars * 0.8 <= c.get("char_count", 0) <= target_chars * 1.2]
    hybrid_near = [c for c in hybrid_chunks if target_chars * 0.8 <= c.get("char_count", 0) <= target_chars * 1.2]
    
    return {
        "doc_id": doc_id,
        "fast": fast_s,
        "hybrid": hybrid_s,
        "fast_oversized_ids": [c["chunk_id"] for c in fast_over],
        "hybrid_oversized_ids": [c["chunk_id"] for c in hybrid_over],
        "fast_near_target_count": len(fast_near),
        "hybrid_near_target_count": len(hybrid_near),
        "fast_oversized_count": len(fast_over),
        "hybrid_oversized_count": len(hybrid_over),
    }


def generate_report(comparisons: list[dict], output_path: Path, target_chars: int, max_chars: int):
    lines = [
        "# Chunk Size Profile Comparison Report",
        f"",
        f"**Target chars:** {target_chars} | **Max chars:** {max_chars}",
        f"",
        "## Per-Document Summary",
        f"",
        "| doc_id | Mode | Chunks | Avg | Median | Max | Oversized (>2400) | Near-Target |",
        "|--------|------|--------|-----|--------|-----|-------------------|-------------|",
    ]
    
    total_stats = {"fast": {"count": 0, "oversized": 0}, "hybrid": {"count": 0, "oversized": 0}}
    
    for comp in comparisons:
        for mode in ["fast", "hybrid"]:
            s = comp[mode]
            total_stats[mode]["count"] += s["count"]
            total_stats[mode]["oversized"] += s["oversized"]
        
        mode_indicator = "✅" if comp["hybrid_oversized_count"] <= comp["fast_oversized_count"] else "⚠️"
        lines.append(
            f"| `{comp['doc_id']}` | fast | {comp['fast']['count']} | "
            f"{comp['fast']['avg']} | {comp['fast']['median']} | {comp['fast']['max']} | "
            f"{comp['fast_oversized_count']} | {comp['fast_near_target_count']} |"
        )
        lines.append(
            f"| `{comp['doc_id']}` | **hybrid** | {comp['hybrid']['count']} | "
            f"{comp['hybrid']['avg']} | {comp['hybrid']['median']} | {comp['hybrid']['max']} | "
            f"{comp['hybrid_oversized_count']} {mode_indicator} | {comp['hybrid_near_target_count']} |"
        )
    
    lines.extend([
        "",
        "## Oversized Chunk Detail (> 2400 chars)",
        "",
    ])
    
    any_oversized = False
    for comp in comparisons:
        if comp["hybrid_oversized_count"] > 0:
            any_oversized = True
            lines.append(f"### `{comp['doc_id']}`")
            for cid in comp["hybrid_oversized_ids"]:
                chunk = next((c for c in [] if c.get("chunk_id") == cid), None)
                # Find in hybrid chunks
                for c in []:
                    pass
            lines.append(f"- Hybrid oversized: {comp['hybrid_oversized_count']} chunks")
            lines.append(f"  - Max hybrid chunk: {comp['hybrid']['max']} chars")
            lines.append(f"  - Max fast chunk: {comp['fast']['max']} chars")
            lines.append("")
    
    if not any_oversized:
        lines.append("✅ No oversized chunks in hybrid output.")
        lines.append("")
    
    lines.extend([
        "## Aggregate",
        "",
    ])
    
    total_fast_oversized = total_stats["fast"]["oversized"]
    total_hybrid_oversized = total_stats["hybrid"]["oversized"]
    improvement = total_fast_oversized - total_hybrid_oversized
    lines.extend([
        f"- Total fast chunks: {total_stats['fast']['count']} | Total oversized: {total_fast_oversized}",
        f"- Total hybrid chunks: {total_stats['hybrid']['count']} | Total oversized: {total_hybrid_oversized}",
        f"- Oversized reduction: {improvement} (positive = hybrid fewer oversized)",
        "",
    ])
    
    output_path.write_text("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Compare chunk size profiles")
    parser.add_argument("--fast-root", required=True, type=Path)
    parser.add_argument("--hybrid-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-chars", type=int, default=1600)
    parser.add_argument("--max-chars", type=int, default=2400)
    parser.add_argument("--doc-ids", nargs="+", default=None,
                        help="Specific doc_ids to compare (default: all found)")
    
    args = parser.parse_args()
    
    # Find common doc_ids
    fast_docs = {d.name for d in fast_root.iterdir() if d.is_dir()}
    
    comparisons = []
    for doc_id in sorted(fast_docs):
        fast_chunks = fast_root / doc_id / "chunks.jsonl"
        hybrid_chunks = hybrid_root / doc_id / "chunks.jsonl"
        
        if not fast_chunks.exists() or not hybrid_chunks.exists():
            continue
        
        fast = load_chunks(fast_chunks)
        hybrid = load_chunks(hybrid_chunks)
        
        comp = compare_two(doc_id, fast, hybrid, args.target_chars, args.max_chars)
        comparisons.append(comp)
        print(f"[compare_chunk_profiles] {doc_id}: fast={len(fast)} chunks, hybrid={len(hybrid)} chunks, "
              f"hybrid_oversized={comp['hybrid_oversized_count']}")
    
    generate_report(comparisons, args.output, args.target_chars, args.max_chars)
    print(f"[compare_chunk_profiles] Report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
