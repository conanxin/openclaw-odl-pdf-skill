#!/usr/bin/env python3
"""
validate_chunk_size_policy.py — Validate that normalized chunks
meet the target/max size policy.

Exit codes:
  0 = ALL PASS
  1 = some chunks exceed max_chars (FAIL)
  2 = no chunks file found
"""

import argparse
import json
import sys
from pathlib import Path


def validate_chunks(
    chunks_path: Path,
    target_chars: int,
    max_chars: int,
) -> dict:
    """Validate chunk sizes and return a dict of results."""
    
    result = {
        "path": str(chunks_path),
        "target_chars": target_chars,
        "max_chars": max_chars,
        "total": 0,
        "pass": 0,
        "fail": 0,
        "warnings": 0,
        "oversized_chunks": [],
        "too_small_chunks": [],
        "missing_parent_chunk_id": [],
    }
    
    if not chunks_path.exists():
        result["error"] = "FILE_NOT_FOUND"
        return result
    
    with open(chunks_path) as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            try:
                chunk = json.loads(line)
            except json.JSONDecodeError as e:
                result["fail"] += 1
                result.setdefault("parse_errors", []).append(f"Line {i+1}: {e}")
                continue
            
            result["total"] += 1
            char_count = chunk.get("char_count", len(chunk.get("text", "")))
            chunk_id = chunk.get("chunk_id", f"line_{i+1}")
            
            if char_count > max_chars:
                result["fail"] += 1
                result["oversized_chunks"].append({
                    "chunk_id": chunk_id,
                    "char_count": char_count,
                    "over_by": char_count - max_chars,
                    "normalization_reason": chunk.get("normalization_reason", "unknown"),
                    "parent_chunk_id": chunk.get("parent_chunk_id"),
                })
            elif char_count > target_chars * 1.5:
                result["warnings"] += 1
            elif char_count < 30:
                result["warnings"] += 1
                result["too_small_chunks"].append({
                    "chunk_id": chunk_id,
                    "char_count": char_count,
                })
            
            if chunk.get("normalization_reason") == "already_within_limit":
                result["pass"] += 1
            
            # Check required fields
            for field in ["chunk_id", "doc_id", "text", "source_pdf"]:
                if field not in chunk:
                    result["fail"] += 1
                    result.setdefault("missing_fields", []).append(
                        f"{chunk_id}: missing {field}"
                    )
    
    return result


def print_result(r: dict):
    print(f"[validate_chunk_size_policy] File: {r['path']}")
    print(f"[validate_chunk_size_policy]   Total: {r['total']} | Pass: {r['pass']} | "
          f"Fail: {r['fail']} | Warnings: {r['warnings']}")
    
    if r.get("oversized_chunks"):
        print(f"[validate_chunk_size_policy]   ❌ OVERSIZED ({len(r['oversized_chunks'])} chunks > {r['max_chars']} chars):")
        for oc in r["oversized_chunks"][:5]:
            print(f"         {oc['chunk_id']}: {oc['char_count']} chars "
                  f"(+{oc['over_by']} over limit, reason={oc['normalization_reason']})")
        if len(r["oversized_chunks"]) > 5:
            print(f"         ... and {len(r['oversized_chunks'])-5} more")
    
    if r.get("too_small_chunks"):
        print(f"[validate_chunk_size_policy]   ⚠️ Too small ({len(r['too_small_chunks'])} chunks < 30 chars):")
        for sc in r["too_small_chunks"][:3]:
            print(f"         {sc['chunk_id']}: {sc['char_count']} chars")
    
    if r.get("missing_fields"):
        print(f"[validate_chunk_size_policy]   ❌ Missing fields:")
        for mf in r["missing_fields"][:5]:
            print(f"         {mf}")
    
    if r.get("error") == "FILE_NOT_FOUND":
        print(f"[validate_chunk_size_policy]   ❌ File not found: {r['path']}")


def main():
    parser = argparse.ArgumentParser(description="Validate chunk size policy")
    parser.add_argument("--chunks-jsonl", required=True, type=Path)
    parser.add_argument("--target-chars", type=int, default=1600)
    parser.add_argument("--max-chars", type=int, default=2400)
    parser.add_argument("--strict", action="store_true",
                        help="Treat warnings as failures")
    
    args = parser.parse_args()
    
    result = validate_chunks(args.chunks_jsonl, args.target_chars, args.max_chars)
    print_result(result)
    
    if result["fail"] > 0:
        print(f"[validate_chunk_size_policy] ❌ FAIL: {result['fail']} chunks exceed max_chars ({args.max_chars})")
        return 1
    elif result["warnings"] > 0 and args.strict:
        print(f"[validate_chunk_size_policy] ⚠️ STRICT: {result['warnings']} warning chunks")
        return 1
    else:
        print(f"[validate_chunk_size_policy] ✅ PASS")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
