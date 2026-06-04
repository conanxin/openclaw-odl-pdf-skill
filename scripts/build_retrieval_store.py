#!/usr/bin/env python3
"""
build_retrieval_store.py — Build SQLite retrieval store from ODL-4B normalized chunks.
No new dependencies. Uses only stdlib + sqlite3.
"""

import argparse
import json
import os
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

CHARS_PER_TOKEN = 4


def get_files(doc_dir: Path, prefer_normalized: bool):
    """Find chunks and citations files in a doc directory."""
    if prefer_normalized:
        chunks = doc_dir / "normalized_chunks.jsonl"
        citations = doc_dir / "normalized_citations.jsonl"
        if not chunks.exists():
            chunks = doc_dir / "chunks.jsonl"
        if not citations.exists():
            citations = doc_dir / "citations.jsonl"
    else:
        chunks = doc_dir / "chunks.jsonl"
        citations = doc_dir / "normalized_citations.jsonl"
        if not chunks.exists():
            chunks = doc_dir / "normalized_chunks.jsonl"
        if not citations.exists():
            citations = doc_dir / "citations.jsonl"
    
    doc_md = doc_dir / "document.md"
    if not doc_md.exists():
        # Try {doc_id}.md
        doc_md_candidate = doc_dir.parent / doc_dir.name
        for ext in [".md", ".html"]:
            p = doc_dir / f"{doc_dir.name}{ext}"
            if p.exists():
                doc_md = p
                break
    
    return {
        "chunks": chunks if chunks.exists() else None,
        "citations": citations if citations.exists() else None,
        "document_md": doc_md if doc_md.exists() else None,
    }


def init_sqlite(db_path: Path) -> sqlite3.Connection:
    """Create tables. Uses json1 extension if available for JSON extraction."""
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    
    # documents table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            doc_id TEXT PRIMARY KEY,
            source_pdf TEXT NOT NULL,
            title TEXT,
            source_type TEXT NOT NULL,
            created_at TEXT NOT NULL,
            chunk_count INTEGER DEFAULT 0,
            citation_count INTEGER DEFAULT 0,
            normalization_mode TEXT
        )
    """)
    
    # chunks table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            chunk_id TEXT PRIMARY KEY,
            parent_chunk_id TEXT,
            doc_id TEXT NOT NULL,
            text TEXT NOT NULL,
            char_count INTEGER NOT NULL,
            token_estimate INTEGER NOT NULL,
            page_numbers_json TEXT NOT NULL,
            bbox_list_json TEXT NOT NULL,
            citation_ids_json TEXT NOT NULL,
            element_types_json TEXT NOT NULL,
            heading_path_json TEXT,
            source_pdf TEXT NOT NULL,
            normalization_reason TEXT,
            FOREIGN KEY (doc_id) REFERENCES documents(doc_id)
        )
    """)
    
    # citations table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS citations (
            citation_id TEXT PRIMARY KEY,
            doc_id TEXT NOT NULL,
            source_pdf TEXT NOT NULL,
            page_number INTEGER NOT NULL,
            bbox_json TEXT NOT NULL,
            element_type TEXT,
            element_index INTEGER,
            text_preview TEXT,
            full_text TEXT,
            chunk_ids_json TEXT NOT NULL,
            FOREIGN KEY (doc_id) REFERENCES documents(doc_id)
        )
    """)
    
    # retrieval_runs table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS retrieval_runs (
            run_id TEXT PRIMARY KEY,
            query TEXT NOT NULL,
            created_at TEXT NOT NULL,
            result_count INTEGER DEFAULT 0,
            notes TEXT,
            retrieval_method TEXT
        )
    """)
    
    # Check FTS5 availability
    fts_available = False
    try:
        conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(chunk_id UNIQUE, text, tokenize='porter unicode61')")
        conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS citations_fts USING fts5(citation_id UNIQUE, text_preview, tokenize='porter unicode61')")
        conn.commit()
        fts_available = True
        print("[build_retrieval_store] FTS5: available ✅")
    except sqlite3.OperationalError as e:
        print(f"[build_retrieval_store] FTS5: not available ({e}) — will use keyword fallback")
        try:
            # Try simpler FTS4
            conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts4(content='chunks', tokenize='porter unicode61')")
            conn.commit()
            fts_available = True
            print("[build_retrieval_store] FTS4: available ✅")
        except sqlite3.OperationalError:
            print("[build_retrieval_store] FTS: not available — will use pure Python scoring")
    
    conn.commit()
    return conn, fts_available


def build_store(input_root: Path, output_dir: Path, store_name: str, prefer_normalized: bool, include_citations: bool):
    """Build the retrieval store from all documents in input_root."""
    output_dir.mkdir(parents=True, exist_ok=True)
    db_path = output_dir / f"{store_name}.sqlite"
    manifest_path = output_dir / "retrieval_manifest.json"
    log_path = output_dir / "build_log.json"
    
    # Remove existing db
    if db_path.exists():
        db_path.unlink()
    
    conn, fts_available = init_sqlite(db_path)
    
    build_log = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "input_root": str(input_root),
        "output_dir": str(output_dir),
        "store_name": store_name,
        "prefer_normalized": prefer_normalized,
        "fts_available": fts_available,
        "documents": [],
        "errors": [],
    }
    
    # Find all doc directories
    doc_dirs = sorted([d for d in input_root.iterdir() if d.is_dir()])
    total_chunks = 0
    total_citations = 0
    
    for doc_dir in doc_dirs:
        doc_id = doc_dir.name
        files = get_files(doc_dir, prefer_normalized)
        
        if not files["chunks"]:
            print(f"[build_retrieval_store] Skipping {doc_id}: no chunks file found")
            build_log["errors"].append(f"{doc_id}: no chunks file")
            continue
        
        print(f"[build_retrieval_store] Processing: {doc_id}")
        
        # Load chunks
        chunks_data = []
        with open(files["chunks"]) as f:
            for line in f:
                if line.strip():
                    try:
                        chunks_data.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
        
        # Load citations
        citations_data = []
        if files["citations"] and include_citations:
            with open(files["citations"]) as f:
                for line in f:
                    if line.strip():
                        try:
                            citations_data.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
        
        # Register document
        source_pdf = chunks_data[0].get("source_pdf", doc_id) if chunks_data else doc_id
        conn.execute(
            "INSERT OR IGNORE INTO documents (doc_id, source_pdf, title, source_type, created_at, chunk_count, citation_count, normalization_mode) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                doc_id,
                source_pdf,
                doc_id,
                "hybrid-normalized",
                datetime.now(timezone.utc).isoformat(),
                len(chunks_data),
                len(citations_data),
                "hybrid-normalized" if prefer_normalized else "fast-local",
            )
        )
        
        # Register chunks
        chunk_count = 0
        for chunk in chunks_data:
            chunk_id = chunk.get("chunk_id", f"chunk-{uuid.uuid4().hex[:6]}")
            page_numbers_json = json.dumps(chunk.get("page_numbers", []))
            bbox_list_json = json.dumps(chunk.get("bbox_list", []))
            citation_ids_json = json.dumps(chunk.get("citation_ids", []))
            element_types_json = json.dumps(chunk.get("element_types", []))
            heading_path_json = json.dumps(chunk.get("heading_path", ""))
            
            conn.execute("""
                INSERT OR IGNORE INTO chunks
                (chunk_id, parent_chunk_id, doc_id, text, char_count, token_estimate,
                 page_numbers_json, bbox_list_json, citation_ids_json, element_types_json,
                 heading_path_json, source_pdf, normalization_reason)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                chunk_id,
                chunk.get("parent_chunk_id"),
                chunk.get("doc_id", doc_id),
                chunk.get("text", ""),
                chunk.get("char_count", len(chunk.get("text", ""))),
                chunk.get("token_estimate", len(chunk.get("text", "")) // CHARS_PER_TOKEN),
                page_numbers_json,
                bbox_list_json,
                citation_ids_json,
                element_types_json,
                heading_path_json,
                source_pdf,
                chunk.get("normalization_reason"),
            ))
            chunk_count += 1
        
        # Register citations
        citation_count = 0
        for citation in citations_data:
            citation_id = citation.get("citation_id", f"cite-{uuid.uuid4().hex[:8]}")
            bbox_json = json.dumps(citation.get("bbox", []))
            chunk_ids_json = json.dumps(citation.get("chunk_ids", citation.get("chunk_ids_json", [])))
            
            conn.execute("""
                INSERT OR IGNORE INTO citations
                (citation_id, doc_id, source_pdf, page_number, bbox_json, element_type,
                 element_index, text_preview, full_text, chunk_ids_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                citation_id,
                citation.get("doc_id", doc_id),
                citation.get("source_pdf", doc_id),
                citation.get("page_number", 0),
                bbox_json,
                citation.get("element_type"),
                citation.get("element_index"),
                citation.get("text_preview", "")[:200],
                (citation.get("full_text") or "")[:2000],
                chunk_ids_json,
            ))
            citation_count += 1
        
        # Build FTS index
        if fts_available:
            try:
                # Insert into FTS
                for chunk in chunks_data:
                    chunk_id = chunk.get("chunk_id", "")
                    text = chunk.get("text", "")
                    if chunk_id and text:
                        try:
                            conn.execute(
                                "INSERT OR REPLACE INTO chunks_fts (chunk_id, text) VALUES (?, ?)",
                                (chunk_id, text)
                            )
                        except sqlite3.IntegrityError:
                            pass
                
                for citation in citations_data:
                    citation_id = citation.get("citation_id", "")
                    text_preview = citation.get("text_preview", "") or ""
                    if citation_id and text_preview:
                        try:
                            conn.execute(
                                "INSERT OR REPLACE INTO citations_fts (citation_id, text_preview) VALUES (?, ?)",
                                (citation_id, text_preview)
                            )
                        except sqlite3.IntegrityError:
                            pass
            except Exception as e:
                print(f"[build_retrieval_store] FTS indexing error: {e}")
        
        conn.commit()
        total_chunks += chunk_count
        total_citations += citation_count
        
        build_log["documents"].append({
            "doc_id": doc_id,
            "chunk_count": chunk_count,
            "citation_count": citation_count,
            "files_found": {k: str(v) if v else None for k, v in files.items()},
        })
        
        print(f"[build_retrieval_store]   {doc_id}: {chunk_count} chunks, {citation_count} citations")
    
    build_log["finished_at"] = datetime.now(timezone.utc).isoformat()
    build_log["total_documents"] = len(build_log["documents"])
    build_log["total_chunks"] = total_chunks
    build_log["total_citations"] = total_citations
    
    # Write manifest
    manifest = {
        "store_name": store_name,
        "db_path": str(db_path),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "fts_available": fts_available,
        "total_documents": len(build_log["documents"]),
        "total_chunks": total_chunks,
        "total_citations": total_citations,
        "documents": [d["doc_id"] for d in build_log["documents"]],
    }
    manifest_path.write_text(json.dumps(manifest, indent=2))
    
    # Write build log
    log_path.write_text(json.dumps(build_log, indent=2))
    
    conn.close()
    
    print(f"\n[build_retrieval_store] ✅ Store built: {db_path}")
    print(f"[build_retrieval_store]   Documents: {len(build_log['documents'])}")
    print(f"[build_retrieval_store]   Chunks: {total_chunks}")
    print(f"[build_retrieval_store]   Citations: {total_citations}")
    print(f"[build_retrieval_store]   FTS5/4: {fts_available}")
    
    return manifest


def main():
    parser = argparse.ArgumentParser(description="Build SQLite retrieval store from normalized chunks")
    parser.add_argument("--input-root", required=True, type=Path,
                        help="Root directory containing normalized chunk subdirectories")
    parser.add_argument("--output-dir", required=True, type=Path,
                        help="Output directory for store files")
    parser.add_argument("--store-name", default="odl5a_public_pdf_store",
                        help="Store name (default: odl5a_public_pdf_store)")
    parser.add_argument("--prefer-normalized", type=lambda x: x.lower() == "true",
                        default=True,
                        help="Prefer normalized_chunks.jsonl (default: true)")
    parser.add_argument("--include-citations", type=lambda x: x.lower() == "true",
                        default=True,
                        help="Include citations (default: true)")
    
    args = parser.parse_args()
    manifest = build_store(args.input_root, args.output_dir, args.store_name, args.prefer_normalized, args.include_citations)
    print(f"\n[build_retrieval_store] Manifest: {args.output_dir / 'retrieval_manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())