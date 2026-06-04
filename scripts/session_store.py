#!/usr/bin/env python3
"""
session_store.py — ODL-5E: Session Store and Event Log Infrastructure.

Provides:
- Session creation, loading, appending
- Session event logging (jsonl)
- Session validation
- Turn history management
"""
import json, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


SESSION_BASE = Path.home() / ".openclaw/workspace/outputs/odl-pdf/odl5e-sessions"


# ── Session Metadata ────────────────────────────────────────────────────────────

def create_session(
    session_id: Optional[str] = None,
    retrieval_store: Optional[str] = None,
    mode_default: str = "keyword_boost",
) -> dict:
    """Create a new session."""
    if session_id is None:
        session_id = f"session-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc).isoformat()
    session = {
        "session_id": session_id,
        "created_at": now,
        "updated_at": now,
        "retrieval_store": str(retrieval_store) if retrieval_store else None,
        "mode_default": mode_default,
        "turn_count": 0,
        "status": "active",
        "safety_notes": [],
        "turns": [],
    }
    _write_session(session)
    _append_event(session_id, {"type": "session_created", "timestamp": now})
    return session


def load_session(session_id: str) -> Optional[dict]:
    """Load a session by ID."""
    meta_path = _session_meta_path(session_id)
    if not meta_path.exists():
        return None
    return json.loads(meta_path.read_text())


def _write_session(session: dict) -> None:
    """Write session metadata."""
    session["updated_at"] = datetime.now(timezone.utc).isoformat()
    meta_path = _session_meta_path(session["session_id"])
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(session, indent=2, ensure_ascii=False))


def _session_meta_path(session_id: str) -> Path:
    return SESSION_BASE / session_id / "session_metadata.json"


# ── Turn Management ───────────────────────────────────────────────────────────

def add_turn(
    session_id: str,
    query: str,
    answer_package_dir: Optional[str] = None,
    mode: Optional[str] = None,
    fallback_used: bool = False,
    status: str = "unknown",
    citations_count: int = 0,
    safety_notes: Optional[list] = None,
) -> int:
    """Append a turn record to a session. Returns turn number."""
    session = load_session(session_id)
    if session is None:
        return -1

    session["turn_count"] += 1
    turn_number = session["turn_count"]

    turn = {
        "turn": turn_number,
        "query": query,
        "mode": mode,
        "answer_package_dir": str(answer_package_dir) if answer_package_dir else None,
        "fallback_used": fallback_used,
        "status": status,
        "citations_count": citations_count,
        "safety_notes": safety_notes or [],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    session["turns"].append(turn)
    _write_session(session)

    event = {
        "type": "query_completed",
        "turn": turn_number,
        "timestamp": turn["timestamp"],
        "status": status,
        "fallback_used": fallback_used,
        "citations_count": citations_count,
    }
    _append_event(session_id, event)
    return turn_number


def get_turn_context(session_id: str, last_n: int = 3) -> list[dict]:
    """Get the last N turns as context for a new query."""
    session = load_session(session_id)
    if session is None:
        return []
    return session["turns"][-last_n:]


# ── Event Log ──────────────────────────────────────────────────────────────────

def _append_event(session_id: str, event: dict) -> None:
    """Append a structured event to the session's jsonl log."""
    event_path = SESSION_BASE / session_id / "session_events.jsonl"
    event_path.parent.mkdir(parents=True, exist_ok=True)
    with open(event_path, "a") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def log_event(session_id: str, event_type: str, **kwargs) -> None:
    """Log a typed event with optional fields."""
    event = {"type": event_type, "timestamp": datetime.now(timezone.utc).isoformat()}
    event.update(kwargs)
    _append_event(session_id, event)


def load_events(session_id: str) -> list[dict]:
    """Load all events for a session."""
    event_path = SESSION_BASE / session_id / "session_events.jsonl"
    if not event_path.exists():
        return []
    events = []
    with open(event_path) as f:
        for line in f:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    return events


# ── Session Validation ────────────────────────────────────────────────────────

def validate_session(session_id: str, retrieval_store: Optional[Path] = None) -> dict:
    """Validate a session's structural integrity."""
    session = load_session(session_id)
    if session is None:
        return {"valid": False, "errors": [f"Session {session_id} not found"]}

    errors = []
    warnings = []
    checks = []

    # Check required fields
    required = ["session_id", "created_at", "updated_at", "turn_count", "status", "turns"]
    for field in required:
        if field not in session:
            errors.append(f"Missing required field: {field}")

    # Check session_id consistency
    if session.get("session_id") != session_id:
        errors.append("session_id mismatch")

    # Check turns
    expected_turns = session.get("turn_count", 0)
    actual_turns = len(session.get("turns", []))
    if expected_turns != actual_turns:
        errors.append(f"turn_count mismatch: expected {expected_turns}, got {actual_turns}")

    # Check turn numbering
    for i, turn in enumerate(session.get("turns", [])):
        if turn.get("turn") != i + 1:
            errors.append(f"Turn {i+1} has wrong number: {turn.get('turn')}")

    # Check events file exists
    event_path = SESSION_BASE / session_id / "session_events.jsonl"
    if not event_path.exists():
        warnings.append("session_events.jsonl not found")
    else:
        events = load_events(session_id)
        if not events:
            warnings.append("session_events.jsonl is empty")
        elif events[0].get("type") != "session_created":
            errors.append("First event must be session_created")

    # Validate each turn's answer package if dir provided
    package_errors = []
    if retrieval_store:
        import sqlite3
        conn = sqlite3.connect(str(retrieval_store))
        valid_chunk_ids = {r[0] for r in conn.execute("SELECT chunk_id FROM chunks").fetchall()}
        valid_cit_ids = {r[0] for r in conn.execute("SELECT citation_id FROM citations").fetchall()}
        conn.close()

        for turn in session.get("turns", []):
            pkg_dir = turn.get("answer_package_dir")
            if pkg_dir and Path(pkg_dir).exists():
                try:
                    cj = json.loads((Path(pkg_dir) / "citations.json").read_text())
                    for cit in cj:
                        if cit.get("citation_id") and cit["citation_id"] not in valid_cit_ids:
                            package_errors.append(f"Turn {turn['turn']}: fake citation {cit['citation_id']}")
                        if not cit.get("page_number"):
                            package_errors.append(f"Turn {turn['turn']}: missing page_number")
                except Exception as e:
                    package_errors.append(f"Turn {turn['turn']}: package read error: {e}")

    checks.append({
        "check": "session_metadata_valid",
        "pass": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    })
    checks.append({
        "check": "turn_count_consistent",
        "pass": len(errors) == 0,
        "errors": [e for e in errors if "turn_count" in e or "turn" in e],
    })
    checks.append({
        "check": "package_citation_integrity",
        "pass": len(package_errors) == 0,
        "errors": package_errors,
    })

    all_pass = len(errors) == 0 and len(package_errors) == 0

    return {
        "session_id": session_id,
        "valid": all_pass,
        "turn_count": session.get("turn_count", 0),
        "status": session.get("status", "?"),
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "package_errors": package_errors,
    }


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser(description="ODL-5E: Session Store CLI")
    sub = parser.add_subparsers(dest="cmd")

    p_create = sub.add_parser("create", help="Create a new session")
    p_create.add_argument("--session-id")
    p_create.add_argument("--retrieval-store")
    p_create.add_argument("--mode-default", default="keyword_boost")

    p_list = sub.add_parser("list", help="List all sessions")
    p_list.add_argument("--limit", type=int, default=20)

    p_show = sub.add_parser("show", help="Show session details")
    p_show.add_argument("session_id")

    p_validate = sub.add_parser("validate", help="Validate a session")
    p_validate.add_argument("session_id")
    p_validate.add_argument("--retrieval-store")

    args = parser.parse_args()

    if args.cmd == "create":
        session = create_session(
            session_id=args.session_id,
            retrieval_store=args.retrieval_store,
            mode_default=args.mode_default,
        )
        print(json.dumps(session, indent=2, ensure_ascii=False))
        print(f"\n✅ Session created: {session['session_id']}")

    elif args.cmd == "list":
        sessions = sorted(SESSION_BASE.glob("*/"), key=lambda p: p.stat().st_mtime, reverse=True)
        print(f"Sessions in {SESSION_BASE}:")
        for s in sessions[:args.limit]:
            meta = s / "session_metadata.json"
            if meta.exists():
                data = json.loads(meta.read_text())
                print(f"  {data['session_id']} | turns={data['turn_count']} | status={data['status']} | created={data['created_at'][:19]}")
            else:
                print(f"  {s.name} (no metadata)")

    elif args.cmd == "show":
        session = load_session(args.session_id)
        if session is None:
            print(f"Session {args.session_id} not found")
            return 1
        print(json.dumps(session, indent=2, ensure_ascii=False))
        events = load_events(args.session_id)
        print(f"\nEvents ({len(events)}):")
        for e in events[:20]:
            print(f"  [{e['timestamp'][11:19]}] {e['type']}")

    elif args.cmd == "validate":
        rs = Path(args.retrieval_store) if args.retrieval_store else None
        result = validate_session(args.session_id, rs)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print(f"\n{'✅ VALID' if result['valid'] else '❌ INVALID'}")

    else:
        parser.print_help()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())