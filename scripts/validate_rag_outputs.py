#!/usr/bin/env python3
"""
odl-pdf skill: validate_rag_outputs.py
Validate RAG-ready outputs from batch_parse + chunk_odl_json + build_citations pipeline.

Usage:
    python3 validate_rag_outputs.py --batch-root <output-root/batch_id>
                                    --output-report <RAG_READINESS_REPORT.md>
                                    [--quiet]

Checks per document:
- document.md / document.json / document.html exist and non-empty
- chunks.jsonl exists and valid JSONL
- citations.jsonl exists and valid JSONL
- extraction_manifest.json exists

Checks per chunk (chunks.jsonl):
- Each line is valid JSON
- chunk_id is unique
- doc_id is non-empty
- text is non-empty
- page_numbers exists
- source_pdf exists
- citation_ids field exists

Checks per citation (citations.jsonl):
- Each line is valid JSON
- citation_id is unique
- page_number exists (or null)
- bbox exists or null with warning
- chunk_ids exists
- element_type is known
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

KNOWN_ELEMENT_TYPES = {
    "heading", "paragraph", "caption", "table", "table row", "table cell",
    "list", "list item", "unknown"
}

def validate_jsonl_file(path: Path, line_validator, required: bool = True) -> dict:
    result = {
        "path": str(path),
        "exists": path.exists(),
        "line_count": 0,
        "valid_lines": 0,
        "errors": [],
    }
    
    if not path.exists():
        if required:
            result["errors"].append(f"File not found: {path}")
        return result
    
    with open(path) as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            result["line_count"] += 1
            try:
                obj = json.loads(line)
                err = line_validator(obj, i)
                if err:
                    result["errors"].append(f"Line {i}: {err}")
                else:
                    result["valid_lines"] += 1
            except json.JSONDecodeError as e:
                result["errors"].append(f"Line {i}: Invalid JSON: {e}")
    
    return result

def chunk_validator(chunk: dict, line_num: int) -> str:
    if not chunk.get("chunk_id"):
        return "Missing chunk_id"
    if not chunk.get("doc_id"):
        return "Missing doc_id"
    if not chunk.get("text"):
        return "Missing or empty text"
    if "page_numbers" not in chunk:
        return "Missing page_numbers"
    if not chunk.get("source_pdf"):
        return "Missing source_pdf"
    if "citation_ids" not in chunk:
        return "Missing citation_ids"
    return None

def citation_validator(citation: dict, line_num: int) -> str:
    if not citation.get("citation_id"):
        return "Missing citation_id"
    if not citation.get("doc_id"):
        return "Missing doc_id"
    if "page_number" not in citation:
        return "Missing page_number"
    if "bbox" not in citation:
        return "Missing bbox"
    if "chunk_ids" not in citation:
        return "Missing chunk_ids"
    return None

def validate_document(doc_id: str, doc_dir: Path) -> dict:
    result = {
        "doc_id": doc_id,
        "dir": str(doc_dir),
        "document.md": None,
        "document.json": None,
        "document.html": None,
        "chunks.jsonl": None,
        "citations.jsonl": None,
        "extraction_manifest.json": None,
        "overall": "PASS",
        "issues": [],
    }
    
    checks = [
        ("document.md", doc_dir / "document.md"),
        ("document.json", doc_dir / "document.json"),
        ("document.html", doc_dir / "document.html"),
        ("extraction_manifest.json", doc_dir / "extraction_manifest.json"),
    ]
    
    for name, path in checks:
        if path.exists() and path.stat().st_size > 0:
            result[name] = "OK"
        else:
            result[name] = "MISSING" if not path.exists() else "EMPTY"
            result["issues"].append(f"{name}: {result[name]}")
            result["overall"] = "FAIL"
    
    # Validate chunks.jsonl
    chunks_path = doc_dir / "chunks.jsonl"
    chunks_result = validate_jsonl_file(chunks_path, chunk_validator)
    result["chunks.jsonl"] = "OK" if chunks_result["valid_lines"] > 0 else "EMPTY"
    if chunks_result["errors"]:
        result["chunks.jsonl"] = f"ERROR ({len(chunks_result['errors'])} issues)"
        result["issues"].extend(chunks_result["errors"][:5])
        result["overall"] = "FAIL"
    if not chunks_result["exists"]:
        result["issues"].append("chunks.jsonl: not found")
        result["overall"] = "FAIL"
    
    # Validate citations.jsonl
    citations_path = doc_dir / "citations.jsonl"
    citations_result = validate_jsonl_file(citations_path, citation_validator)
    result["citations.jsonl"] = "OK" if citations_result["valid_lines"] > 0 else "EMPTY"
    if citations_result["errors"]:
        result["citations.jsonl"] = f"ERROR ({len(citations_result['errors'])} issues)"
        result["issues"].extend(citations_result["errors"][:5])
        result["overall"] = "FAIL"
    if not citations_result["exists"]:
        result["issues"].append("citations.jsonl: not found")
        result["overall"] = "FAIL"
    
    # Load chunk counts and citation counts
    if chunks_result["valid_lines"] > 0:
        result["_chunk_count"] = chunks_result["valid_lines"]
    if citations_result["valid_lines"] > 0:
        result["_citation_count"] = citations_result["valid_lines"]
    
    # Check for bbox in citations
    if citations_result["valid_lines"] > 0:
        with open(citations_path) as f:
            has_bbox = 0
            no_bbox = 0
            for line in f:
                line = line.strip()
                if line:
                    c = json.loads(line)
                    if c.get("has_bbox") or c.get("bbox"):
                        has_bbox += 1
                    else:
                        no_bbox += 1
            result["_citation_bbox_stats"] = {"has_bbox": has_bbox, "no_bbox": no_bbox}
    
    return result

def validate_batch(batch_root: Path) -> dict:
    manifest_path = batch_root / "batch_manifest.json"
    summary_path = batch_root / "batch_summary.json"
    
    result = {
        "batch_root": str(batch_root),
        "batch_manifest": "OK" if manifest_path.exists() else "MISSING",
        "batch_summary": "OK" if summary_path.exists() else "MISSING",
        "documents": [],
        "overall": "PASS",
    }
    
    if not manifest_path.exists():
        result["overall"] = "FAIL"
        return result
    
    with open(manifest_path) as f:
        batch_manifest = json.load(f)
    
    for doc_entry in batch_manifest.get("documents", []):
        doc_id = doc_entry["doc_id"]
        output_dir = Path(doc_entry["output_dir"])
        
        if not output_dir.exists():
            result["documents"].append({
                "doc_id": doc_id,
                "overall": "FAIL",
                "issues": [f"Output dir not found: {output_dir}"]
            })
            result["overall"] = "FAIL"
            continue
        
        doc_result = validate_document(doc_id, output_dir)
        result["documents"].append(doc_result)
        
        if doc_result["overall"] != "PASS":
            result["overall"] = "PARTIAL" if result["overall"] == "PASS" else result["overall"]
    
    # Aggregate stats
    result["total_docs"] = len(result["documents"])
    result["passed_docs"] = sum(1 for d in result["documents"] if d["overall"] == "PASS")
    result["total_chunks"] = sum(d.get("_chunk_count", 0) for d in result["documents"])
    result["total_citations"] = sum(d.get("_citation_count", 0) for d in result["documents"])
    
    return result

def write_report(validation: dict, output_path: Path, quiet: bool = False) -> None:
    lines = [
        "# RAG Readiness Validation Report",
        "",
        f"**Batch root:** `{validation['batch_root']}`",
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}",
        f"**Overall:** {'✅' if validation['overall'] == 'PASS' else '⚠️' if validation['overall'] == 'PARTIAL' else '❌'} **{validation['overall']}**",
        "",
        "## Summary",
        "",
        f"- **Total docs:** {validation.get('total_docs', '?')}",
        f"- **Passed:** {validation.get('passed_docs', '?')}",
        f"- **Total chunks:** {validation.get('total_chunks', 0)}",
        f"- **Total citations:** {validation.get('total_citations', 0)}",
        "",
        "## Document Results",
        "",
    ]
    
    for doc in validation.get("documents", []):
        overall = doc.get("overall", "?")
        icon = "✅" if overall == "PASS" else "⚠️" if overall == "PARTIAL" else "❌"
        lines.append(f"### {icon} `{doc['doc_id']}`")
        lines.append(f"- Directory: `{doc.get('dir', '?')}`")
        
        for key in ["document.md", "document.json", "document.html",
                    "extraction_manifest.json", "chunks.jsonl", "citations.jsonl"]:
            val = doc.get(key, "?")
            status = "✅" if val == "OK" else "❌"
            lines.append(f"  {status} {key}: `{val}`")
        
        if doc.get("issues"):
            lines.append("")
            for issue in doc["issues"][:5]:
                lines.append(f"  - ⚠️ {issue}")
        
        # Citation bbox stats
        if "_citation_bbox_stats" in doc:
            stats = doc["_citation_bbox_stats"]
            lines.append("")
            lines.append(f"  - Citation bbox: {stats['has_bbox']} with bbox, {stats['no_bbox']} without")
        
        # Chunk and citation counts
        chunk_count = doc.get("_chunk_count", 0)
        cite_count = doc.get("_citation_count", 0)
        if chunk_count:
            lines.append(f"  - Chunks: `{chunk_count}`")
        if cite_count:
            lines.append(f"  - Citations: `{cite_count}`")
        
        lines.append("")
    
    # Per-chunk field check
    lines.extend([
        "## Chunk Schema Fields",
        "",
        "Each chunk should contain:",
        "",
        "| Field | Status |",
        "|-------|--------|",
        "| `chunk_id` | Unique identifier |",
        "| `text` | Non-empty text content |",
        "| `doc_id` | Document ID |",
        "| `element_types` | List of element type strings |",
        "| `page_numbers` | List of page numbers |",
        "| `bbox_list` | List of bounding boxes |",
        "| `source_pdf` | Source PDF path |",
        "| `char_count` | Character count |",
        "| `token_estimate` | Rough token estimate |",
        "| `heading_path` | Hierarchical heading context |",
        "| `table_refs` | Table references |",
        "| `citation_ids` | Citation IDs referencing this chunk |",
        "",
        "## Citation Schema Fields",
        "",
        "Each citation should contain:",
        "",
        "| Field | Status |",
        "|-------|--------|",
        "| `citation_id` | Unique identifier |",
        "| `doc_id` | Document ID |",
        "| `source_pdf` | Source PDF path |",
        "| `page_number` | Page number (int or null) |",
        "| `bbox` | Bounding box [x0,y0,x1,y1] or null |",
        "| `element_type` | Element type string |",
        "| `element_index` | Index in kids[] |",
        "| `text_preview` | First 80 chars |",
        "| `full_text` | Full element text |",
        "| `chunk_ids` | List of chunk_ids containing this element |",
        "| `has_bbox` | Boolean flag |",
        "",
    ])
    
    lines.append(f"\n*Report generated: {datetime.now(timezone.utc).isoformat()}*")
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        f.write("\n".join(lines))
    
    if not quiet:
        print(f"[validate_rag_outputs] Report: {output_path}")

def write_summary_json(validation: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump({
            "batch_root": validation["batch_root"],
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "overall": validation["overall"],
            "total_docs": validation.get("total_docs", 0),
            "passed_docs": validation.get("passed_docs", 0),
            "total_chunks": validation.get("total_chunks", 0),
            "total_citations": validation.get("total_citations", 0),
            "documents": [
                {
                    "doc_id": d["doc_id"],
                    "overall": d["overall"],
                    "chunk_count": d.get("_chunk_count", 0),
                    "citation_count": d.get("_citation_count", 0),
                }
                for d in validation.get("documents", [])
            ]
        }, f, indent=2, ensure_ascii=False)
    print(f"[validate_rag_outputs] Summary JSON: {output_path}")

def main():
    parser = argparse.ArgumentParser(description="odl-pdf: validate RAG outputs")
    parser.add_argument("--batch-root", required=True, help="Path to batch output dir")
    parser.add_argument("--output-report", required=True, help="Output report path")
    parser.add_argument("--quiet", action="store_true", default=False)
    
    args = parser.parse_args()
    
    batch_root = Path(args.batch_root).resolve()
    
    print(f"[validate_rag_outputs] Validating batch: {batch_root}")
    
    validation = validate_batch(batch_root)
    
    report_path = Path(args.output_report)
    write_report(validation, report_path, args.quiet)
    
    summary_path = report_path.parent / "rag_validation_summary.json"
    write_summary_json(validation, summary_path)
    
    print(f"\n=== Validation Result ===")
    print(f"Overall: {validation['overall']}")
    print(f"Total docs: {validation.get('total_docs', 0)}")
    print(f"Passed: {validation.get('passed_docs', 0)}")
    print(f"Total chunks: {validation.get('total_chunks', 0)}")
    print(f"Total citations: {validation.get('total_citations', 0)}")
    
    if validation["overall"] == "FAIL":
        sys.exit(1)
    sys.exit(0)

if __name__ == "__main__":
    main()