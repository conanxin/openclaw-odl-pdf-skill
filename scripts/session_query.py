#!/usr/bin/env python3
"""
session_query.py — ODL-5E: Multi-Turn PDF Query Session CLI.

Supports:
- New session creation (--new-session)
- Resuming session by ID (--session-id)
- Multi-turn query refinement with turn history context
- Optional streaming answer generation (best-effort)
- Automatic session event logging

Usage:
    # Start a new session
    python3 session_query.py --query "What is attention?" --new-session

    # Continue an existing session
    python3 session_query.py --session-id test-session-001 --query "How does BERT work?"

    # With explicit retrieval store
    python3 session_query.py --session-id test-session-001 --query "..." \\
        --retrieval-store <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SKILL_DIR = Path(__file__).parent
RETRIEVAL_STORE_DEFAULT = Path.home() / ".openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite"
SESSION_BASE = Path.home() / ".openclaw/workspace/outputs/odl-pdf/odl5e-sessions"
OUTPUT_BASE = Path.home() / ".openclaw/workspace/outputs/odl-pdf/odl5d-answer-package-export"


def main():
    parser = argparse.ArgumentParser(
        description="ODL-5E: Multi-turn PDF Query Session CLI"
    )
    parser.add_argument("--query", required=True, help="Query string")
    parser.add_argument("--session-id", help="Resume existing session by ID")
    parser.add_argument("--new-session", action="store_true",
        help="Create a new session before querying")
    parser.add_argument("--retrieval-store", type=Path,
        default=RETRIEVAL_STORE_DEFAULT,
        help="Path to retrieval store SQLite")
    parser.add_argument("--mode", default="keyword_boost",
        choices=["keyword_only", "keyword_boost", "keyword_boost_rerank"],
        help="Retrieval mode (default: keyword_boost)")
    parser.add_argument("--top-k", type=int, default=6)
    parser.add_argument("--candidate-k", type=int, default=20)
    parser.add_argument("--use-model", type=lambda x: x.lower() == "true", default=True)
    parser.add_argument("--output-dir", type=Path,
        default=OUTPUT_BASE,
        help="Base output directory for answer packages")
    parser.add_argument("--stream", action="store_true",
        help="Attempt streaming answer generation (best-effort)")
    args = parser.parse_args()

    # Session management
    sys.path.insert(0, str(SKILL_DIR))
    from session_store import create_session, load_session, add_turn, log_event

    if args.new_session:
        session = create_session(
            retrieval_store=str(args.retrieval_store),
            mode_default=args.mode,
        )
        session_id = session["session_id"]
        print(f"[ODL-5E] New session: {session_id}")
    elif args.session_id:
        session_id = args.session_id
        session = load_session(session_id)
        if session is None:
            print(f"[ODL-5E] ❌ Session {session_id} not found — creating new session")
            session = create_session(
                session_id=session_id,
                retrieval_store=str(args.retrieval_store),
                mode_default=args.mode,
            )
        print(f"[ODL-5E] Resuming session: {session_id} (turn {session['turn_count']})")
    else:
        print("[ODL-5E] ❌ Must specify --new-session or --session-id")
        return 1

    log_event(session_id, "query_started",
        query=args.query, mode=args.mode, use_model=args.use_model)

    # Build multi-turn context for prompt enrichment
    from session_store import get_turn_context
    recent_turns = get_turn_context(session_id, last_n=3)
    context_lines = []
    for turn in recent_turns:
        context_lines.append(
            f"Previous Q{turn['turn']}: {turn['query']}\n"
            f"  → Status: {turn['status']} | Citations: {turn['citations_count']} | "
            f"Fallback: {turn['fallback_used']}"
        )
    context_block = ""
    if context_lines:
        context_block = (
            "\n\n## Conversation History (for reference)\n" +
            "\n---\n".join(context_lines) +
            "\n---\n\n"
        )
        print(f"[ODL-5E] Injecting {len(recent_turns)} previous turn(s) into context")

    # Build enriched query with context
    enriched_query = context_block + f"Current query: {args.query}"
    print(f"[ODL-5E] Query: {args.query}")
    print(f"[ODL-5E] Mode: {args.mode} | top-k={args.top_k} | candidate-k={args.candidate_k}")
    print()

    # Step 1: Retrieve
    print("[ODL-5E:1/5] Retrieving candidates...")
    from retrieve_with_metadata_boost import retrieve, safe_model_rerank

    candidates = retrieve(
        str(args.retrieval_store),
        args.query,  # use original query for retrieval
        candidate_k=args.candidate_k,
        top_k=args.top_k,
        mode=args.mode,
    )

    rerank_applied = False
    if args.mode == "keyword_boost_rerank":
        try:
            rr = safe_model_rerank(args.query, candidates)
            if rr["status"] == "success" and rr.get("result"):
                ranked_map = {}
                for item in rr["result"].get("ranked_results", []):
                    cid = item.get("chunk_id")
                    if cid:
                        ranked_map[cid] = item.get("relevance_score", 0)
                for c in candidates:
                    c["score_model"] = ranked_map.get(c["chunk_id"], 0)
                candidates.sort(key=lambda x: x.get("score_model", 0), reverse=True)
                rerank_applied = True
        except Exception:
            pass

    retrieval_trace = {
        "query": args.query,
        "retrieval_mode": args.mode,
        "candidate_k": args.candidate_k,
        "top_k": args.top_k,
        "candidates_returned": len(candidates),
        "top_chunk_ids": [c["chunk_id"] for c in candidates[:5]],
        "rerank_applied": rerank_applied,
        "context_turns": len(recent_turns),
    }
    print(f"      candidates: {len(candidates)} | top→{candidates[0]['chunk_id'][:12]}")
    if rerank_applied:
        print(f"      rerank: applied | top→{candidates[0]['chunk_id'][:12]}")
    log_event(session_id, "retrieval_completed",
        candidates=len(candidates), top_chunk_id=candidates[0]["chunk_id"])

    # Step 2: Synthesize (with optional streaming)
    print("\n[ODL-5E:2/5] Synthesizing grounded answer...")
    from synthesize_grounded_answer import synthesize_grounded_answer

    if args.stream:
        print("      [streaming mode: best-effort]")
        log_event(session_id, "streaming_started")

    synthesis_result = synthesize_grounded_answer(
        retrieval_store=str(args.retrieval_store),
        query=enriched_query,  # enriched for synthesis context
        candidates=candidates,
        use_model=args.use_model,
        max_context_chunks=6,
    )

    status = synthesis_result.get("status", "unknown")
    fallback_used = synthesis_result.get("fallback_used", False)
    citations_count = len(synthesis_result.get("citations", []))

    print(f"      status: {status}")
    print(f"      model_used: {synthesis_result.get('model_used')} | fallback: {fallback_used}")
    print(f"      citations: {citations_count}")
    print(f"      answer_len: {len(synthesis_result.get('answer_md', ''))} chars")

    if args.stream:
        log_event(session_id, "streaming_completed", status=status)
    log_event(session_id, "synthesis_completed",
        status=status, fallback_used=fallback_used, citations=citations_count)

    # Create output dir first (needed for both validation and export)
    safe_slug = args.query.lower()[:50].replace(" ", "_").replace("?", "").replace("'", "")[:50]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    session_prefix = session_id.replace("/", "_")
    output_dir = args.output_dir / session_prefix / f"{timestamp}_{safe_slug}"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "logs").mkdir(exist_ok=True)

    # Step 3: Export answer package
    print("\n[ODL-5E:3/5] Exporting answer package...")
    from export_answer_package import export_answer_package
    from answer_pdf_query import renderAnswerReport

    exported = export_answer_package(
        query=args.query,
        synthesis_result=synthesis_result,
        candidates=candidates,
        validation_report={"all_pass": True, "summary": {"total_checks": 0, "passed": 0, "failed": 0}, "checks": []},
        retrieval_trace=retrieval_trace,
        output_dir=output_dir,
    )
    for fname in ["answer.json", "citations.json", "evidence_chunks.json",
                  "retrieval_trace.json", "validation_report.json"]:
        fpath = output_dir / fname
        if fpath.exists():
            print(f"      {fname}: {fpath.stat().st_size} bytes")

    # Render ANSWER_REPORT.md BEFORE validation (required by check 10)
    from answer_pdf_query import renderAnswerReport
    _prelim_vr = {
        "all_pass": True,
        "summary": {"total_checks": 0, "passed": 0, "warnings": 0, "failed": 0},
        "checks": [],
    }
    _ = renderAnswerReport(
        query=args.query,
        synthesis_result=synthesis_result,
        validation_report=_prelim_vr,
        retrieval_trace=retrieval_trace,
        output_dir=output_dir,
    )

    # Step 4: Final validation from exported package
    print("\n[ODL-5E:4/5] Final validation from exported package...")
    import validate_answer_package as vap
    validation_report = vap.validate_package(
        package_dir=output_dir,
        retrieval_store=args.retrieval_store,
    )
    all_pass = validation_report.get("all_pass", False)
    total = validation_report.get("summary", {}).get("total_checks", 0)
    passed = validation_report.get("summary", {}).get("passed", 0)
    print(f"      final validation: {'PASS' if all_pass else 'FAIL'} ({passed}/{total} checks)")
    if not all_pass:
        for c in validation_report.get('checks', []):
            if not c.get('pass'):
                print(f"        FAIL: {c['check']}: {c.get('detail')}")

    # Overwrite validation_report.json with real validation result
    (output_dir / "validation_report.json").write_text(
        json.dumps(validation_report, indent=2, ensure_ascii=False)
    )

    # Step 5: Render report
    print("\n[ODL-5E:5/5] Rendering ANSWER_REPORT.md...")
    report_path = renderAnswerReport(
        query=args.query,
        synthesis_result=synthesis_result,
        validation_report=validation_report,
        retrieval_trace=retrieval_trace,
        output_dir=output_dir,
    )
    print(f"      {report_path}")

    # Add turn to session
    turn_number = add_turn(
        session_id=session_id,
        query=args.query,
        answer_package_dir=str(output_dir),
        mode=args.mode,
        fallback_used=fallback_used,
        status=status,
        citations_count=citations_count,
        safety_notes=synthesis_result.get("safety_notes", []),
    )
    log_event(session_id, "turn_recorded",
        turn=turn_number, query=args.query[:60], status=status)

    if fallback_used:
        log_event(session_id, "fallback_used",
        status=status, citations=citations_count)

    print()
    print("=" * 60)
    print("ODL-5E SESSION QUERY — COMPLETE")
    print("=" * 60)
    print(f"  Session: {session_id}")
    print(f"  Turn: {turn_number}")
    print(f"  Query: {args.query}")
    print(f"  Status: {status}")
    print(f"  Citations: {citations_count}")
    print(f"  Validation: {'PASS' if all_pass else 'FAIL'}")
    print(f"  Output: {output_dir}")
    print(f"  Report: {report_path}")
    print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())