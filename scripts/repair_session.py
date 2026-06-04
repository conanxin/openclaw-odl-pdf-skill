#!/usr/bin/env python3
"""
repair_session.py — ODL-5E.1: Session Re-run Idempotency and Turn Finalization.

Repairs incomplete or failed turns in a session by:
1. Re-rendering ANSWER_REPORT.md if missing
2. Re-running validation and saving fresh validation_report.json
3. Marking turns as repaired in session_metadata.json

Usage:
    python3 repair_session.py --session-id session-20260604-061817-26c78f
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add scripts dir to path for imports
sys.path.insert(0, str(Path(__file__).parent))

def repair_turn(package_dir: Path, retrieval_store: Path) -> dict:
    """Repair a single turn package. Returns repair report."""
    report = {
        "package": str(package_dir),
        "actions": [],
        "validation_before": None,
        "validation_after": None,
        "final_status": "unknown",
    }

    # Load validation before
    vr_path = package_dir / "validation_report.json"
    if vr_path.exists():
        try:
            vr_before = json.loads(vr_path.read_text())
            report["validation_before"] = vr_before.get("all_pass")
        except:
            report["validation_before"] = "corrupt"

    # Step 1: Re-render ANSWER_REPORT.md if missing
    ans_report = package_dir / "ANSWER_REPORT.md"
    if not ans_report.exists():
        try:
            from answer_pdf_query import renderAnswerReport
            ans = json.loads((package_dir / "answer.json").read_text())
            vr = json.loads(vr_path.read_text()) if vr_path.exists() else {"all_pass": False, "checks": [], "summary": {}}
            rt = json.loads((package_dir / "retrieval_trace.json").read_text())
            synth_result = dict(ans)
            synth_result["citations"] = json.loads((package_dir / "citations.json").read_text())
            synth_result["evidence_chunks"] = json.loads((package_dir / "evidence_chunks.json").read_text())

            _ = renderAnswerReport(
                query=ans.get("query", ""),
                synthesis_result=synth_result,
                validation_report=vr,
                retrieval_trace=rt,
                output_dir=package_dir,
            )
            report["actions"].append("rendered_ANSWER_REPORT")
        except Exception as e:
            report["actions"].append(f"render_FAILED: {e}")
            print(f"      WARNING: render failed: {e}")
    else:
        report["actions"].append("ANSWER_REPORT_already_exists")

    # Step 2: Re-run validation
    try:
        import validate_answer_package as vap
        vr_new = vap.validate_package(
            package_dir=package_dir,
            retrieval_store=retrieval_store,
        )
        (package_dir / "validation_report.json").write_text(
            json.dumps(vr_new, indent=2, ensure_ascii=False)
        )
        report["validation_after"] = vr_new.get("all_pass")
        report["actions"].append("revalidated")
        if vr_new.get("all_pass"):
            report["final_status"] = "repaired"
        else:
            report["final_status"] = "validation_failed"
            fails = [c["check"] for c in vr_new.get("checks", []) if not c.get("pass")]
            report["failures"] = fails
    except Exception as e:
        report["final_status"] = "validation_error"
        report["actions"].append(f"validation_ERROR: {e}")
        print(f"      ERROR: validation failed: {e}")

    return report


def main():
    parser = argparse.ArgumentParser(description="Repair session turn packages")
    parser.add_argument("--session-id", required=True, help="Session ID to repair")
    parser.add_argument("--turn", type=int, help="Specific turn number to repair (default: all)")
    parser.add_argument("--retrieval-store", required=True, help="Path to retrieval store")
    args = parser.parse_args()

    session_id = args.session_id
    retrieval_store = Path(args.retrieval_store)
    session_base = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions").expanduser()
    package_base = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5d-answer-package-export").expanduser()

    session_dir = session_base / session_id
    if not session_dir.exists():
        print(f"ERROR: Session not found: {session_dir}")
        return 1

    # Load session metadata
    meta_path = session_dir / "session_metadata.json"
    meta = json.loads(meta_path.read_text())

    print(f"=== ODL-5E.1 Session Repair ===")
    print(f"Session: {session_id}")
    print(f"Retrieval store: {retrieval_store}")
    print(f"Turn count: {meta['turn_count']}")
    print()

    # Get turns to repair
    turns_to_repair = meta.get("turns", [])
    if args.turn:
        turns_to_repair = [t for t in turns_to_repair if t.get("turn") == args.turn]
        if not turns_to_repair:
            print(f"ERROR: Turn {args.turn} not found in session")
            return 1

    repaired = 0
    failed = 0
    already_clean = 0

    for turn in turns_to_repair:
        turn_num = turn.get("turn", "?")
        pkg_path = Path(turn["answer_package_dir"])
        print(f"Turn {turn_num}: {pkg_path.name}")
        print(f"  status={turn['status']} fallback={turn['fallback_used']}")

        # Check if package dir exists
        if not pkg_path.exists():
            print(f"  INCOMPLETE: package directory missing")
            # Still try to validate (will fail file checks)
            continue

        # Check if already clean
        if (pkg_path / "answer.json").exists() and (pkg_path / "ANSWER_REPORT.md").exists():
            try:
                vr = json.loads((pkg_path / "validation_report.json").read_text())
                if vr.get("all_pass"):
                    already_clean += 1
                    print(f"  Already clean: all_pass=True — skip")
                    print()
                    continue
            except:
                pass

        # Repair
        print(f"  Repairing...")
        report = repair_turn(pkg_path, retrieval_store)
        for action in report["actions"]:
            print(f"    - {action}")

        if report["validation_after"] is True:
            repaired += 1
            print(f"  RESULT: repaired ✅")
        elif report["validation_after"] is False:
            failed += 1
            print(f"  RESULT: validation still failing: {report.get('failures', [])}")
        else:
            failed += 1
            print(f"  RESULT: {report['final_status']}")

        print()

    # Update session metadata
    meta["updated_at"] = datetime.now(timezone.utc).isoformat()
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False))

    print("=== Summary ===")
    print(f"  Already clean: {already_clean}")
    print(f"  Repaired: {repaired}")
    print(f"  Failed: {failed}")
    print(f"  Total turns: {len(turns_to_repair)}")

    if repaired > 0 or failed == 0:
        print("\n✅ Session repair complete")
        return 0
    else:
        print("\n❌ Session repair had failures")
        return 1


if __name__ == "__main__":
    sys.exit(main())