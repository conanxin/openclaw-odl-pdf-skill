#!/usr/bin/env python3
"""
export_multi_session_report.py — ODL-5F: Multi-Session Report Generator.

Generates comprehensive report across all sessions.

Usage:
  python3 export_multi_session_report.py [--output-dir <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5f-multi-session-management/]
"""
import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

SESSIONS_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions").expanduser()
PACKAGES_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5d-answer-package-export").expanduser()
DEFAULT_OUTPUT = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5f-multi-session-management").expanduser()

def load_index():
    idx_path = SESSIONS_BASE / "session_index.json"
    if idx_path.exists():
        try:
            return json.loads(idx_path.read_text())
        except:
            pass
    return {"sessions": {}}

def scan_session_packages(session_id: str, retrieval_store: Path = None) -> dict:
    """Scan all packages for a session and compute stats."""
    pkg_dir = PACKAGES_BASE / session_id
    if not pkg_dir.exists():
        return {}

    stats = {
        "total_turns": 0,
        "passing_turns": 0,
        "fallback_turns": 0,
        "total_citations": 0,
        "total_pages": 0,
        "missing_page": 0,
        "missing_bbox": 0,
        "fake_citations": 0,
        "fake_chunks": 0,
        "citations_with_page": 0,
        "citations_with_bbox": 0,
    }

    valid_cit_ids = set()
    valid_chunk_ids = set()

    if retrieval_store and retrieval_store.exists():
        try:
            conn = sqlite3.connect(str(retrieval_store))
            valid_cit_ids = {r[0] for r in conn.execute("SELECT citation_id FROM citations").fetchall()}
            valid_chunk_ids = {r[0] for r in conn.execute("SELECT chunk_id FROM chunks").fetchall()}
            conn.close()
        except:
            pass

    for pkg in pkg_dir.iterdir():
        if not pkg.is_dir() or pkg.name.startswith("."):
            continue

        ans_path = pkg / "answer.json"
        if not ans_path.exists():
            continue

        stats["total_turns"] += 1

        try:
            ans = json.loads(ans_path.read_text())
            if ans.get("fallback_used"):
                stats["fallback_turns"] += 1
        except:
            pass

        vr_path = pkg / "validation_report.json"
        if vr_path.exists():
            try:
                vr = json.loads(vr_path.read_text())
                if vr.get("all_pass"):
                    stats["passing_turns"] += 1
            except:
                pass

        cit_path = pkg / "citations.json"
        if cit_path.exists():
            try:
                cits = json.loads(cit_path.read_text())
                stats["total_citations"] += len(cits)
                for c in cits:
                    if c.get("page_number"):
                        stats["citations_with_page"] += 1
                    if c.get("bbox"):
                        stats["citations_with_bbox"] += 1
                    if not c.get("page_number"):
                        stats["missing_page"] += 1
                    if not c.get("bbox"):
                        stats["missing_bbox"] += 1
                    cid = c.get("citation_id", "")
                    if cid and valid_cit_ids and cid not in valid_cit_ids:
                        stats["fake_citations"] += 1
            except:
                pass

        ec_path = pkg / "evidence_chunks.json"
        if ec_path.exists():
            try:
                ec = json.loads(ec_path.read_text())
                for e in ec:
                    chunk_id = e.get("chunk_id", "")
                    if chunk_id and valid_chunk_ids and chunk_id not in valid_chunk_ids:
                        stats["fake_chunks"] += 1
            except:
                pass

    return stats

def generate_report(output_dir: Path, retrieval_store: Path = None) -> dict:
    """Generate the multi-session report."""
    index = load_index()
    sessions = index.get("sessions", {})

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_sessions_indexed": len(sessions),
        "active_sessions": 0,
        "archived_sessions": 0,
        "total_turns": 0,
        "total_packages": 0,
        "passing_packages": 0,
        "fallback_packages": 0,
        "total_citations": 0,
        "citations_with_page": 0,
        "citations_with_bbox": 0,
        "missing_page": 0,
        "missing_bbox": 0,
        "fake_citations": 0,
        "fake_chunks": 0,
        "session_details": [],
    }

    for sid, entry in sorted(sessions.items()):
        archived = entry.get("archived", False)
        if archived:
            report["archived_sessions"] += 1
        else:
            report["active_sessions"] += 1

        stats = scan_session_packages(sid, retrieval_store)

        report["total_turns"] += stats.get("total_turns", 0)
        report["total_packages"] += stats.get("total_turns", 0)
        report["passing_packages"] += stats.get("passing_turns", 0)
        report["fallback_packages"] += stats.get("fallback_turns", 0)
        report["total_citations"] += stats.get("total_citations", 0)
        report["citations_with_page"] += stats.get("citations_with_page", 0)
        report["citations_with_bbox"] += stats.get("citations_with_bbox", 0)
        report["missing_page"] += stats.get("missing_page", 0)
        report["missing_bbox"] += stats.get("missing_bbox", 0)
        report["fake_citations"] += stats.get("fake_citations", 0)
        report["fake_chunks"] += stats.get("fake_chunks", 0)

        session_detail = {
            "session_id": sid,
            "title": entry.get("title", ""),
            "status": entry.get("status", ""),
            "archived": archived,
            "turn_count": entry.get("turn_count", 0),
            "package_count": stats.get("total_turns", 0),
            "passing_count": stats.get("passing_turns", 0),
            "fallback_count": stats.get("fallback_turns", 0),
            "citations_count": stats.get("total_citations", 0),
            "last_query": entry.get("last_query", ""),
            "created_at": entry.get("created_at", ""),
            "tags": entry.get("tags", []),
        }
        report["session_details"].append(session_detail)

    return report

def format_markdown(report: dict) -> str:
    """Format report as Markdown."""
    lines = [
        "# Multi-Session Management Report",
        "",
        f"**Generated:** {report['generated_at']}",
        f"**Total sessions indexed:** {report['total_sessions_indexed']}",
        "",
        "## Summary",
        "",
        f"- **Active sessions:** {report['active_sessions']}",
        f"- **Archived sessions:** {report['archived_sessions']}",
        f"- **Total turns:** {report['total_turns']}",
        f"- **Total packages:** {report['total_packages']}",
        f"- **Passing packages:** {report['passing_packages']}",
        f"- **Fallback packages:** {report['fallback_packages']}",
        "",
        "## Citations",
        "",
        f"- **Total citations:** {report['total_citations']}",
        f"- **Citations with page_number:** {report['citations_with_page']}",
        f"- **Citations with bbox:** {report['citations_with_bbox']}",
        f"- **Missing page_number:** {report['missing_page']}",
        f"- **Missing bbox:** {report['missing_bbox']}",
        f"- **Fake citation IDs:** {report['fake_citations']}",
        f"- **Fake chunk IDs:** {report['fake_chunks']}",
        "",
        "## Session Details",
        "",
    ]

    if report["session_details"]:
        lines.extend([
            "| Session ID | Status | Turns | Packages | Pass | Fallback | Citations | Tags |",
            "|---|---|---|---|---|---|---|---|",
        ])
        for s in report["session_details"]:
            archived = " archived" if s["archived"] else ""
            tags = ",".join(s.get("tags", [])) or "-"
            lines.append(
                f"| {s['session_id']} | {s['status']}{archived} | "
                f"{s['turn_count']} | {s['package_count']} | {s['passing_count']} | "
                f"{s['fallback_count']} | {s['citations_count']} | {tags} |"
            )
    else:
        lines.append("_No sessions indexed yet._")

    lines.extend([
        "",
        "## Recent Queries",
        "",
    ])

    recent = sorted(report.get("session_details", []),
                   key=lambda x: x.get("created_at", ""), reverse=True)[:5]
    for s in recent:
        if s["last_query"]:
            lines.append(f"- [{s['session_id']}] {s['last_query'][:80]}")

    return "\n".join(lines)

def main():
    parser = argparse.ArgumentParser(description="Generate multi-session report")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT),
                       help="Output directory for report")
    parser.add_argument("--retrieval-store", help="Path to retrieval store for validation")

    args = parser.parse_args()
    output_dir = Path(args.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)

    retrieval_store = Path(args.retrieval_store).expanduser() if args.retrieval_store else None

    print("[ODL-5F] Generating multi-session report...")
    report = generate_report(output_dir, retrieval_store)

    # Save JSON
    json_path = output_dir / "multi_session_report.json"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"  JSON: {json_path}")

    # Save Markdown
    md_path = output_dir / "MULTI_SESSION_REPORT.md"
    md_path.write_text(format_markdown(report))
    print(f"  Markdown: {md_path}")

    print()
    print("Summary:")
    print(f"  Sessions indexed: {report['total_sessions_indexed']}")
    print(f"  Active: {report['active_sessions']} | Archived: {report['archived_sessions']}")
    print(f"  Total turns: {report['total_turns']} | Packages: {report['total_packages']}")
    print(f"  Citations: {report['total_citations']} | With page: {report['citations_with_page']} | With bbox: {report['citations_with_bbox']}")
    print(f"  Missing page: {report['missing_page']} | Missing bbox: {report['missing_bbox']}")
    print(f"  Fake citations: {report['fake_citations']} | Fake chunks: {report['fake_chunks']}")

    return 0

if __name__ == "__main__":
    sys.exit(main())