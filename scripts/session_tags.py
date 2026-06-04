#!/usr/bin/env python3
"""
session_tags.py — ODL-5G: Session Tagging System.

Supports add/remove/list/filter operations on session tags.
Tags are stored in session_metadata.json and reflected in session_index.json.

Usage:
  python3 session_tags.py add --session-id <id> --tag research
  python3 session_tags.py add --session-id <id> --tag paper --tag benchmark
  python3 session_tags.py remove --session-id <id> --tag research
  python3 session_tags.py list --session-id <id>
  python3 session_tags.py filter --tag research
  python3 session_tags.py filter --tag paper --tag review-needed
  python3 session_tags.py list-all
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

def add_tags(session_id, tags):
    """Add one or more tags to a session."""
    session = load_session(session_id)
    if not session:
        print(f"ERROR: Session not found: {session_id}")
        return 1

    current = set(session.get("tags", []))
    added = []
    for tag in tags:
        if tag not in current:
            current.add(tag)
            added.append(tag)

    if added:
        session["tags"] = sorted(current)
        session["updated_at"] = datetime.now(timezone.utc).isoformat()
        save_session(session)

        # Update index
        index = load_index()
        if session_id in index.get("sessions", {}):
            index["sessions"][session_id]["tags"] = session["tags"]
            index["sessions"][session_id]["updated_at"] = session["updated_at"]
            save_index(index)

        print(f"Added tags: {added}")
    else:
        print(f"No new tags to add (all already present)")

    print(f"Current tags: {sorted(current)}")
    return 0

def remove_tags(session_id, tags):
    """Remove one or more tags from a session."""
    session = load_session(session_id)
    if not session:
        print(f"ERROR: Session not found: {session_id}")
        return 1

    current = set(session.get("tags", []))
    removed = []
    for tag in tags:
        if tag in current:
            current.remove(tag)
            removed.append(tag)

    if removed:
        session["tags"] = sorted(current)
        session["updated_at"] = datetime.now(timezone.utc).isoformat()
        save_session(session)

        # Update index
        index = load_index()
        if session_id in index.get("sessions", {}):
            index["sessions"][session_id]["tags"] = session["tags"]
            index["sessions"][session_id]["updated_at"] = session["updated_at"]
            save_index(index)

        print(f"Removed tags: {removed}")
    else:
        print(f"No tags to remove")

    print(f"Current tags: {sorted(current)}")
    return 0

def list_session_tags(session_id):
    """List tags for a specific session."""
    session = load_session(session_id)
    if not session:
        print(f"ERROR: Session not found: {session_id}")
        return 1

    tags = session.get("tags", [])
    print(f"Session: {session_id}")
    print(f"  tags: {tags if tags else '(none)'}")
    print(f"  status: {session.get('status', 'unknown')}")
    print(f"  turn_count: {session.get('turn_count', 0)}")
    return 0

def filter_by_tags(tag_filter, include_archived=False):
    """Filter sessions by tag(s)."""
    index = load_index()
    sessions = index.get("sessions", {})

    results = []
    for sid, entry in sessions.items():
        if not include_archived and entry.get("archived"):
            continue
        session_tags = entry.get("tags", [])
        if all(t in session_tags for t in tag_filter):
            results.append((sid, entry))

    if not results:
        print(f"No sessions match tags: {tag_filter}")
        return 0

    print(f"Sessions matching all tags {tag_filter}: {len(results)}")
    print()
    print(f"{'SESSION_ID':<45} {'STATUS':<10} {'TAGS':<30} {'TURNS':<6} {'LAST_QUERY'[:40]}")
    print("-" * 130)
    for sid, entry in sorted(results, key=lambda x: x[1].get("updated_at", ""), reverse=True):
        tags_str = ",".join(entry.get("tags", []))[:28]
        q = entry.get("last_query", "")[:40]
        archived = " [ARCH]" if entry.get("archived") else ""
        print(f"{sid:<45} {entry.get('status', '?'):<10} {tags_str:<30} {entry.get('turn_count', 0):<6} {q}{archived}")

    return 0

def list_all_tags():
    """List all unique tags across all sessions."""
    index = load_index()
    sessions = index.get("sessions", {})

    all_tags = {}
    for sid, entry in sessions.items():
        for tag in entry.get("tags", []):
            if tag not in all_tags:
                all_tags[tag] = []
            all_tags[tag].append(sid)

    if not all_tags:
        print("No tags defined across any session.")
        return 0

    print(f"All tags ({len(all_tags)}):")
    for tag, sids in sorted(all_tags.items()):
        print(f"  {tag}: {len(sids)} session(s) — {', '.join(sids[:3])}{'...' if len(sids) > 3 else ''}")

    return 0

def main():
    parser = argparse.ArgumentParser(description="Session Tagging System")
    sub = parser.add_subparsers(dest="command", required=True)

    # add
    p_add = sub.add_parser("add", help="Add tag(s) to a session")
    p_add.add_argument("--session-id", required=True)
    p_add.add_argument("--tag", action="append", required=True, dest="tags")

    # remove
    p_rem = sub.add_parser("remove", help="Remove tag(s) from a session")
    p_rem.add_argument("--session-id", required=True)
    p_rem.add_argument("--tag", action="append", required=True, dest="tags")

    # list
    p_lst = sub.add_parser("list", help="List tags for a session")
    p_lst.add_argument("--session-id", required=True)

    # filter
    p_flt = sub.add_parser("filter", help="Filter sessions by tag(s)")
    p_flt.add_argument("--tag", action="append", required=True, dest="tags")
    p_flt.add_argument("--include-archived", action="store_true")

    # list-all
    sub.add_parser("list-all", help="List all unique tags")

    args = parser.parse_args()

    if args.command == "add":
        return add_tags(args.session_id, args.tags)
    elif args.command == "remove":
        return remove_tags(args.session_id, args.tags)
    elif args.command == "list":
        return list_session_tags(args.session_id)
    elif args.command == "filter":
        return filter_by_tags(args.tags, include_archived=args.include_archived)
    elif args.command == "list-all":
        return list_all_tags()
    else:
        parser.print_help()
        return 1

if __name__ == "__main__":
    sys.exit(main())