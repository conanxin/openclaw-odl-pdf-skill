#!/usr/bin/env python3
"""
cleanup_dry_run.py — ODL-5G: Cleanup Dry Run.

Identifies candidate items for cleanup WITHOUT actually deleting anything:
1. Incomplete temp directories (no answer.json after N minutes)
2. Duplicate/failed package dirs
3. Orphan validation logs

Output:
  <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5g-release-hardening/cleanup_plan.json
  <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5g-release-hardening/CLEANUP_DRY_RUN.md

Safety flag: no_delete_performed=true always.

Usage:
  python3 cleanup_dry_run.py
  python3 cleanup_dry_run.py --verbose
"""
import argparse
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

SESSIONS_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions").expanduser()
PKG_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5d-answer-package-export").expanduser()
OUTPUT_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5g-release-hardening").expanduser()

# Stale threshold: packages older than this without answer.json are candidates
STALE_THRESHOLD_MINUTES = 30


def find_incomplete_temp_dirs() -> list:
    """Find package dirs that look like failed/incomplete temp dirs."""
    candidates = []
    if not PKG_BASE.exists():
        return candidates

    cutoff = datetime.now(timezone.utc) - timedelta(minutes=STALE_THRESHOLD_MINUTES)

    for sess_dir in PKG_BASE.iterdir():
        if not sess_dir.is_dir():
            continue
        for pkg_dir in sess_dir.iterdir():
            if not pkg_dir.is_dir() or pkg_dir.name.startswith('.'):
                continue
            # Check if it has answer.json
            if not (pkg_dir / "answer.json").exists():
                mtime = datetime.fromtimestamp(pkg_dir.stat().st_mtime, tz=timezone.utc)
                if mtime < cutoff:
                    candidates.append({
                        "type": "incomplete_temp_dir",
                        "path": str(pkg_dir.relative_to(PKG_BASE.parent.parent.parent)),
                        "session_dir": sess_dir.name,
                        "package_dir": pkg_dir.name,
                        "mtime": mtime.isoformat(),
                        "reason": f"No answer.json after {STALE_THRESHOLD_MINUTES}min, mtime={mtime.isoformat()}",
                    })
    return candidates


def find_duplicate_failed_packages() -> list:
    """Find packages that failed (have validation_report.json with error)."""
    candidates = []
    if not PKG_BASE.exists():
        return candidates

    for sess_dir in PKG_BASE.iterdir():
        if not sess_dir.is_dir():
            continue
        for pkg_dir in sess_dir.iterdir():
            if not pkg_dir.is_dir() or pkg_dir.name.startswith('.'):
                continue
            val_path = pkg_dir / "validation_report.json"
            if val_path.exists():
                try:
                    val = json.loads(val_path.read_text())
                    # Look for error indicators
                    if val.get("all_pass") is False or val.get("status") == "error":
                        candidates.append({
                            "type": "duplicate_failed_package",
                            "path": str(pkg_dir.relative_to(PKG_BASE.parent.parent.parent)),
                            "session_dir": sess_dir.name,
                            "package_dir": pkg_dir.name,
                            "reason": f"validation failed: {val.get('errors', ['unknown'])[0] if val.get('errors') else 'no answer'}",
                            "validation_summary": val.get("summary", {}),
                        })
                except Exception:
                    pass
    return candidates


def find_orphan_validation_logs() -> list:
    """Find validation_report.json files not referenced by any session."""
    candidates = []
    index_path = SESSIONS_BASE / "session_index.json"
    if not index_path.exists():
        return candidates

    index = json.loads(index_path.read_text())
    referenced_pkgs = set()

    for sid, entry in index.get("sessions", {}).items():
        meta_path = SESSIONS_BASE / sid / "session_metadata.json"
        if not meta_path.exists():
            continue
        session = json.loads(meta_path.read_text())
        for turn in session.get("turns", []):
            pkg = turn.get("answer_package_dir")
            if pkg:
                referenced_pkgs.add(Path(pkg).name)

    # Also collect directly referenced
    for sess_dir in PKG_BASE.iterdir():
        if not sess_dir.is_dir():
            continue
        for pkg_dir in sess_dir.iterdir():
            if not pkg_dir.is_dir():
                continue
            val_path = pkg_dir / "validation_report.json"
            if val_path.exists():
                # If package not in any session, mark as orphan
                pkg_key = f"{sess_dir.name}/{pkg_dir.name}"
                if pkg_key not in referenced_pkgs:
                    # Check if there's any session referencing it
                    found = False
                    for sid in index.get("sessions", {}):
                        meta_path = SESSIONS_BASE / sid / "session_metadata.json"
                        if meta_path.exists():
                            session = json.loads(meta_path.read_text())
                            for turn in session.get("turns", []):
                                if turn.get("answer_package_dir"):
                                    ref_path = Path(turn["answer_package_dir"])
                                    if ref_path.name == pkg_dir.name:
                                        found = True
                                        break
                    if not found:
                        candidates.append({
                            "type": "orphan_validation_log",
                            "path": str(pkg_dir.relative_to(PKG_BASE.parent.parent.parent)),
                            "session_dir": sess_dir.name,
                            "package_dir": pkg_dir.name,
                            "reason": "validation_report.json exists but package not referenced in any session",
                        })
    return candidates


def main():
    parser = argparse.ArgumentParser(description="Cleanup Dry Run")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    incomplete = find_incomplete_temp_dirs()
    duplicates = find_duplicate_failed_packages()
    orphan_logs = find_orphan_validation_logs()

    all_candidates = incomplete + duplicates + orphan_logs

    result = {
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "no_delete_performed": True,
        "stale_threshold_minutes": STALE_THRESHOLD_MINUTES,
        "candidates": all_candidates,
        "summary": {
            "incomplete_temp_dirs": len(incomplete),
            "duplicate_failed_packages": len(duplicates),
            "orphan_validation_logs": len(orphan_logs),
            "total_candidates": len(all_candidates),
        },
    }

    print(f"\nCleanup Dry Run Results:")
    print(f"  no_delete_performed: {result['no_delete_performed']}")
    print(f"  Incomplete temp dirs:  {result['summary']['incomplete_temp_dirs']}")
    print(f"  Duplicate/failed pkgs: {result['summary']['duplicate_failed_packages']}")
    print(f"  Orphan validation logs: {result['summary']['orphan_validation_logs']}")
    print(f"  Total candidates:       {result['summary']['total_candidates']}")

    if args.verbose:
        for c in all_candidates:
            print(f"  [{c['type']}] {c['path']} — {c['reason']}")

    OUTPUT_BASE.mkdir(parents=True, exist_ok=True)

    json_path = OUTPUT_BASE / "cleanup_plan.json"
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False))

    md_lines = [
        "# Cleanup Dry Run Report",
        "",
        f"**Scanned:** {result['scanned_at']}",
        f"**no_delete_performed:** `{result['no_delete_performed']}`",
        f"**Stale threshold:** {result['stale_threshold_minutes']} minutes",
        "",
        "## Summary",
        "",
        f"- Incomplete temp dirs: **{result['summary']['incomplete_temp_dirs']}**",
        f"- Duplicate/failed packages: **{result['summary']['duplicate_failed_packages']}**",
        f"- Orphan validation logs: **{result['summary']['orphan_validation_logs']}**",
        f"- **Total candidates: {result['summary']['total_candidates']}**",
        "",
        "## Candidates (NOT deleted — dry run only)",
        "",
    ]

    for c in all_candidates:
        md_lines.append(f"- `[{c['type']}]` {c['path']}")
        md_lines.append(f"  - reason: {c['reason']}")

    md_lines.append("")
    md_lines.append("---")
    md_lines.append("*This is a dry run. No files were deleted.*")

    md_path = OUTPUT_BASE / "CLEANUP_DRY_RUN.md"
    md_path.write_text("\n".join(md_lines))

    print(f"\nReports written:")
    print(f"  JSON: {json_path}")
    print(f"  MD:   {md_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())