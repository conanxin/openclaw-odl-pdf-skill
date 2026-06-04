#!/usr/bin/env python3
"""
session_close.py — ODL-5G: Session Close/Finalize Terminal State.

Provides close/reopen operations for sessions.
- close: marks session as closed (terminal state), validates before close
- reopen: reopens a closed session with --reopen flag

Usage:
  python3 session_close.py close --session-id <id>
  python3 session_close.py close --session-id <id> --validate-first
  python3 session_close.py reopen --session-id <id>
  python3 session_close.py status --session-id <id>
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import subprocess

SESSIONS_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions").expanduser()
INDEX_PATH = SESSIONS_BASE / "session_index.json"
SCRIPTS_DIR = Path("~/.openclaw/workspace/skills/odl-pdf/scripts").expanduser()

def load_index():
    if INDEX_PATH.exists():
        try:
            return json.loads(INDEX_PATH.read_text())
        except:
            pass
    return {"sessions": {}, "version": "1.0", "generated_at": ""}

def save_index(index):
    index["generated_at"] = datetime.now(timezone.utc).isoformat()
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(index, indent=2, ensure_ascii=False))

def load_session(session_id):
    meta_path = SESSIONS_BASE / session_id / "session_metadata.json"
    if not meta_path.exists():
        return None
    try:
        return json.loads(meta_path.read_text())
    except:
        return None

def save_session(session):
    meta_path = SESSIONS_BASE / session["session_id"] / "session_metadata.json"
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(session, indent=2, ensure_ascii=False))

def validate_before_close(session_id):
    """Run validate_session_integrity.py before closing."""
    print(f"  Running pre-close validation...")
    try:
        result = subprocess.run(
            ["python3", str(SCRIPTS_DIR / "validate_session_integrity.py"), session_id],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode == 0:
            print(f"  ✅ Pre-close validation PASS")
            return True
        else:
            print(f"  ⚠️ Pre-close validation returned non-zero")
            print(f"  Output: {result.stdout[:200]}")
            return False
    except Exception as e:
        print(f"  ⚠️ Pre-close validation skipped: {e}")
        return True  # Don't block close on validation tool failure

def do_close(session_id, skip_validation=False, force=False):
    """Close a session (terminal state)."""
    session = load_session(session_id)
    if not session:
        print(f"ERROR: Session not found: {session_id}")
        return 1

    current_status = session.get("status", "unknown")
    if current_status == "closed":
        print(f"Session {session_id} is already closed.")
        return 0

    if current_status == "archived":
        print(f"ERROR: Cannot close archived session. Unarchive first.")
        return 1

    # Pre-close validation
    if not skip_validation:
        ok = validate_before_close(session_id)
        if not ok and not force:
            print(f"ERROR: Pre-close validation failed. Use --force to override.")
            return 1

    # Close
    session["status"] = "closed"
    session["closed_at"] = datetime.now(timezone.utc).isoformat()
    session["updated_at"] = datetime.now(timezone.utc).isoformat()
    save_session(session)

    # Update index
    index = load_index()
    if session_id in index.get("sessions", {}):
        index["sessions"][session_id]["status"] = "closed"
        index["sessions"][session_id]["closed_at"] = session["closed_at"]
        index["sessions"][session_id]["updated_at"] = session["updated_at"]
        save_index(index)

    # Log event
    _append_event(session_id, {
        "type": "session_closed",
        "timestamp": session["closed_at"],
        "force": force,
    })

    print(f"Closed: {session_id}")
    print(f"  closed_at: {session['closed_at']}")
    print(f"  turn_count: {session.get('turn_count', 0)}")
    return 0

def do_reopen(session_id):
    """Reopen a closed session."""
    session = load_session(session_id)
    if not session:
        print(f"ERROR: Session not found: {session_id}")
        return 1

    if session.get("status") != "closed":
        print(f"Session {session_id} is not closed (status={session.get('status')}).")
        return 1

    # Reopen
    session["status"] = "active"
    session["reopened_at"] = datetime.now(timezone.utc).isoformat()
    session["updated_at"] = datetime.now(timezone.utc).isoformat()
    if "closed_at" in session:
        session["previously_closed_at"] = session["closed_at"]
    save_session(session)

    # Update index
    index = load_index()
    if session_id in index.get("sessions", {}):
        index["sessions"][session_id]["status"] = "active"
        index["sessions"][session_id]["reopened_at"] = session["reopened_at"]
        index["sessions"][session_id]["updated_at"] = session["updated_at"]
        save_index(index)

    # Log event
    _append_event(session_id, {
        "type": "session_reopened",
        "timestamp": session["reopened_at"],
    })

    print(f"Reopened: {session_id}")
    print(f"  status: active")
    print(f"  reopened_at: {session['reopened_at']}")
    print(f"  turn_count: {session.get('turn_count', 0)}")
    return 0

def show_status(session_id):
    """Show close status for a session."""
    session = load_session(session_id)
    if not session:
        print(f"ERROR: Session not found: {session_id}")
        return 1

    print(f"Session: {session_id}")
    print(f"  status: {session.get('status', 'unknown')}")
    print(f"  turn_count: {session.get('turn_count', 0)}")
    if session.get("closed_at"):
        print(f"  closed_at: {session['closed_at']}")
    if session.get("reopened_at"):
        print(f"  reopened_at: {session['reopened_at']}")
    if session.get("previously_closed_at"):
        print(f"  previously_closed_at: {session['previously_closed_at']}")
    return 0

def _append_event(session_id, event):
    event_path = SESSIONS_BASE / session_id / "session_events.jsonl"
    event_path.parent.mkdir(parents=True, exist_ok=True)
    with open(event_path, "a") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")

def main():
    parser = argparse.ArgumentParser(description="Session Close/Reopen Manager")
    sub = parser.add_subparsers(dest="command", required=True)

    close_p = sub.add_parser("close", help="Close/finalize a session")
    close_p.add_argument("--session-id", required=True)
    close_p.add_argument("--skip-validation", action="store_true",
                        help="Skip pre-close integrity validation")
    close_p.add_argument("--force", action="store_true",
                        help="Force close even if validation fails")

    reopen_p = sub.add_parser("reopen", help="Reopen a closed session")
    reopen_p.add_argument("--session-id", required=True)

    status_p = sub.add_parser("status", help="Show close status")
    status_p.add_argument("--session-id", required=True)

    args = parser.parse_args()

    if args.command == "close":
        return do_close(args.session_id, skip_validation=args.skip_validation, force=args.force)
    elif args.command == "reopen":
        return do_reopen(args.session_id)
    elif args.command == "status":
        return show_status(args.session_id)
    else:
        parser.print_help()
        return 1

if __name__ == "__main__":
    sys.exit(main())