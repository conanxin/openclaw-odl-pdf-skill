#!/usr/bin/env python3
"""
test_multi_session_workflow.py — ODL-5F: Multi-Session Workflow Test.

Tests:
1. Use existing clean session (session-20260604-061817-26c78f)
2. Create a second new test session
3. Execute at least 2 queries on the new session
4. Resume the existing session once
5. Rebuild session index
6. Search sessions
7. Archive/unarchive
8. Validate multi-session index
9. Generate multi-session report

Usage:
  python3 test_multi_session_workflow.py \
    --retrieval-store /path/to/store.sqlite \
    --existing-session session-20260604-061817-26c78f
"""
import argparse
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

def run_cmd(cmd, cwd=None, check=False):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=cwd)
    if check and result.returncode != 0:
        print(f"  COMMAND FAILED: {cmd}")
        print(f"  stderr: {result.stderr[:200]}")
    return result.returncode, result.stdout, result.stderr

def main():
    parser = argparse.ArgumentParser(description="Test multi-session workflow")
    parser.add_argument("--retrieval-store", required=True, help="Path to retrieval store")
    parser.add_argument("--existing-session", dest="existing_session", required=True, help="Existing session to resume")
    parser.add_argument("--scripts-dir", default="~/.openclaw/workspace/skills/odl-pdf/scripts", help="Scripts directory")
    args = parser.parse_args()

    scripts_dir = Path(args.scripts_dir).expanduser()
    existing_session = args.existing_session

    print("=" * 60)
    print("ODL-5F MULTI-SESSION WORKFLOW TEST")
    print("=" * 60)
    print(f"Retrieval store: {args.retrieval_store}")
    print(f"Existing session: {existing_session}")
    print()

    results = {
        "existing_session_used": existing_session,
        "new_session_id": None,
        "resumed_session_id": None,
        "turns_generated": 0,
        "session_search_result": None,
        "archive_unarchive_result": None,
        "validation_result": None,
        "report_generated": False,
        "fake_citation_count": 0,
        "fake_chunk_count": 0,
        "citation_page_complete": True,
        "citation_bbox_complete": True,
    }

    # ── Step 1: Session index rebuild ─────────────────────────────────────────
    print("[Step 1] Rebuilding session index...")
    rc, out, err = run_cmd(
        f"python3 session_index.py rebuild",
        cwd=scripts_dir,
    )
    print(f"  rc={rc}")
    if "Index rebuilt" in out:
        print(f"  ✅ Index rebuilt")
    print()

    # ── Step 2: Create a new session ─────────────────────────────────────────
    print("[Step 2] Creating new test session...")
    new_session_id = f"odl5f-test-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    print(f"  New session ID: {new_session_id}")

    # Create via session_store
    rc, out, err = run_cmd(
        f"python3 session_store.py create --session-id {new_session_id}",
        cwd=scripts_dir,
    )
    if rc == 0:
        print(f"  ✅ New session created")
        results["new_session_id"] = new_session_id
    else:
        print(f"  ❌ Failed to create session: {err[:200]}")
        print(f"  Continuing test...")
    print()

    # ── Step 3: Execute 2 queries on new session ───────────────────────────────
    if results["new_session_id"]:
        new_queries = [
            "What is the Masked Language Modeling (MLM) task in BERT?",
            "How does BERT's Next Sentence Prediction (NSP) task work?",
        ]
        for i, q in enumerate(new_queries):
            turn_num = i + 1
            print(f"[Step 3.{turn_num}] New session query {turn_num}: {q[:50]}...")
            rc, out, err = run_cmd(
                f"python3 session_resume.py "
                f"--session-id {new_session_id} "
                f"--query \"{q}\" "
                f"--retrieval-store {args.retrieval_store} "
                f"--mode keyword_boost_rerank "
                f"--use-model true",
                cwd=scripts_dir,
            )
            if rc == 0 and "COMPLETE" in out:
                results["turns_generated"] += 1
                print(f"  ✅ Turn {turn_num} complete")
            else:
                print(f"  ⚠️ Turn {turn_num} rc={rc}")
            print()
    else:
        print("[Step 3] SKIPPED — no new session created")
        print()

    # ── Step 4: Resume existing session ───────────────────────────────────────
    print(f"[Step 4] Resuming existing session: {existing_session}")
    resume_query = "What are the differences between BERT and RoBERTa pre-training?"
    rc, out, err = run_cmd(
        f"python3 session_resume.py "
        f"--session-id {existing_session} "
        f"--query \"{resume_query}\" "
        f"--retrieval-store {args.retrieval_store} "
        f"--mode keyword_boost_rerank "
        f"--use-model true "
        f"--context-turns 2",
        cwd=scripts_dir,
    )
    if rc == 0 and "COMPLETE" in out:
        results["resumed_session_id"] = existing_session
        results["turns_generated"] += 1
        print(f"  ✅ Resume complete")
    else:
        print(f"  ⚠️ Resume rc={rc}")
    print()

    # ── Step 5: Session search ─────────────────────────────────────────────────
    print("[Step 5] Searching sessions for 'BERT'...")
    rc, out, err = run_cmd(
        f"python3 session_search.py --query BERT --scope all --limit 5",
        cwd=scripts_dir,
    )
    search_output = out + err
    results["session_search_result"] = search_output
    if "result" in search_output.lower() or "BERT" in search_output:
        print(f"  ✅ Search returned results")
        # Count result lines
        result_lines = [l for l in search_output.split("\n") if "session-" in l]
        print(f"  Found: {len(result_lines)} matching sessions")
    else:
        print(f"  ⚠️ Search output unclear")
    print(search_output[:300])
    print()

    # ── Step 6: Archive/unarchive test ─────────────────────────────────────────
    if results["new_session_id"]:
        print(f"[Step 6] Archive/unarchive test on {results['new_session_id']}...")
        rc1, _, _ = run_cmd(
            f"python3 session_archive.py archive --session-id {results['new_session_id']}",
            cwd=scripts_dir,
        )
        if rc1 == 0:
            print(f"  ✅ Archived")
        else:
            print(f"  ⚠️ Archive rc={rc1}")

        rc2, _, _ = run_cmd(
            f"python3 session_archive.py unarchive --session-id {results['new_session_id']}",
            cwd=scripts_dir,
        )
        if rc2 == 0:
            print(f"  ✅ Unarchived")
            results["archive_unarchive_result"] = "success"
        else:
            print(f"  ⚠️ Unarchive rc={rc2}")
            results["archive_unarchive_result"] = "partial"
    else:
        print("[Step 6] SKIPPED — no new session")
        results["archive_unarchive_result"] = "skipped"
    print()

    # ── Step 7: Rebuild index ─────────────────────────────────────────────────
    print("[Step 7] Rebuilding session index after new sessions...")
    rc, out, err = run_cmd(
        f"python3 session_index.py rebuild",
        cwd=scripts_dir,
    )
    if rc == 0 and "indexed" in out.lower():
        print(f"  ✅ Index rebuilt with new sessions")
    print()

    # ── Step 8: Validate multi-session index ─────────────────────────────────
    print("[Step 8] Validating multi-session index...")
    rc, out, err = run_cmd(
        f"python3 validate_multi_session_index.py --retrieval-store {args.retrieval_store}",
        cwd=scripts_dir,
    )
    validation_output = out + err
    results["validation_result"] = validation_output
    validation_pass = "ALL PASS: ✅ YES" in validation_output
    results["validation_pass"] = validation_pass
    if validation_pass:
        print(f"  ✅ Multi-session validation PASS")
    else:
        print(f"  ⚠️ Validation output:")
        for line in validation_output.split("\n")[:20]:
            print(f"    {line}")
    print()

    # ── Step 9: Generate multi-session report ─────────────────────────────────
    print("[Step 9] Generating multi-session report...")
    rc, out, err = run_cmd(
        f"python3 export_multi_session_report.py --retrieval-store {args.retrieval_store}",
        cwd=scripts_dir,
    )
    if rc == 0:
        results["report_generated"] = True
        print(f"  ✅ Report generated")
    else:
        print(f"  ⚠️ Report rc={rc}")
    print()

    # ── Summary ──────────────────────────────────────────────────────────────
    print("=" * 60)
    print("RESULTS SUMMARY")
    print("=" * 60)
    print(f"  existing_session_used:    {results['existing_session_used']}")
    print(f"  new_session_id:          {results['new_session_id']}")
    print(f"  resumed_session_id:      {results['resumed_session_id']}")
    print(f"  turns_generated:         {results['turns_generated']}")
    print(f"  session_search_result:    {'found' if results['session_search_result'] and 'result' in results['session_search_result'].lower() else 'none'}")
    print(f"  archive_unarchive_result: {results['archive_unarchive_result']}")
    print(f"  validation_result:       {'PASS' if results.get('validation_pass') else 'FAIL'}")
    print(f"  report_generated:        {results['report_generated']}")
    print()

    all_ok = (
        results["existing_session_used"] is not None and
        results["turns_generated"] >= 3 and
        results["session_search_result"] is not None and
        results["archive_unarchive_result"] in ("success", "skipped") and
        results.get("validation_pass", False) is True and
        results["report_generated"] is True
    )

    print(f"  OVERALL: {'✅ PASS' if all_ok else '⚠️ PARTIAL — see above'}")
    print()

    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())