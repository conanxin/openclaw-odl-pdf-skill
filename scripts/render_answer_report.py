#!/usr/bin/env python3
"""
render_answer_report.py — ODL-5D Answer Report Renderer.

Renders a complete ANSWER_REPORT.md from answer package components.
Can also generate a batch summary across multiple packages.

Usage:
    python3 render_answer_report.py --package-dir DIR [--output PATH]
    python3 render_answer_report.py --batch-dir DIR [--output PATH]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def render_single_report(package_dir: Path, output_path: Path = None) -> str:
    """Render ANSWER_REPORT.md for a single package."""
    package_dir = Path(package_dir)
    
    # Load all components
    answer_data = json.load(open(package_dir / "answer.json"))
    citations_data = json.load(open(package_dir / "citations.json"))
    evidence_data = json.load(open(package_dir / "evidence_chunks.json"))
    retrieval_trace = json.load(open(package_dir / "retrieval_trace.json"))
    validation_report = json.load(open(package_dir / "validation_report.json"))
    
    query = answer_data.get("query", "")
    answer_md = answer_data.get("answer_md", "_no answer_")
    status = answer_data.get("status", "unknown")
    model_used = answer_data.get("model_used", False)
    fallback_used = answer_data.get("fallback_used", False)
    generated_at = answer_data.get("generated_at", "")
    safety_notes = answer_data.get("safety_notes", [])
    invalid_citations = answer_data.get("invalid_citations", [])
    
    all_pass = validation_report.get("all_pass", False)
    summary = validation_report.get("summary", {})
    
    lines = [
        f"# Answer Report",
        "",
        f"**Query:** {query}",
        f"**Status:** {status}",
        f"**Model used:** {model_used} | **Fallback used:** {fallback_used}",
        f"**Generated:** {generated_at}",
        "",
        "---",
        "",
        "## Answer",
        "",
        answer_md,
        "",
        "---",
        "",
        "## Evidence Chunks",
        "",
    ]
    
    # Evidence chunks table
    if evidence_data:
        lines.extend(["| # | Chunk ID | Doc | Pages | Element Types | Score |", "|---|---------|-----|-------|--------------|-------|"])
        for i, ec in enumerate(evidence_data):
            chunk_id = str(ec.get("chunk_id", ""))[0:12]
            doc_id = str(ec.get("doc_id", ""))[0:20]
            pages = str(ec.get("page_numbers", []))
            elem_types = ", ".join(ec.get("element_types", [])[:2])
            score = ec.get("score_total", "N/A")
            if isinstance(score, float):
                score = f"{score:.3f}"
            lines.append(f"| {i+1} | {chunk_id}... | {doc_id}... | {pages} | {elem_types} | {score} |")
    else:
        lines.append("_No evidence chunks_")
    
    # Citations table
    lines.extend(["", "## Citations", ""])
    if citations_data:
        lines.extend(["| Label | Citation ID | Page | BBox | Text Preview |", "|-------|------------|------|------|--------------|"])
        for cit in citations_data:
            label = cit.get("citation_label", "?")
            cid = str(cit.get("citation_id", ""))[0:12]
            page = cit.get("page_number", "?")
            bbox = str(cit.get("bbox", "N/A"))[0:30]
            preview = str(cit.get("text_preview", ""))[0:40]
            lines.append(f"| {label} | {cid}... | {page} | {bbox} | {preview}... |")
    else:
        lines.append("_No citations_")
    
    # Safety notes
    if safety_notes or invalid_citations:
        lines.extend(["", "## Safety Notes", ""])
        for note in safety_notes:
            lines.append(f"- ⚠️ {note}")
        for label in invalid_citations:
            lines.append(f"- ❌ Invalid citation label: {label}")
    
    # Validation
    lines.extend([
        "",
        "## Package Validation",
        "",
        f"- **All checks passed:** {all_pass}",
        f"- **Checks:** {summary.get('passed',0)}/{summary.get('total_checks',0)} passed, {summary.get('failed',0)} failed",
        f"- **Warnings:** {summary.get('warnings',0)}",
    ])
    
    # Retrieval trace
    lines.extend([
        "",
        "## Retrieval Trace",
        "",
        f"- **Mode:** {retrieval_trace.get('retrieval_mode')}",
        f"- **Candidate-k:** {retrieval_trace.get('candidate_k')}",
        f"- **Top-k:** {retrieval_trace.get('top_k')}",
        f"- **Candidates returned:** {retrieval_trace.get('candidates_returned')}",
        f"- **Rerank applied:** {retrieval_trace.get('rerank_applied')}",
        f"- **Top chunk IDs:** {', '.join(str(x)[:12] for x in retrieval_trace.get('top_chunk_ids', [])[:3])}",
    ])
    
    lines.extend([
        "",
        "---",
        f"*Report generated at {datetime.now(timezone.utc).isoformat()} by ODL-5D render_answer_report.py*",
    ])
    
    content = "\n".join(lines)
    
    if output_path:
        with open(output_path, "w") as f:
            f.write(content)
        return str(output_path)
    
    return content


def render_batch_report(batch_dir: Path, output_path: Path = None) -> str:
    """Render a batch summary report across all packages in batch_dir."""
    batch_dir = Path(batch_dir)
    
    package_dirs = sorted([d for d in batch_dir.iterdir() if d.is_dir() and (d / "answer.json").exists()])
    
    if not package_dirs:
        return "# No answer packages found in batch directory"
    
    lines = [
        "# ODL-5D Batch Answer Report Summary",
        "",
        f"**Batch directory:** {batch_dir}",
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}",
        f"**Package count:** {len(package_dirs)}",
        "",
        "---",
        "",
        "## Per-Package Summary",
        "",
        "| # | Query | Status | Citations | Model Used | Fallback | Validation |",
        "|---|-------|--------|----------|-----------|----------|------------|",
    ]
    
    for i, pkg_dir in enumerate(package_dirs):
        try:
            answer_data = json.load(open(pkg_dir / "answer.json"))
            validation_report = json.load(open(pkg_dir / "validation_report.json"))
            citations_data = json.load(open(pkg_dir / "citations.json"))
            
            query_short = answer_data.get("query", "")[:40]
            status = answer_data.get("status", "?")
            model_used = answer_data.get("model_used", False)
            fallback_used = answer_data.get("fallback_used", False)
            all_pass = validation_report.get("all_pass", False)
            citations_count = len(citations_data)
            
            validation_icon = "✅" if all_pass else "❌"
            
            lines.append(
                f"| {i+1} | {query_short}... | {status} | "
                f"{citations_count} | {model_used} | {fallback_used} | {validation_icon} |"
            )
        except Exception as e:
            lines.append(f"| {i+1} | ERROR: {e} | - | - | - | - | ❌ |")
    
    lines.extend([
        "",
        "---",
        "",
        "## Mode Distribution",
        "",
    ])
    
    mode_counts = {}
    for pkg_dir in package_dirs:
        try:
            answer_data = json.load(open(pkg_dir / "answer.json"))
            mode = answer_data.get("mode", "unknown")
            mode_counts[mode] = mode_counts.get(mode, 0) + 1
        except Exception:
            pass
    
    for mode, count in sorted(mode_counts.items()):
        lines.append(f"- **{mode}:** {count}/{len(package_dirs)}")
    
    content = "\n".join(lines)
    
    if output_path:
        with open(output_path, "w") as f:
            f.write(content)
        return str(output_path)
    
    return content


def main():
    parser = argparse.ArgumentParser(description="ODL-5D: Render Answer Report")
    parser.add_argument("--package-dir", type=Path, default=None,
        help="Single package directory")
    parser.add_argument("--batch-dir", type=Path, default=None,
        help="Batch directory containing multiple packages")
    parser.add_argument("--output", type=Path, default=None,
        help="Output path for report (default: print to stdout)")
    
    args = parser.parse_args()
    
    if args.package_dir:
        result = render_single_report(args.package_dir, args.output)
        if not args.output:
            print(result)
    elif args.batch_dir:
        result = render_batch_report(args.batch_dir, args.output)
        if not args.output:
            print(result)
    else:
        print("ERROR: Must specify --package-dir or --batch-dir", file=sys.stderr)
        return 1
    
    if args.output:
        print(f"[ODL-5D] Report written to {args.output}", file=sys.stderr)
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())