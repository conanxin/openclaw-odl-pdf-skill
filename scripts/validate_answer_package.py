#!/usr/bin/env python3
"""
validate_answer_package.py — ODL-5D Answer Package Validator.

Validates all files in a standard answer package directory:
- answer.json
- citations.json
- evidence_chunks.json
- retrieval_trace.json
- validation_report.json

Checks:
1. All required files exist
2. answer.json has required fields
3. Each citation has page_number and bbox
4. evidence_chunks exist in retrieval store
5. No thinking block content in answer_md
6. All chunk_ids resolve

Usage:
    python3 validate_answer_package.py --package-dir DIR [--retrieval-store STORE]
"""

from datetime import datetime as _dt_datetime

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def validate_package(package_dir: Path, retrieval_store: Path = None) -> dict:
    """
    Validate a complete answer package.
    Returns validation report.
    """
    checks = []
    warnings = []
    errors = []
    
    package_dir = Path(package_dir)
    
    # Check required files exist
    required_files = [
        "answer.json",
        "citations.json",
        "evidence_chunks.json",
        "retrieval_trace.json",
        "validation_report.json",
    ]
    
    for fname in required_files:
        fpath = package_dir / fname
        checks.append({
            "check": f"file_exists_{fname}",
            "pass": fpath.exists(),
            "detail": fpath.name if fpath.exists() else f"missing: {fname}",
        })
    
    # If any files missing, abort remaining checks
    if not all((package_dir / f).exists() for f in required_files):
        return {
            "all_pass": False,
            "checks": checks,
            "warnings": warnings,
            "errors": ["Required files missing"],
        }
    
    # Load all files
    try:
        answer_data = json.load(open(package_dir / "answer.json"))
        citations_data = json.load(open(package_dir / "citations.json"))
        evidence_data = json.load(open(package_dir / "evidence_chunks.json"))
        retrieval_trace = json.load(open(package_dir / "retrieval_trace.json"))
        validation_report = json.load(open(package_dir / "validation_report.json"))
    except json.JSONDecodeError as e:
        return {
            "all_pass": False,
            "checks": checks,
            "warnings": warnings,
            "errors": [f"JSON parse error: {e}"],
        }
    
    # Check 1: answer.json required fields
    required_fields = ["query", "answer_md", "status", "generated_at"]
    missing = [f for f in required_fields if f not in answer_data]
    checks.append({
        "check": "answer_json_required_fields",
        "pass": len(missing) == 0,
        "detail": f"missing: {missing}" if missing else "all required fields present",
    })
    
    # Check 2: answer_md non-empty (≥20 chars)
    answer_md = answer_data.get("answer_md", "")
    checks.append({
        "check": "answer_md_non_empty",
        "pass": len(answer_md.strip()) >= 20,
        "detail": f"length={len(answer_md)}",
    })
    
    # Check 3: answer_md no thinking block content
    thinking_indicators = ["<thinking>", "```thinking", "THINKING_BLOCK", "[THINKING]"]
    has_thinking = any(ind in answer_md.upper() for ind in thinking_indicators)
    checks.append({
        "check": "no_thinking_block_content",
        "pass": not has_thinking,
        "detail": "thinking block detected" if has_thinking else "clean",
    })
    
    # Check 4: citation_labels resolve
    cited_labels = set(re.findall(r'\[C(\d+)\]', answer_md))
    citation_label_map: dict[str, list[dict]] = {}
    for cit in citations_data:
        lbl = cit.get("citation_label", "")
        if lbl:
            citation_label_map.setdefault(lbl, []).append(cit)
    
    unresolvable = []
    for label_num in cited_labels:
        label = f"C{label_num}"
        if label not in citation_label_map:
            unresolvable.append(label)
    
    checks.append({
        "check": "citation_labels_resolve",
        "pass": len(unresolvable) == 0,
        "detail": f"unresolvable: {unresolvable}" if unresolvable else "all resolve",
    })
    
    # Check 5: citations have page_number and bbox
    missing_page = []
    missing_bbox = []
    for cit in citations_data:
        if not cit.get("page_number"):
            missing_page.append(cit.get("citation_label", "?"))
        if not cit.get("bbox"):
            missing_bbox.append(cit.get("citation_label", "?"))
    
    checks.append({
        "check": "all_citations_have_page",
        "pass": len(missing_page) == 0,
        "detail": f"missing page: {missing_page}" if missing_page else "all have page",
    })
    
    checks.append({
        "check": "all_citations_have_bbox",
        "pass": len(missing_bbox) == 0,
        "detail": f"missing bbox: {missing_bbox}" if missing_bbox else "all have bbox",
    })
    
    # Check 6: no fake citation IDs in store
    if retrieval_store and retrieval_store.exists():
        conn = sqlite3.connect(str(retrieval_store))
        valid_cit_ids = {r[0] for r in conn.execute("SELECT citation_id FROM citations").fetchall()}
        conn.close()
        
        fake_citations = []
        for cit in citations_data:
            cid = cit.get("citation_id", "")
            if cid and cid not in valid_cit_ids:
                fake_citations.append(cid)
        
        checks.append({
            "check": "no_fake_citation_ids",
            "pass": len(fake_citations) == 0,
            "detail": f"fake IDs: {fake_citations}" if fake_citations else "all valid",
        })
    else:
        checks.append({
            "check": "no_fake_citation_ids",
            "pass": True,
            "detail": "store not provided, skipping",
        })
    
    # Check 7: no fake chunk IDs in store
    if retrieval_store and retrieval_store.exists():
        conn = sqlite3.connect(str(retrieval_store))
        valid_chunk_ids = {r[0] for r in conn.execute("SELECT chunk_id FROM chunks").fetchall()}
        conn.close()
        
        fake_chunks = []
        for ec in evidence_data:
            eid = ec.get("chunk_id", "")
            if eid and eid not in valid_chunk_ids:
                fake_chunks.append(eid)
        
        checks.append({
            "check": "no_fake_chunk_ids",
            "pass": len(fake_chunks) == 0,
            "detail": f"fake IDs: {fake_chunks}" if fake_chunks else "all valid",
        })
    else:
        checks.append({
            "check": "no_fake_chunk_ids",
            "pass": True,
            "detail": "store not provided, skipping",
        })
    
    # Check 8: mode is valid
    valid_modes = {"keyword_only", "keyword_boost", "keyword_boost_rerank"}
    mode = answer_data.get("mode", "unknown")
    checks.append({
        "check": "mode_valid",
        "pass": mode in valid_modes,
        "detail": f"mode={mode}",
    })
    
    # Check 9: generated_at is valid ISO timestamp
    generated_at = answer_data.get("generated_at", "")
    if generated_at:
        try:
            _dt_datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
            checks.append({"check": "generated_at_valid", "pass": True, "detail": generated_at})
        except ValueError:
            checks.append({"check": "generated_at_valid", "pass": False, "detail": f"invalid: {generated_at}"})
    else:
        checks.append({"check": "generated_at_valid", "pass": False, "detail": "missing"})

    # Check 10: ANSWER_REPORT.md exists
    ans_report = package_dir / "ANSWER_REPORT.md"
    checks.append({
        "check": "answer_report_md_exists",
        "pass": ans_report.exists(),
        "detail": "ANSWER_REPORT.md" if ans_report.exists() else "missing",
    })
    
    # Summary
    all_pass = all(c["pass"] for c in checks)
    
    return {
        "all_pass": all_pass,
        "checks": checks,
        "warnings": warnings,
        "errors": errors,
        "summary": {
            "total_checks": len(checks),
            "passed": sum(1 for c in checks if c["pass"]),
            "failed": sum(1 for c in checks if not c["pass"]),
            "warnings": len(warnings),
        },
    }


def main():
    parser = argparse.ArgumentParser(description="ODL-5D: Validate Answer Package")
    parser.add_argument("--package-dir", type=Path, required=True,
        help="Path to answer package directory")
    parser.add_argument("--retrieval-store", type=Path, default=None,
        help="Optional: retrieval store for citation/chunk ID verification")
    parser.add_argument("--output-json", type=Path, default=None,
        help="Optional: output validation report JSON")
    
    args = parser.parse_args()
    
    result = validate_package(args.package_dir, args.retrieval_store)
    
    # Print summary
    summary_data = result.get("summary", {})
    all_pass = result.get("all_pass", False)
    checks_data = result.get("checks", [])
    print(json.dumps({
        "package_dir": str(args.package_dir),
        "all_pass": all_pass,
        "summary": summary_data,
        "failed_checks": [c["check"] for c in checks_data if not c["pass"]],
    }, indent=2, ensure_ascii=False))

    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output_json, "w") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

    
    if not all_pass:
        print("\nVALIDATION FAILED:", file=sys.stderr)
        for c in checks_data:
            if not c["pass"]:
                print(f"  - {c['check']}: {c['detail']}", file=sys.stderr)
        return 1
    
    print(f"\n✅ All {summary_data.get('total_checks', len(checks_data))} checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())