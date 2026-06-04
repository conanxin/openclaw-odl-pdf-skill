#!/usr/bin/env python3
"""
session_archive.py — ODL-5F: Session Archive and Unarchive.

Archives or unarchives a session (no file deletion — only metadata changes).

Usage:
  python3 session_archive.py archive --session-id <id>
  python3 session_archive.py unarchive --session-id <id>
  python3 session_archive.py list-archived
  python3 session_archive.py status --session-id <id>
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SESSIONS_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions").expanduser()
INDEX_PATH = SESSIONS_BASE / "session_index.json"

def load_index():
    if INDEX_PATH.exists():
        try:
            return json.loads(INDEX_PATH.read_text())
        except:
            pass
    return {"sessions": {}, "generated_at": "", "version": "1.0"}

def save_index(index):
    index["generated_at"] = datetime.now(timezone.utc).isoformat()
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(index, indent=2, ensure_ascii=False))

def do_archive(session_id: str):
    """Archive a session."""
    session_dir = SESSIONS_BASE / session_id
    meta_path = session_dir / "session_metadata.json"

    if not meta_path.exists():
        print(f"ERROR: Session not found: {session_id}")
        return 1

    meta = json.loads(meta_path.read_text())

    if meta.get("archived", False):
        print(f"Session {session_id} is already archived.")
        return 0

    # Update session metadata
    meta["archived"] = True
    meta["archived_at"] = datetime.now(timezone.utc).isoformat()
    meta["status"] = "archived"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False))

    # Update index
    index = load_index()
    if session_id in index.get("sessions", {}):
        index["sessions"][session_id]["archived"] = True
        index["sessions"][session_id]["status"] = "archived"
        index["sessions"][session_id]["archived_at"] = meta["archived_at"]
        save_index(index)

    print(f"Archived: {session_id}")
    return 0

def do_unarchive(session_id: str):
    """Unarchive a session."""
    session_dir = SESSIONS_BASE / session_id
    meta_path = session_dir / "session_metadata.json"

    if not meta_path.exists():
        print(f"ERROR: Session not found: {session_id}")
        return 1

    meta = json.loads(meta_path.read_text())

    if not meta.get("archived", False):
        print(f"Session {session_id} is not archived.")
        return 0

    # Update session metadata
    meta["archived"] = False
    meta["status"] = "active"
    if "archived_at" in meta:
        meta["unarchived_at"] = datetime.now(timezone.utc).isoformat()
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False))

    # Update index
    index = load_index()
    if session_id in index.get("sessions", {}):
        index["sessions"][session_id]["archived"] = False
        index["sessions"][session_id]["status"] = "active"
        if "unarchived_at" in meta:
            index["sessions"][session_id]["unarchived_at"] = meta["unarchived_at"]
        save_index(index)

    print(f"Unarchived: {session_id}")
    return 0

def list_archived():
    """List all archived sessions."""
    index = load_index()
    archived = [(sid, e) for sid, e in index.get("sessions", {}).items() if e.get("archived", False)]

    if not archived:
        print("No archived sessions.")
        return 0

    print(f"Archived sessions: {len(archived)}")
    print()
    print(f"{'SESSION_ID':<45} {'STATUS':<10} {'ARCHIVED_AT':<26} {'TURN_COUNT':<10} {'LAST_QUERY'}")
    print("-" * 120)
    for sid, e in sorted(archived, key=lambda x: x[1].get("archived_at", ""), reverse=True):
        archived_at = e.get("archived_at", "")[:19] if e.get("archived_at") else "?"
        q = e.get("last_query", "")[:45]
        print(f"{sid:<45} {e.get('status', 'archived'):<10} {archived_at:<26} {e.get('turn_count', 0):<10} {q}")
    return 0

def status(session_id: str):
    """Show archive status for a session."""
    session_dir = SESSIONS_BASE / session_id
    meta_path = session_dir / "session_metadata.json"

    if not meta_path.exists():
        print(f"ERROR: Session not found: {session_id}")
        return 1

    meta = json.loads(meta_path.read_text())
    archived = meta.get("archived", False)

    print(f"Session: {session_id}")
    print(f"  archived:   {archived}")
    print(f"  status:     {meta.get('status', 'unknown')}")
    if archived:
        print(f"  archived_at: {meta.get('archived_at', 'N/A')}")
    if meta.get("unarchived_at"):
        print(f"  unarchived_at: {meta['unarchived_at']}")
    return 0

def main():
    parser = argparse.ArgumentParser(description="Session Archive Manager")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list-archived", help="List all archived sessions")

    arc = sub.add_parser("archive", help="Archive a session")
    arc.add_argument("--session-id", required=True, help="Session ID")

    unarc = sub.add_parser("unarchive", help="Unarchive a session")
    unarc.add_argument("--session-id", required=True, help="Session ID")

    st = sub.add_parser("status", help="Show archive status")
    st.add_argument("--session-id", required=True, help="Session ID")

    args = parser.parse_args()

    if args.command == "archive":
        return do_archive(args.session_id)
    elif args.command == "unarchive":
        return do_unarchive(args.session_id)
    elif args.command == "list-archived":
        return list_archived()
    elif args.command == "status":
        return status(args.session_id)
    else:
        parser.print_help()

if __name__ == "__main__":
    sys.exit(main())