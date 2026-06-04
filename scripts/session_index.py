#!/usr/bin/env python3
"""
session_index.py — ODL-5F: Global Session Index Manager.

Maintains a global index of all sessions at:
  <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions/session_index.json

Supports:
  rebuild  — Scan all session directories and rebuild index from scratch
  list     — List active (non-archived) sessions
  show     — Show detailed info for one session
  update   — Update a single session's index entry
  tag      — Add/remove tags from a session

Usage:
  python3 session_index.py rebuild
  python3 session_index.py list
  python3 session_index.py show --session-id <id>
  python3 session_index.py update --session-id <id>
  python3 session_index.py tag --session-id <id> --add-tag research
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SESSIONS_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions").expanduser()
INDEX_PATH = SESSIONS_BASE / "session_index.json"

def load_index() -> dict:
    """Load existing index or return empty structure."""
    if INDEX_PATH.exists():
        try:
            return json.loads(INDEX_PATH.read_text())
        except:
            pass
    return {"sessions": {}, "generated_at": "", "version": "1.0"}

def save_index(index: dict):
    """Save index to disk."""
    index["generated_at"] = datetime.now(timezone.utc).isoformat()
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(index, indent=2, ensure_ascii=False))

def scan_session_dir(session_id: str) -> dict:
    """Scan a session directory and return index entry."""
    session_dir = SESSIONS_BASE / session_id
    meta_path = session_dir / "session_metadata.json"

    if not meta_path.exists():
        return None

    try:
        meta = json.loads(meta_path.read_text())
    except:
        return None

    # Get package dir for this session
    pkg_base = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5d-answer-package-export").expanduser()
    pkg_dir = pkg_base / session_id

    # Count packages
    package_count = 0
    last_package = None
    if pkg_dir.exists():
        packages = sorted([p for p in pkg_dir.iterdir() if p.is_dir() and not p.name.startswith('.')])
        package_count = len(packages)
        if packages:
            last_package = packages[-1].name

    # Get event count
    events_path = session_dir / "session_events.jsonl"
    event_count = 0
    if events_path.exists():
        event_count = len([l for l in events_path.read_text().strip().split("\n") if l.strip()])

    # Build entry
    entry = {
        "session_id": session_id,
        "title": meta.get("title", _derive_title(meta.get("turns", []))),
        "created_at": meta.get("created_at", ""),
        "updated_at": meta.get("updated_at", ""),
        "status": meta.get("status", "unknown"),
        "turn_count": meta.get("turn_count", 0),
        "last_query": _last_query_from_turns(meta.get("turns", [])),
        "retrieval_store": meta.get("retrieval_store", ""),
        "package_root": str(pkg_dir),
        "package_count": package_count,
        "last_package": last_package,
        "event_count": event_count,
        "archived": meta.get("archived", False),
        "tags": meta.get("tags", []),
        "mode_default": meta.get("mode_default", ""),
    }

    return entry

def _derive_title(turns: list) -> str:
    """Derive a title from the first turn's query."""
    if turns:
        return turns[0].get("query", "Session")[:60]
    return "Untitled Session"

def _last_query_from_turns(turns: list) -> str:
    """Get the last turn's query."""
    if turns:
        return turns[-1].get("query", "")[:80]
    return ""

def rebuild_index():
    """Rebuild the entire index from session directories."""
    print("Rebuilding session index from scratch...")
    index = load_index()
    index["sessions"] = {}
    index["version"] = "1.0"

    if not SESSIONS_BASE.exists():
        print(f"  Sessions base dir not found: {SESSIONS_BASE}")
        save_index(index)
        return

    session_dirs = [d for d in SESSIONS_BASE.iterdir() if d.is_dir() and not d.name.startswith('.')]
    print(f"  Found {len(session_dirs)} session directories")

    for session_dir in sorted(session_dirs):
        session_id = session_dir.name
        entry = scan_session_dir(session_id)
        if entry:
            index["sessions"][session_id] = entry
            print(f"  ✓ {session_id}: {entry['turn_count']} turns, status={entry['status']}, archived={entry['archived']}")
        else:
            print(f"  ✗ {session_id}: could not read metadata")

    print(f"\nIndex rebuilt: {len(index['sessions'])} sessions indexed")
    save_index(index)
    print(f"  Saved to: {INDEX_PATH}")

def list_sessions(include_archived: bool = False, limit: int = 20,
                 tag_filter: list = None, status_filter: str = None,
                 created_after: str = None, created_before: str = None,
                 query_contains: str = None,
                 output_format: str = "text") -> None:
    """List sessions with optional filtering."""
    index = load_index()

    sessions = []
    for sid, entry in index.get("sessions", {}).items():
        # tag filter
        if tag_filter:
            if not all(t in entry.get("tags", []) for t in tag_filter):
                continue
        # status filter
        if status_filter:
            if entry.get("status") != status_filter:
                continue
        # archived filter
        if not include_archived and entry.get("archived"):
            continue
        # created-after filter
        if created_after:
            if entry.get("created_at", "") < created_after:
                continue
        # created-before filter
        if created_before:
            if entry.get("created_at", "") > created_before:
                continue
        # query contains filter
        if query_contains:
            q = entry.get("last_query", "") + entry.get("title", "")
            if query_contains.lower() not in q.lower():
                continue
        sessions.append(entry)

    sessions.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
    sessions = sessions[:limit]

    if not sessions:
        print("No sessions found matching criteria.")
        return

    if output_format == "json":
        print(json.dumps({"sessions": sessions, "total": len(sessions)}, indent=2, ensure_ascii=False))
        return

    print(f"{'SESSION_ID':<45} {'STATUS':<10} {'TAGS':<30} {'TURNS':<6} {'UPDATED':<26} {'LAST_QUERY'}")
    print("-" * 130)
    for s in sessions:
        updated = s.get("updated_at", "")[:19] if s.get("updated_at") else "?"
        archived = " [ARCHIVED]" if s.get("archived") else ""
        title = s.get("title", s.get("last_query", ""))[:40]
        tags_str = ",".join(s.get("tags", []))[:28]
        print(f"{s['session_id']:<45} {s.get('status','?'):<10} {tags_str:<30} {s.get('turn_count',0):<6} {updated} {title}{archived}")

    print(f"\nTotal: {len(sessions)} session(s) shown (of {len(index.get('sessions', {}))} indexed)")

def show_session(session_id: str):
    """Show detailed info for a session."""
    index = load_index()

    # Try from index first
    if session_id in index.get("sessions", {}):
        entry = index["sessions"][session_id]
    else:
        # Rebuild from disk
        entry = scan_session_dir(session_id)
        if not entry:
            print(f"Session not found: {session_id}")
            return

    print(f"Session: {session_id}")
    print(f"  title:       {entry.get('title', 'N/A')}")
    print(f"  status:      {entry.get('status', 'unknown')}")
    print(f"  archived:    {entry.get('archived', False)}")
    print(f"  tags:        {entry.get('tags', [])}")
    print(f"  created:     {entry.get('created_at', 'N/A')}")
    print(f"  updated:     {entry.get('updated_at', 'N/A')}")
    print(f"  turn_count: {entry.get('turn_count', 0)}")
    print(f"  package_count: {entry.get('package_count', 0)}")
    print(f"  last_package: {entry.get('last_package', 'N/A')}")
    print(f"  last_query:  {entry.get('last_query', 'N/A')}")
    print(f"  mode:        {entry.get('mode_default', 'N/A')}")
    print(f"  retrieval_store: {entry.get('retrieval_store', 'N/A')}")
    print(f"  package_root: {entry.get('package_root', 'N/A')}")
    print(f"  event_count: {entry.get('event_count', 0)}")

def update_session(session_id: str):
    """Update a single session's index entry from disk."""
    print(f"Updating index entry for: {session_id}")
    index = load_index()

    entry = scan_session_dir(session_id)
    if not entry:
        print(f"  Could not read session: {session_id}")
        return

    index["sessions"][session_id] = entry
    save_index(index)
    print(f"  Updated: {entry['turn_count']} turns, status={entry['status']}")

def tag_session(session_id: str, add_tags: list = None, remove_tags: list = None):
    """Add or remove tags from a session."""
    index = load_index()

    if session_id not in index.get("sessions", {}):
        # Try to find it
        entry = scan_session_dir(session_id)
        if not entry:
            print(f"Session not found: {session_id}")
            return
        index["sessions"][session_id] = entry

    entry = index["sessions"][session_id]
    tags = list(entry.get("tags", []))

    if add_tags:
        for t in add_tags:
            if t not in tags:
                tags.append(t)
                print(f"  Added tag: {t}")

    if remove_tags:
        for t in remove_tags:
            if t in tags:
                tags.remove(t)
                print(f"  Removed tag: {t}")

    entry["tags"] = tags
    save_index(index)
    print(f"  Tags now: {tags}")

def main():
    parser = argparse.ArgumentParser(description="Session Index Manager")
    sub = parser.add_subparsers(dest="command", required=True)

    # rebuild
    sub.add_parser("rebuild", help="Rebuild index from session directories")

    # list
    lst = sub.add_parser("list", help="List active sessions")
    lst.add_argument("--include-archived", action="store_true", help="Include archived sessions")
    lst.add_argument("--limit", type=int, default=20, help="Max sessions to show")
    lst.add_argument("--tag", action="append", default=[], dest="tag_filter", help="Filter by tag (can repeat)")
    lst.add_argument("--status", default="", help="Filter by status: active/closed/archived")
    lst.add_argument("--created-after", default="", help="ISO date string, sessions created after")
    lst.add_argument("--created-before", default="", help="ISO date string, sessions created before")
    lst.add_argument("--query", default="", help="Filter by query/title containing string")
    lst.add_argument("--json", action="store_true", help="Output as JSON")

    # show
    sh = sub.add_parser("show", help="Show session details")
    sh.add_argument("--session-id", required=True, help="Session ID")

    # update
    up = sub.add_parser("update", help="Update a session's index entry")
    up.add_argument("--session-id", required=True, help="Session ID")

    # tag
    tg = sub.add_parser("tag", help="Add/remove tags from a session")
    tg.add_argument("--session-id", required=True, help="Session ID")
    tg.add_argument("--add-tag", action="append", default=[], help="Tag to add")
    tg.add_argument("--remove-tag", action="append", default=[], help="Tag to remove")

    args = parser.parse_args()

    if args.command == "rebuild":
        rebuild_index()
    elif args.command == "list":
        list_sessions(
            include_archived=args.include_archived,
            limit=args.limit,
            tag_filter=args.tag_filter,
            status_filter=args.status or None,
            created_after=args.created_after or None,
            created_before=args.created_before or None,
            query_contains=args.query or None,
            output_format="json" if args.json else "text",
        )
    elif args.command == "show":
        show_session(args.session_id)
    elif args.command == "update":
        update_session(args.session_id)
    elif args.command == "tag":
        tag_session(args.session_id, add_tags=args.add_tag, remove_tags=args.remove_tag)
    else:
        parser.print_help()

if __name__ == "__main__":
    sys.exit(main())