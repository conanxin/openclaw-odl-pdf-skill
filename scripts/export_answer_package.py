#!/usr/bin/env python3
"""
export_answer_package.py — ODL-5D Answer Package Exporter.

Generates a standard answer package from a synthesis result + metadata:
- answer.json       — Core answer + metadata
- citations.json   — All resolved citations
- evidence_chunks.json — Evidence chunk metadata
- retrieval_trace.json — Retrieval parameters and trace
- validation_report.json — Validation results

Usage:
    python3 export_answer_package.py --answer-json ANSWER_JSON --output-dir OUTPUT_DIR
    python3 export_answer_package.py --answer-json ANSWER_JSON --output-dir OUTPUT_DIR --retrieval-store STORE
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def export_answer_package(
    query: str,
    synthesis_result: dict,
    candidates: list[dict],
    validation_report: dict,
    retrieval_trace: dict,
    output_dir: Path,
) -> dict:
    """
    Export standard answer package files.
    
    Returns dict mapping filename → path for all exported files.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "logs").mkdir(exist_ok=True)
    
    exported = {}
    
    # ── answer.json ──────────────────────────────────────────────────────────────
    answer_json = {
        "query": synthesis_result.get("query", query),
        "answer_md": synthesis_result.get("answer_md", ""),
        "mode": retrieval_trace.get("retrieval_mode", "unknown"),
        "model_used": synthesis_result.get("model_used", False),
        "fallback_used": synthesis_result.get("fallback_used", False),
        "status": synthesis_result.get("status", "unknown"),
        "evidence_chunk_ids": [ec["chunk_id"] for ec in synthesis_result.get("evidence_chunks", [])],
        "citation_labels": [cit["citation_label"] for cit in synthesis_result.get("citations", [])],
        "unsupported_claims": synthesis_result.get("unsupported_claims", []),
        "invalid_citations": synthesis_result.get("invalid_citations", []),
        "safety_notes": synthesis_result.get("safety_notes", []),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    _write_json(answer_json, output_dir / "answer.json")
    exported["answer.json"] = str(output_dir / "answer.json")
    
    # ── citations.json ───────────────────────────────────────────────────────────
    citations_list = []
    for cit in synthesis_result.get("citations", []):
        citations_list.append({
            "citation_label": cit.get("citation_label", ""),
            "citation_id": cit.get("citation_id", ""),
            "chunk_id": cit.get("chunk_id", ""),
            "page_number": cit.get("page_number"),
            "bbox": cit.get("bbox"),
            "text_preview": cit.get("text_preview", "")[:200],
        })
    _write_json(citations_list, output_dir / "citations.json")
    exported["citations.json"] = str(output_dir / "citations.json")
    
    # ── evidence_chunks.json ───────────────────────────────────────────────────
    evidence_list = []
    for ec in synthesis_result.get("evidence_chunks", []):
        evidence_list.append({
            "chunk_id": ec.get("chunk_id", ""),
            "doc_id": ec.get("doc_id", ""),
            "page_numbers": ec.get("page_numbers", []),
            "heading_path": ec.get("heading_path", [])[-3:] if ec.get("heading_path") else [],
            "element_types": ec.get("element_types", []),
            "score_total": ec.get("score_total"),
            "boost_reasons": ec.get("boost_reasons", []),
        })
    _write_json(evidence_list, output_dir / "evidence_chunks.json")
    exported["evidence_chunks.json"] = str(output_dir / "evidence_chunks.json")
    
    # ── retrieval_trace.json ───────────────────────────────────────────────────
    _write_json(retrieval_trace, output_dir / "retrieval_trace.json")
    exported["retrieval_trace.json"] = str(output_dir / "retrieval_trace.json")
    
    # ── validation_report.json ─────────────────────────────────────────────────
    _write_json(validation_report, output_dir / "validation_report.json")
    exported["validation_report.json"] = str(output_dir / "validation_report.json")
    
    # ── answer.md (plain markdown summary) ─────────────────────────────────────
    answer_md_content = _build_answer_md(query, synthesis_result, validation_report, retrieval_trace)
    answer_md_path = output_dir / "answer.md"
    with open(answer_md_path, "w") as f:
        f.write(answer_md_content)
    exported["answer.md"] = str(answer_md_path)
    
    return exported


def _write_json(data, path: Path):
    """Write JSON data to file."""
    with open(path, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _build_answer_md(query, synthesis_result, validation_report, retrieval_trace) -> str:
    """Build answer.md from components."""
    status = synthesis_result.get("status", "unknown")
    model_used = synthesis_result.get("model_used", False)
    fallback_used = synthesis_result.get("fallback_used", False)
    citations = synthesis_result.get("citations", [])
    safety_notes = synthesis_result.get("safety_notes", [])
    answer_md = synthesis_result.get("answer_md", "_no answer_")
    
    lines = [
        f"# Answer: {query}",
        "",
        f"**Status:** {status}",
        f"**Model used:** {model_used} | **Fallback used:** {fallback_used}",
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}",
        "",
        "---",
        "",
        "## Answer",
        "",
        answer_md,
        "",
        "---",
        "",
        "## Citations",
        "",
    ]
    
    if citations:
        lines.append("| Label | Citation ID | Page | Chunk |")
        lines.append("|-------|------------|------|-------|")
        for cit in citations:
            lines.append(
                f"| {cit.get('citation_label','?')} | {str(cit.get('citation_id',''))[:12]}... | "
                f"{cit.get('page_number','?')} | {str(cit.get('chunk_id',''))[:12]}... |"
            )
    else:
        lines.append("_No citations available._")
    
    if safety_notes:
        lines.extend(["", "## Safety Notes", ""])
        for note in safety_notes:
            lines.append(f"- {note}")
    
    all_pass = validation_report.get("all_pass", False)
    summary = validation_report.get("summary", {})
    lines.extend([
        "",
        "## Validation",
        "",
        f"- **All checks passed:** {all_pass}",
        f"- **Checks:** {summary.get('passed',0)}/{summary.get('total_checks',0)} passed",
        f"- **Warnings:** {summary.get('warnings',0)}",
        "",
        "## Retrieval Trace",
        "",
        f"- **Mode:** {retrieval_trace.get('retrieval_mode')}",
        f"- **Candidates returned:** {retrieval_trace.get('candidates_returned')}",
        f"- **Top chunk:** {retrieval_trace.get('top_chunk_ids', ['N/A'])[0]}",
        f"- **Rerank applied:** {retrieval_trace.get('rerank_applied')}",
    ])
    
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="ODL-5D: Export Answer Package")
    parser.add_argument("--answer-json", type=Path, required=True,
        help="Path to synthesis result JSON (from synthesize_grounded_answer.py)")
    parser.add_argument("--output-dir", type=Path, required=True,
        help="Output directory for package files")
    parser.add_argument("--retrieval-store", type=Path, default=None,
        help="Optional: retrieval store path (for validation)")
    parser.add_argument("--candidates-json", type=Path, default=None,
        help="Optional: pre-retrieved candidates JSON")
    parser.add_argument("--retrieval-trace-json", type=Path, default=None,
        help="Optional: retrieval trace JSON")
    parser.add_argument("--validation-json", type=Path, default=None,
        help="Optional: validation report JSON")
    
    args = parser.parse_args()
    
    # Load synthesis result
    synthesis_result = json.load(open(args.answer_json))
    query = synthesis_result.get("query", "")
    
    # Load candidates
    if args.candidates_json and args.candidates_json.exists():
        candidates = json.load(open(args.candidates_json)).get("candidates", [])
    else:
        candidates = synthesis_result.get("candidates", [])
    
    # Load retrieval trace
    if args.retrieval_trace_json and args.retrieval_trace_json.exists():
        retrieval_trace = json.load(open(args.retrieval_trace_json))
    else:
        retrieval_trace = {
            "retrieval_mode": "unknown",
            "candidates_returned": len(candidates),
            "top_chunk_ids": [c["chunk_id"] for c in candidates[:5]] if candidates else [],
        }
    
    # Load validation report
    if args.validation_json and args.validation_json.exists():
        validation_report = json.load(open(args.validation_json))
    else:
        # Run inline validation
        from validate_grounded_answer import validate_grounded_answer
        validation_report = validate_grounded_answer(
            synthesis_result,
            args.retrieval_store,
        )
    
    exported = export_answer_package(
        query,
        synthesis_result,
        candidates,
        validation_report,
        retrieval_trace,
        args.output_dir,
    )
    
    print("[ODL-5D] Exported answer package:")
    for fname, fpath in exported.items():
        print(f"  {fname}: {fpath}")
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())