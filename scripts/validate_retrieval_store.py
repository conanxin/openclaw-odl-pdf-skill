#!/usr/bin/env python3
"""
validate_retrieval_store.py — Validate the SQLite retrieval store structure and integrity.
No new dependencies. Uses only stdlib + sqlite3.
"""

import argparse
import json
import sqlite3
import sys
from pathlib import Path


def validate_store(db_path: Path) -> dict:
    result = {
        "db_path": str(db_path),
        "exists": db_path.exists(),
        "size_bytes": 0,
        "status": "PASS",
        "tables": {},
        "fts_available": False,
        "issues": [],
        "warnings": [],
    }
    
    if not db_path.exists():
        result["status"] = "FAIL"
        result["issues"].append(f"File does not exist: {db_path}")
        return result
    
    size = db_path.stat().st_size
    result["size_bytes"] = size
    if size == 0:
        result["status"] = "FAIL"
        result["issues"].append("File is empty")
        return result
    
    if size < 1000:
        result["warnings"].append(f"File size suspiciously small: {size} bytes")
    
    conn = sqlite3.connect(str(db_path))
    
    # Check required tables
    required_tables = ["documents", "chunks", "citations", "retrieval_runs"]
    for table in required_tables:
        try:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            result["tables"][table] = {"count": count, "status": "OK"}
        except sqlite3.OperationalError as e:
            result["tables"][table] = {"count": 0, "status": f"MISSING: {e}"}
            result["issues"].append(f"Table {table} missing or error: {e}")
    
    # Check documents table
    if "documents" in result["tables"]:
        rows = conn.execute("SELECT doc_id, source_pdf, chunk_count, citation_count FROM documents").fetchall()
        for row in rows:
            doc_id, source_pdf, chunk_count, citation_count = row
            if not doc_id:
                result["issues"].append("documents: NULL doc_id found")
            if not source_pdf:
                result["issues"].append(f"documents: NULL source_pdf for doc_id={doc_id}")
        
        if len(rows) < 3:
            result["warnings"].append(f"Only {len(rows)} documents indexed (expected ≥3)")
    
    # Check chunks table
    if "chunks" in result["tables"]:
        # Chunk ID uniqueness
        dupes = conn.execute("""
            SELECT chunk_id, COUNT(*) as cnt FROM chunks
            GROUP BY chunk_id HAVING cnt > 1
        """).fetchall()
        if dupes:
            result["issues"].append(f"Duplicate chunk_ids found: {[d[0] for d in dupes]}")
        
        # Chunk field validation
        null_text = conn.execute("SELECT COUNT(*) FROM chunks WHERE text IS NULL OR text=''").fetchone()[0]
        if null_text > 0:
            result["issues"].append(f"chunks: {null_text} chunks with NULL/empty text")
        
        null_page = conn.execute("SELECT COUNT(*) FROM chunks WHERE page_numbers_json IS NULL OR page_numbers_json=''").fetchone()[0]
        if null_page > 0:
            result["issues"].append(f"chunks: {null_page} chunks with NULL page_numbers_json")
        
        # citation_ids_json parseable
        bad_cite_json = conn.execute("""
            SELECT COUNT(*) FROM chunks
            WHERE citation_ids_json IS NOT NULL AND citation_ids_json != ''
            AND (citation_ids_json NOT LIKE '[%' AND citation_ids_json NOT LIKE '[]')
            AND NOT EXISTS (SELECT 1 FROM json_each(chunks.citation_ids_json) WHERE 1=1)
        """).fetchall()
        
        # Check if JSON field is parseable (if it's not '[]' or '[...]')
        parse_errors = 0
        rows = conn.execute("SELECT chunk_id, citation_ids_json FROM chunks WHERE citation_ids_json IS NOT NULL AND citation_ids_json != '[]' AND citation_ids_json != '' AND citation_ids_json NOT LIKE '[%'").fetchall()
        # Actually, check for '[' but might not be valid JSON
        for chunk_id, cit_json in rows:
            try:
                parsed = json.loads(cit_json)
                if not isinstance(parsed, list):
                    parse_errors += 1
            except json.JSONDecodeError:
                # Might be '[' without proper JSON - check if it starts with '['
                if cit_json.strip().startswith('['):
                    parse_errors += 1
        
        # Simpler check: rows where citation_ids_json looks like JSON but fails to parse
        all_cite_json = conn.execute("SELECT citation_ids_json FROM chunks WHERE citation_ids_json IS NOT NULL").fetchall()
        for (cit_json,) in all_cite_json:
            if cit_json and cit_json != "[]":
                try:
                    parsed = json.loads(cit_json)
                    if not isinstance(parsed, list):
                        parse_errors += 1
                except json.JSONDecodeError:
                    parse_errors += 1
        
        if parse_errors > 0:
            result["issues"].append(f"chunks: {parse_errors} citation_ids_json that can't be parsed as JSON list")
        
        # Token estimate check
        rows = conn.execute("SELECT chunk_id, char_count, token_estimate FROM chunks LIMIT 5").fetchall()
        for chunk_id, char_count, token_estimate in rows:
            expected_token = char_count // 4
            if abs(token_estimate - expected_token) > 10:
                result["warnings"].append(f"chunks: token_estimate mismatch for {chunk_id} (expected ~{expected_token}, got {token_estimate})")
    
    # Check citations table
    if "citations" in result["tables"]:
        # Citation ID uniqueness
        dupes = conn.execute("""
            SELECT citation_id, COUNT(*) as cnt FROM citations
            GROUP BY citation_id HAVING cnt > 1
        """).fetchall()
        if dupes:
            result["issues"].append(f"Duplicate citation_ids found: {[d[0] for d in dupes]}")
        
        null_page = conn.execute("SELECT COUNT(*) FROM citations WHERE page_number IS NULL").fetchone()[0]
        if null_page > 0:
            result["issues"].append(f"citations: {null_page} citations with NULL page_number")
        
        null_bbox = conn.execute("SELECT COUNT(*) FROM citations WHERE bbox_json IS NULL OR bbox_json=''").fetchone()[0]
        if null_bbox > 0:
            result["issues"].append(f"citations: {null_bbox} citations with NULL bbox_json")
        
        # bbox_json parseable
        bbox_parse_errors = 0
        for (bbox_json,) in conn.execute("SELECT bbox_json FROM citations WHERE bbox_json IS NOT NULL AND bbox_json != '[]'").fetchall():
            try:
                parsed = json.loads(bbox_json)
                if not isinstance(parsed, list):
                    bbox_parse_errors += 1
            except json.JSONDecodeError:
                if bbox_json.strip().startswith('['):
                    bbox_parse_errors += 1
        
        if bbox_parse_errors > 0:
            result["issues"].append(f"citations: {bbox_parse_errors} bbox_json that can't be parsed")
        
        # chunk_ids_json parseable
        cite_parse_errors = 0
        for (chunk_json,) in conn.execute("SELECT chunk_ids_json FROM citations WHERE chunk_ids_json IS NOT NULL").fetchall():
            if chunk_json and chunk_json not in ("[]", ""):
                try:
                    parsed = json.loads(chunk_json)
                    if not isinstance(parsed, list):
                        cite_parse_errors += 1
                except json.JSONDecodeError:
                    if chunk_json.strip().startswith('['):
                        cite_parse_errors += 1
        
        if cite_parse_errors > 0:
            result["issues"].append(f"citations: {cite_parse_errors} chunk_ids_json that can't be parsed")
    
    # Check FTS availability
    try:
        fts_count = conn.execute("SELECT COUNT(*) FROM chunks_fts").fetchone()[0]
        result["fts_available"] = True
        print(f"[validate_retrieval_store] FTS5/4: available ✅ ({fts_count} rows indexed)")
    except sqlite3.OperationalError:
        result["fts_available"] = False
        result["warnings"].append("FTS5/4 not available — using Python scoring fallback")
        print("[validate_retrieval_store] FTS5/4: not available (Python fallback required)")
    
    # Check retrieval_runs table
    if "retrieval_runs" in result["tables"]:
        run_count = conn.execute("SELECT COUNT(*) FROM retrieval_runs").fetchone()[0]
        print(f"[validate_retrieval_store] retrieval_runs: {run_count} entries")
    
    # Check total counts
    doc_count = result["tables"].get("documents", {}).get("count", 0)
    chunk_count = result["tables"].get("chunks", {}).get("count", 0)
    cite_count = result["tables"].get("citations", {}).get("count", 0)
    
    print(f"[validate_retrieval_store] documents: {doc_count}")
    print(f"[validate_retrieval_store] chunks: {chunk_count}")
    print(f"[validate_retrieval_store] citations: {cite_count}")
    
    conn.close()
    
    # Determine status
    if result["issues"]:
        if any("MISSING" in i or "NULL" in i or "empty" in i.lower() or "duplicate" in i.lower() for i in result["issues"]):
            result["status"] = "FAIL"
        else:
            result["status"] = "PARTIAL"
    
    return result


def main():
    parser = argparse.ArgumentParser(description="Validate retrieval store")
    parser.add_argument("--store", required=True, type=Path, help="Path to retrieval_store.sqlite")
    parser.add_argument("--verbose", action="store_true")
    
    args = parser.parse_args()
    
    result = validate_store(args.store)
    
    print(f"\n=== Validation Result: {result['status']} ===")
    
    if result["issues"]:
        print("ISSUES:")
        for issue in result["issues"]:
            print(f"  ❌ {issue}")
    
    if result["warnings"]:
        print("WARNINGS:")
        for warn in result["warnings"]:
            print(f"  ⚠️ {warn}")
    
    if result["status"] == "PASS":
        print("✅ All checks passed")
        return 0
    else:
        print("❌ Validation failed")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())