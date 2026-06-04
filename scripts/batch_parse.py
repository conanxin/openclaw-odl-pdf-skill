#!/usr/bin/env python3
"""
odl-pdf skill wrapper: batch_parse.py
Batch-process multiple PDFs using parse_pdf.py.

Usage:
    python3 batch_parse.py --manifest <manifest.json> --output-root <dir>
                           [--formats md,json,html] [--sanitize]
                           [--continue-on-error]

Input manifest format:
{
  "batch_id": "my-batch",
  "documents": [
    {"doc_id": "doc-001", "input_pdf": "/path/to/doc.pdf"},
    {"doc_id": "doc-002", "input_pdf": "/path/to/doc2.pdf"}
  ]
}
"""

import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

SKILL_DIR = Path.home() / ".openclaw/workspace/skills/odl-pdf"
PARSE_SCRIPT = SKILL_DIR / "scripts" / "parse_pdf.py"
DEFAULT_OUTPUT_ROOT = Path.home() / ".openclaw/workspace/outputs/odl-pdf"

def load_manifest(manifest_path: str) -> dict:
    with open(manifest_path) as f:
        return json.load(f)

def run_single_parse(doc_entry: dict, output_root: Path, formats: list,
                     sanitize: bool, continue_on_error: bool) -> dict:
    doc_id = doc_entry["doc_id"]
    input_pdf = Path(doc_entry["input_pdf"]).expanduser().resolve()
    
    batch_id = doc_entry.get("_batch_id", "batch")
    output_dir = output_root / batch_id / doc_id
    
    result = {
        "doc_id": doc_id,
        "input_pdf": str(input_pdf),
        "output_dir": str(output_dir),
        "success": False,
        "error": None,
        "output_files": {},
    }
    
    if not input_pdf.exists():
        result["error"] = f"Input PDF not found: {input_pdf}"
        if not continue_on_error:
            print(f"  ❌ [{doc_id}] {result['error']}")
        return result
    
    # Ensure output dir
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Build parse_pdf.py command
    cmd = [
        sys.executable,
        str(PARSE_SCRIPT),
        "--input", str(input_pdf),
        "--output-dir", str(output_dir),
        "--job-id", doc_id,
        "--formats", ",".join(formats),
    ]
    if sanitize:
        cmd.append("--sanitize")
    
    print(f"  Processing [{doc_id}]: {input_pdf.name}")
    
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        result["returncode"] = proc.returncode
        
        if proc.returncode == 0:
            result["success"] = True
            # Find output files
            for fname in ["document.md", "document.json", "document.html", "extraction_manifest.json"]:
                fpath = output_dir / fname
                if fpath.exists():
                    result["output_files"][fname] = str(fpath)
            print(f"    ✅ [{doc_id}] done")
        else:
            result["error"] = proc.stderr[:500] if proc.stderr else f"Return code {proc.returncode}"
            print(f"    ❌ [{doc_id}] failed: {result['error']}")
    except subprocess.TimeoutExpired:
        result["error"] = "Timeout (180s)"
        print(f"    ❌ [{doc_id}] timeout")
    except Exception as e:
        result["error"] = str(e)
        print(f"    ❌ [{doc_id}] exception: {e}")
    
    return result

def run_batch(manifest: dict, output_root: Path, formats: list,
              sanitize: bool, continue_on_error: bool) -> dict:
    batch_id = manifest.get("batch_id", str(uuid.uuid4())[:8])
    documents = manifest.get("documents", [])
    
    results = []
    success_count = 0
    fail_count = 0
    
    # Annotate each doc with batch_id for output path
    for doc in documents:
        doc["_batch_id"] = batch_id
    
    print(f"\n=== Batch: {batch_id} | {len(documents)} documents ===")
    
    for doc in documents:
        res = run_single_parse(doc, output_root, formats, sanitize, continue_on_error)
        results.append(res)
        if res["success"]:
            success_count += 1
        else:
            fail_count += 1
            if not continue_on_error:
                print(f"  ⚠️  Stopping batch (continue-on-error=False)")
                break
    
    # Build batch manifest
    batch_manifest = {
        "batch_id": batch_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_documents": len(documents),
        "success_count": success_count,
        "fail_count": fail_count,
        "continue_on_error": continue_on_error,
        "output_root": str(output_root),
        "documents": [
            {
                "doc_id": r["doc_id"],
                "input_pdf": r["input_pdf"],
                "output_dir": r["output_dir"],
                "success": r["success"],
                "error": r["error"],
            }
            for r in results
        ],
    }
    
    # Build batch summary
    batch_summary = {
        "batch_id": batch_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(documents),
        "succeeded": success_count,
        "failed": fail_count,
        "documents": [],
    }
    
    for r in results:
        doc_summary = {
            "doc_id": r["doc_id"],
            "success": r["success"],
            "output_files": list(r["output_files"].keys()),
        }
        if r["success"]:
            # Compute basic stats from JSON if available
            json_path = r["output_files"].get("document.json")
            if json_path:
                try:
                    with open(json_path) as f:
                        data = json.load(f)
                    kids = data.get("kids", [])
                    doc_summary["element_count"] = len(kids)
                    doc_summary["element_types"] = list(set(el.get("type") for el in kids))
                    doc_summary["page_numbers"] = sorted(set(el.get("page number") for el in kids if el.get("page number") is not None))
                except Exception:
                    pass
        batch_summary["documents"].append(doc_summary)
    
    return {
        "batch_manifest": batch_manifest,
        "batch_summary": batch_summary,
        "results": results,
    }

def main():
    parser = argparse.ArgumentParser(description="odl-pdf batch parser")
    parser.add_argument("--manifest", required=True, help="Path to batch manifest JSON")
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT),
                        help="Root output directory")
    parser.add_argument("--formats", default="markdown,json,html",
                        help="Comma-separated formats")
    parser.add_argument("--sanitize", action="store_true", default=False)
    parser.add_argument("--continue-on-error", default=True, action="store_true")
    parser.add_argument("--no-continue-on-error", dest="continue_on_error", action="store_false")
    
    args = parser.parse_args()
    
    manifest = load_manifest(args.manifest)
    output_root = Path(args.output_root).resolve()
    formats = [f.strip().lower() for f in args.formats.split(",")]
    
    batch_id = manifest.get("batch_id", "batch")
    output_root_batch = output_root / batch_id
    
    print(f"[batch_parse] Output root: {output_root_batch}")
    
    result = run_batch(manifest, output_root, formats, args.sanitize, args.continue_on_error)
    
    # Save batch manifest and summary
    manifest_path = output_root_batch / "batch_manifest.json"
    summary_path = output_root_batch / "batch_summary.json"
    
    output_root_batch.mkdir(parents=True, exist_ok=True)
    
    with open(manifest_path, "w") as f:
        json.dump(result["batch_manifest"], f, indent=2, ensure_ascii=False)
    
    with open(summary_path, "w") as f:
        json.dump(result["batch_summary"], f, indent=2, ensure_ascii=False)
    
    print(f"\n=== Batch Complete ===")
    print(f"  Succeeded: {result['batch_manifest']['success_count']}/{result['batch_manifest']['total_documents']}")
    print(f"  Failed: {result['batch_manifest']['fail_count']}")
    print(f"  Batch manifest: {manifest_path}")
    print(f"  Batch summary: {summary_path}")
    
    # Exit with error if any failures
    if result["batch_manifest"]["fail_count"] > 0:
        sys.exit(1)
    sys.exit(0)

if __name__ == "__main__":
    main()