#!/usr/bin/env python3
"""
test_session_rerun_idempotency.py — ODL-5E.1: Session Re-run Idempotency Test.

Tests:
1. Session state before repair
2. Repair Turn 2
3. Re-validate after repair
4. Re-run a PASS turn — confirm skip/idempotent
5. Confirm no KeyError in any re-run

Usage:
    python3 test_session_rerun_idempotency.py --session-id session-20260604-061817-26c78f \
        --retrieval-store /path/to/retrieval_store.sqlite
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

def run_cmd(cmd, cwd=None):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=cwd)
    return result.returncode, result.stdout, result.stderr

def main():
    parser = argparse.ArgumentParser(description="Test session re-run idempotency")
    parser.add_argument("--session-id", required=True, help="Session ID to test")
    parser.add_argument("--retrieval-store", required=True, help="Path to retrieval store")
    args = parser.parse_args()

    session_id = args.session_id
    retrieval_store = args.retrieval_store
    scripts_dir = Path("~/.openclaw/workspace/skills/odl-pdf/scripts").expanduser()

    print("=" * 60)
    print("ODL-5E.1 SESSION RERUN IDEMPOTENCY TEST")
    print("=" * 60)
    print(f"Session: {session_id}")
    print(f"Retrieval store: {retrieval_store}")
    print()

    results = {
        "session_id": session_id,
        "before_status": None,
        "after_status": None,
        "repaired_turns": [],
        "skipped_turns": [],
        "keyerror_fixed": False,
        "final_validation_pass": False,
        "steps": [],
    }

    # ── Step 1: Validate before repair ────────────────────────────────────────
    print("[Step 1] Validating session before repair...")
    rc, out, err = run_cmd(
        f"python3 validate_session_integrity.py --session-id {session_id} --retrieval-store {retrieval_store}",
        cwd=scripts_dir,
    )
    before_text = out + err
    results["steps"].append({"step": 1, "action": "validate_before", "output": before_text})

    # Parse before status
    if "ALL PASS: ✅ YES" in before_text:
        results["before_status"] = "all_pass"
    elif "ALL PASS: ❌ NO" in before_text:
        results["before_status"] = "validation_failed"
    else:
        results["before_status"] = "unknown"

    print(f"  Before status: {results['before_status']}")
    print()

    # ── Step 2: Repair Turn 2 ─────────────────────────────────────────────────
    print("[Step 2] Repairing session (repair_session.py)...")
    rc, out, err = run_cmd(
        f"python3 repair_session.py --session-id {session_id} --retrieval-store {retrieval_store}",
        cwd=scripts_dir,
    )
    repair_text = out + err
    results["steps"].append({"step": 2, "action": "repair", "output": repair_text})

    if "✅ Session repair complete" in repair_text or "Repaired: 1" in repair_text:
        results["repaired_turns"].append(2)
        print(f"  Repaired turn 2")
    print()

    # ── Step 3: Re-validate after repair ───────────────────────────────────────
    print("[Step 3] Re-validating session after repair...")
    rc, out, err = run_cmd(
        f"python3 validate_session_integrity.py --session-id {session_id} --retrieval-store {retrieval_store}",
        cwd=scripts_dir,
    )
    after_text = out + err
    results["steps"].append({"step": 3, "action": "validate_after", "output": after_text})

    if "ALL PASS: ✅ YES" in after_text:
        results["after_status"] = "all_pass"
    elif "ALL PASS: ❌ NO" in after_text:
        results["after_status"] = "validation_failed"
    else:
        results["after_status"] = "unknown"

    print(f"  After status: {results['after_status']}")
    print()

    # ── Step 4: Re-run repair again — confirm idempotent (no KeyError) ─────────
    print("[Step 4] Re-running repair — testing idempotency (no KeyError)...")
    rc, out, err = run_cmd(
        f"python3 repair_session.py --session-id {session_id} --retrieval-store {retrieval_store}",
        cwd=scripts_dir,
    )
    idempotent_text = out + err
    results["steps"].append({"step": 4, "action": "idempotent_rerun", "output": idempotent_text})

    has_keyerror = "KeyError" in idempotent_text
    results["keyerror_fixed"] = not has_keyerror

    if "Already clean" in idempotent_text:
        results["skipped_turns"] = [1, 2, 3]
        print(f"  Idempotent: all turns already clean, skipped")
    else:
        print(f"  Idempotent re-run output (no KeyError: {results['keyerror_fixed']})")
    print()

    # ── Step 5: Final validation ───────────────────────────────────────────────
    print("[Step 5] Final session validation...")
    rc, out, err = run_cmd(
        f"python3 validate_session_integrity.py --session-id {session_id} --retrieval-store {retrieval_store}",
        cwd=scripts_dir,
    )
    final_text = out + err
    results["steps"].append({"step": 5, "action": "final_validation", "output": final_text})

    results["final_validation_pass"] = "ALL PASS: ✅ YES" in final_text
    print(f"  Final validation: {'✅ PASS' if results['final_validation_pass'] else '❌ FAIL'}")
    print()

    # ── Summary ─────────────────────────────────────────────────────────────────
    print("=" * 60)
    print("RESULTS SUMMARY")
    print("=" * 60)
    print(f"  before_status:             {results['before_status']}")
    print(f"  after_status:              {results['after_status']}")
    print(f"  repaired_turns:            {results['repaired_turns']}")
    print(f"  skipped_turns:             {results['skipped_turns']}")
    print(f"  keyerror_fixed:             {results['keyerror_fixed']}")
    print(f"  final_validation_pass:      {results['final_validation_pass']}")
    print()

    all_ok = (
        results["before_status"] in ("all_pass", "validation_failed") and
        results["after_status"] == "all_pass" and
        len(results["repaired_turns"]) > 0 and
        results["keyerror_fixed"] is True and
        results["final_validation_pass"] is True
    )

    print(f"  OVERALL: {'✅ PASS — idempotency confirmed, KeyError fixed' if all_ok else '❌ FAIL'}")
    print()

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())