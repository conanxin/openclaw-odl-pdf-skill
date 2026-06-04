#!/usr/bin/env python3
"""
session_search.py — ODL-5F: Cross-Session Query Search.

Searches across all sessions for matching queries, answers, doc_ids, citation text, or tags.
No embedding required — uses simple JSON keyword search against session metadata and packages.

Usage:
  python3 session_search.py --query "attention" --scope queries
  python3 session_search.py --doc-id "bert_pre_training"
  python3 session_search.py --tag research
  python3 session_search.py --query "pre-training" --scope answers
  python3 session_search.py --citation-text "MNLI"
  python3 session_search.py --scope all --limit 10
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SESSIONS_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions").expanduser()
PACKAGES_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5d-answer-package-export").expanduser()

def search_sessions(query: str = None, doc_id: str = None, tag: str = None,
                    citation_text: str = None, scope: str = "all",
                    limit: int = 20) -> list:
    """
    Search across sessions.
    Returns list of matching entries with session_id, turn, query, answer_preview, score.
    """
    results = []

    if not SESSIONS_BASE.exists():
        return results

    session_dirs = [d for d in SESSIONS_BASE.iterdir() if d.is_dir() and not d.name.startswith(".")]

    for session_dir in sorted(session_dirs):
        session_id = session_dir.name
        meta_path = session_dir / "session_metadata.json"

        if not meta_path.exists():
            continue

        try:
            meta = json.loads(meta_path.read_text())
        except:
            continue

        turns = meta.get("turns", [])

        for turn in turns:
            turn_num = turn.get("turn", "?")
            pkg_dir = Path(turn.get("answer_package_dir", ""))

            # Build match info
            match = {
                "session_id": session_id,
                "turn": turn_num,
                "query": turn.get("query", ""),
                "status": turn.get("status", ""),
                "fallback": turn.get("fallback_used", False),
                "citations_count": turn.get("citations_count", 0),
                "mode": turn.get("mode", ""),
                "answer_preview": "",
                "doc_ids": [],
                "matched_on": [],
                "score": 0,
            }

            matched = False

            # Match by query text
            if query:
                q = turn.get("query", "").lower()
                if query.lower() in q:
                    match["matched_on"].append("query_text")
                    match["score"] += 10
                    matched = True

            # Match by tag
            if tag:
                session_tags = meta.get("tags", [])
                if tag in session_tags:
                    match["matched_on"].append("session_tag")
                    match["score"] += 5
                    matched = True

            # Check package for doc_id, citation text, answer preview
            if pkg_dir.exists():
                ans_path = pkg_dir / "answer.json"
                if ans_path.exists():
                    try:
                        ans = json.loads(ans_path.read_text())
                        answer_md = ans.get("answer_md", "")

                        # Answer text search
                        if query and query.lower() in answer_md.lower():
                            if "answer_text" not in match["matched_on"]:
                                match["matched_on"].append("answer_text")
                                match["score"] += 3
                            matched = True

                        # Answer preview
                        match["answer_preview"] = answer_md[:200].replace("\n", " ")

                        # Fallback mode
                        match["fallback"] = ans.get("fallback_used", False)
                    except:
                        pass

                # Check doc_ids in evidence_chunks
                ec_path = pkg_dir / "evidence_chunks.json"
                if ec_path.exists():
                    try:
                        ec = json.loads(ec_path.read_text())
                        chunk_doc_ids = [e.get("doc_id", "") for e in ec]
                        match["doc_ids"] = list(set(chunk_doc_ids))

                        if doc_id:
                            if doc_id in chunk_doc_ids:
                                match["matched_on"].append("doc_id")
                                match["score"] += 8
                                matched = True
                    except:
                        pass

                # Check citation text preview
                cit_path = pkg_dir / "citations.json"
                if citation_text and cit_path.exists():
                    try:
                        cits = json.loads(cit_path.read_text())
                        for c in cits:
                            if citation_text.lower() in c.get("text_preview", "").lower():
                                match["matched_on"].append("citation_text")
                                match["score"] += 6
                                matched = True
                                break
                    except:
                        pass

            # Filter by scope
            if scope == "queries" and "query_text" not in match["matched_on"]:
                matched = False
            elif scope == "answers" and "answer_text" not in match["matched_on"] and "query_text" not in match["matched_on"]:
                # Show if query matched
                if "query_text" in match["matched_on"]:
                    matched = True
                else:
                    matched = False

            if matched:
                results.append(match)

    # Sort by score descending
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:limit]

def format_results(results: list) -> str:
    """Format search results for display."""
    if not results:
        return "No results found."

    lines = []
    lines.append(f"{'SESSION_ID':<45} {'TURN':<5} {'SCORE':<6} {'MATCHED_ON':<25} QUERY")
    lines.append("-" * 130)

    for r in results:
        sid = r["session_id"][:44]
        turn = r["turn"]
        score = r["score"]
        matched = ",".join(r["matched_on"])[:24]
        q = r["query"][:45]
        fallback = " [FB]" if r["fallback"] else ""
        lines.append(f"{sid:<45} {turn:<5} {score:<6} {matched:<25} {q}{fallback}")

    lines.append(f"\nTotal: {len(results)} result(s)")
    return "\n".join(lines)

def main():
    parser = argparse.ArgumentParser(description="Search across sessions")
    parser.add_argument("--query", help="Query text to search for")
    parser.add_argument("--doc-id", help="Document ID to search for")
    parser.add_argument("--tag", help="Session tag to search for")
    parser.add_argument("--citation-text", help="Citation text preview to search for")
    parser.add_argument("--scope", default="all",
                       choices=["all", "queries", "answers"],
                       help="Scope of search")
    parser.add_argument("--limit", type=int, default=20, help="Max results")

    args = parser.parse_args()

    if not any([args.query, args.doc_id, args.tag, args.citation_text]):
        parser.print_help()
        print("\nError: At least one search criterion required (--query, --doc-id, --tag, --citation-text)")
        return 1

    print(f"[ODL-5F] Searching sessions...")
    if args.query:
        print(f"  query: {args.query}")
    if args.doc_id:
        print(f"  doc_id: {args.doc_id}")
    if args.tag:
        print(f"  tag: {args.tag}")
    if args.citation_text:
        print(f"  citation_text: {args.citation_text}")
    print(f"  scope: {args.scope}")
    print()

    results = search_sessions(
        query=args.query,
        doc_id=args.doc_id,
        tag=args.tag,
        citation_text=args.citation_text,
        scope=args.scope,
        limit=args.limit,
    )

    print(format_results(results))

    return 0

if __name__ == "__main__":
    sys.exit(main())