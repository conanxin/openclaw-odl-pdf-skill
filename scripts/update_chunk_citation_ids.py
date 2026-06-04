#!/usr/bin/env python3
"""
odl-pdf skill: update_chunk_citation_ids.py
Second pass: read citations.jsonl and back-populate citation_ids in chunks.jsonl.

Usage:
    python3 update_chunk_citation_ids.py --chunks-jsonl <chunks.jsonl>
                                          --citations-jsonl <citations.jsonl>
                                          --output <chunks_updated.jsonl>
"""

import argparse
import json
from pathlib import Path

def load_jsonl(path: str) -> list[dict]:
    results = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                results.append(json.loads(line))
    return results

def write_jsonl(items: list[dict], output_path: str) -> None:
    with open(output_path, "w") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

def main():
    parser = argparse.ArgumentParser(description="odl-pdf: back-populate citation_ids into chunks")
    parser.add_argument("--chunks-jsonl", required=True)
    parser.add_argument("--citations-jsonl", required=True)
    parser.add_argument("--output", required=True)
    
    args = parser.parse_args()
    
    chunks = load_jsonl(args.chunks_jsonl)
    citations = load_jsonl(args.citations_jsonl)
    
    # Build chunk_id → set of citation_ids mapping
    chunk_to_cite_ids = {}
    for cite in citations:
        for chunk_id in cite.get("chunk_ids", []):
            if chunk_id not in chunk_to_cite_ids:
                chunk_to_cite_ids[chunk_id] = set()
            chunk_to_cite_ids[chunk_id].add(cite["citation_id"])
    
    # Update each chunk with its citation_ids
    updated = 0
    for chunk in chunks:
        cid = chunk.get("chunk_id")
        if cid in chunk_to_cite_ids:
            chunk["citation_ids"] = sorted(chunk_to_cite_ids[cid])
            updated += 1
        else:
            # Keep existing citation_ids (may be empty list)
            if "citation_ids" not in chunk:
                chunk["citation_ids"] = []
    
    write_jsonl(chunks, args.output)
    print(f"[update_chunk_citation_ids] Updated {updated}/{len(chunks)} chunks with citation_ids")
    print(f"[update_chunk_citation_ids] Written: {args.output}")

if __name__ == "__main__":
    main()