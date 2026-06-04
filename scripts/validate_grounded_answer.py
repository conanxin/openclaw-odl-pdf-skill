#!/usr/bin/env python3
"""
validate_grounded_answer.py — Validate answer package for ODL-5C.

Checks:
1. answer_md is non-empty
2. Each citation label [Cx] resolves to a valid citation_id with page_number and bbox
3. No fake citation labels
4. evidence_chunks all exist in retrieval_store
5. No thinking block content used
6. If model failed, fallback answer exists
"""

import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent))


def validate_grounded_answer(
    answer_package: dict,
    retrieval_store: Path,
) -> dict:
    """
    Validate a grounded answer package.
    Returns validation report with pass/fail for each check.
    """
    checks = []
    warnings = []
    
    # Check 1: answer_md non-empty
    answer_md = answer_package.get("answer_md", "")
    checks.append({
        "check": "answer_md_non_empty",
        "pass": len(answer_md.strip()) >= 20,
        "detail": f"answer length={len(answer_md)}",
    })
    
    # Check 2: JSON structure
    required_fields = ["query", "answer_md", "evidence_chunks", "citations", "status"]
    missing_fields = [f for f in required_fields if f not in answer_package]
    checks.append({
        "check": "json_structure_valid",
        "pass": len(missing_fields) == 0,
        "detail": f"missing fields: {missing_fields}" if missing_fields else "all required fields present",
    })
    
    # Check 3: citation labels resolve
    cited_labels = set(re.findall(r'\[C(\d+)\]', answer_md))
    valid_labels = {f"C{i+1}" for i in range(len(answer_package.get("evidence_chunks", [])))}
    invalid_labels = cited_labels - {l[1:] for l in valid_labels}  # Remove C prefix to compare
    
    citation_map = {cit["citation_label"]: cit for cit in answer_package.get("citations", [])}
    
    label_resolution_failures = []
    page_missing = []
    bbox_missing = []
    
    for label_num in cited_labels:
        label = f"C{label_num}"
        if label not in citation_map:
            label_resolution_failures.append(label)
            continue
        
        cit = citation_map[label]
        if not cit.get("page_number"):
            page_missing.append(label)
        if not cit.get("bbox"):
            bbox_missing.append(label)
    
    checks.append({
        "check": "citation_labels_resolve",
        "pass": len(label_resolution_failures) == 0,
        "detail": f"unresolvable labels: {label_resolution_failures}" if label_resolution_failures else "all labels resolve",
    })
    
    checks.append({
        "check": "page_number_present",
        "pass": len(page_missing) == 0,
        "detail": f"missing pages: {page_missing}" if page_missing else "all pages present",
    })
    
    checks.append({
        "check": "bbox_present",
        "pass": len(bbox_missing) == 0,
        "detail": f"missing bboxes: {bbox_missing}" if bbox_missing else "all bboxes present",
    })
    
    # Check 4: no fake citation IDs in citations list
    if retrieval_store and retrieval_store.exists():
        conn = sqlite3.connect(str(retrieval_store))
        valid_cit_ids = {r[0] for r in conn.execute("SELECT citation_id FROM citations").fetchall()}
        conn.close()
        
        fake_citations = []
        for cit in answer_package.get("citations", []):
            if cit.get("citation_id") and cit["citation_id"] not in valid_cit_ids:
                fake_citations.append(cit["citation_id"])
        
        checks.append({
            "check": "no_fake_citation_ids",
            "pass": len(fake_citations) == 0,
            "detail": f"fake citations: {fake_citations}" if fake_citations else "all citation IDs valid",
        })
    else:
        checks.append({
            "check": "no_fake_citation_ids",
            "pass": True,
            "detail": "store not provided, skipping",
        })
    
    # Check 5: evidence_chunks exist in store
    if retrieval_store and retrieval_store.exists():
        conn = sqlite3.connect(str(retrieval_store))
        valid_chunk_ids = {r[0] for r in conn.execute("SELECT chunk_id FROM chunks").fetchall()}
        conn.close()
        
        fake_chunks = []
        for ec in answer_package.get("evidence_chunks", []):
            if ec.get("chunk_id") and ec["chunk_id"] not in valid_chunk_ids:
                fake_chunks.append(ec["chunk_id"])
        
        checks.append({
            "check": "no_fake_chunk_ids",
            "pass": len(fake_chunks) == 0,
            "detail": f"fake chunks: {fake_chunks}" if fake_chunks else "all chunk IDs valid",
        })
    else:
        checks.append({
            "check": "no_fake_chunk_ids",
            "pass": True,
            "detail": "store not provided, skipping",
        })
    
    # Check 6: no thinking block content
    thinking_indicators = ["<thinking>", "```thinking", "THINKING_BLOCK", "[THINKING]"]
    has_thinking = any(ind in answer_md.upper() for ind in thinking_indicators)
    checks.append({
        "check": "no_thinking_block_content",
        "pass": not has_thinking,
        "detail": "thinking block content detected" if has_thinking else "no thinking block content",
    })
    
    # Check 7: fallback exists if model failed
    model_failed = answer_package.get("status") in ("model_call_failed", "no_text_block")
    if model_failed:
        has_fallback = answer_package.get("fallback_used", False) and len(answer_md) > 20
        checks.append({
            "check": "fallback_exists_on_model_failure",
            "pass": has_fallback,
            "detail": "fallback present" if has_fallback else "model failed but no fallback",
        })
    else:
        checks.append({
            "check": "fallback_exists_on_model_failure",
            "pass": True,
            "detail": "model succeeded, fallback check not required",
        })
    
    # Check 8: unsupported_claims tracked
    unsupported = answer_package.get("unsupported_claims", [])
    if unsupported:
        warnings.append(f"Unsupported claims detected: {unsupported}")
    
    all_pass = all(c["pass"] for c in checks)
    
    return {
        "all_pass": all_pass,
        "checks": checks,
        "warnings": warnings,
        "summary": {
            "total_checks": len(checks),
            "passed": sum(1 for c in checks if c["pass"]),
            "failed": sum(1 for c in checks if not c["pass"]),
            "warnings": len(warnings),
        }
    }


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--answer-json", required=True, type=Path)
    parser.add_argument("--retrieval-store", type=Path)
    parser.add_argument("--output-json", type=Path)
    args = parser.parse_args()
    
    answer_data = json.load(open(args.answer_json))
    
    result = validate_grounded_answer(answer_data, args.retrieval_store)
    
    print(json.dumps(result, indent=2, ensure_ascii=False))
    
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output_json, "w") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
    
    if not result["all_pass"]:
        print("\nVALIDATION FAILED:", file=sys.stderr)
        for c in result["checks"]:
            if not c["pass"]:
                print(f"  - {c['check']}: {c['detail']}", file=sys.stderr)
        return 1
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())