#!/usr/bin/env python3
"""
detect_orphan_packages.py — ODL-5G: Detect Orphan Answer Packages.

Checks:
1. Answer packages that don't belong to any session
2. Sessions that reference non-existent packages
3. Packages missing required files (answer.json, citations.json, validation_report.json)

Reports to:
  <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5g-release-hardening/orphan_packages_report.json
  <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5g-release-hardening/ORPHAN_PACKAGES_REPORT.md

Does NOT delete anything.

Usage:
  python3 detect_orphan_packages.py
  python3 detect_orphan_packages.py --verbose
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SESSIONS_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions").expanduser()
PKG_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5d-answer-package-export").expanduser()
OUTPUT_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5g-release-hardening").expanduser()

REQUIRED_PKG_FILES = [
    "answer.json",
    "citations.json",
    "validation_report.json",
]

REQUIRED_OPTIONAL_FILES = [
    "answer_report.md",
    "retrieval_debug.json",
    "rerank_debug.json",
]


def get_all_sessions() -> dict:
    """Load all sessions."""
    idx_path = SESSIONS_BASE / "session_index.json"
    if idx_path.exists():
        return json.loads(idx_path.read_text()).get("sessions", {})
    return {}


def get_session_packages(session_id: str) -> set:
    """Get all package directories referenced by a session."""
    meta_path = SESSIONS_BASE / session_id / "session_metadata.json"
    if not meta_path.exists():
        return set()
    session = json.loads(meta_path.read_text())
    packages = set()
    for turn in session.get("turns", []):
        pkg = turn.get("answer_package_dir")
        if pkg:
            packages.add(Path(pkg).name)  # Store just the dir name
    return packages


def get_all_defined_packages() -> set:
    """Get all package directories that exist under PKG_BASE."""
    if not PKG_BASE.exists():
        return set()
    all_pkgs = set()
    for sess_dir in PKG_BASE.iterdir():
        if sess_dir.is_dir():
            for pkg_dir in sess_dir.iterdir():
                if pkg_dir.is_dir() and not pkg_dir.name.startswith('.'):
                    all_pkgs.add(f"{sess_dir.name}/{pkg_dir.name}")
    return all_pkgs


def check_package_integrity(pkg_rel_path: Path) -> dict:
    """Check a single package for missing required files."""
    pkg_dir = PKG_BASE / pkg_rel_path
    issues = []
    for fname in REQUIRED_PKG_FILES:
        if not (pkg_dir / fname).exists():
            issues.append(f"missing_required:{fname}")
    for fname in REQUIRED_OPTIONAL_FILES:
        if not (pkg_dir / fname).exists():
            issues.append(f"missing_optional:{fname}")
    return {"issues": issues, "missing_required_count": len([i for i in issues if i.startswith("missing_required")])}

def detect_orphans() -> dict:
    """Run orphan detection."""
    index = get_all_sessions()
    all_pkgs = get_all_defined_packages()
    referenced_pkgs = set()

    # Collect all referenced packages from all sessions
    for session_id in index:
        for pkg in get_session_packages(session_id):
            referenced_pkgs.add(f"{session_id}/{pkg}")

    # Find orphans: packages that exist but aren't referenced
    orphan_pkgs = all_pkgs - referenced_pkgs

    # Find missing references: sessions that point to non-existent packages
    missing_refs = []
    for session_id in index:
        for pkg in get_session_packages(session_id):
            pkg_path = f"{session_id}/{pkg}"
            if pkg_path not in all_pkgs and pkg_path not in referenced_pkgs:
                # Check if it's in a different session dir
                pass  # Already covered by orphan detection

    # Check orphan packages for integrity
    orphan_details = []
    for pkg_rel in sorted(orphan_pkgs):
        parts = pkg_rel.split("/")
        if len(parts) >= 2:
            sess_id, pkg_name = parts[0], parts[1]
            pkg_dir = PKG_BASE / sess_id / pkg_name
        else:
            pkg_dir = PKG_BASE / pkg_rel
        integrity = check_package_integrity(Path(pkg_rel))
        orphan_details.append({
            "package_path": pkg_rel,
            "exists": pkg_dir.exists(),
            "issues": integrity["issues"],
            "missing_required_count": integrity["missing_required_count"],
        })

    # Check sessions with missing packages
    session_ref_issues = []
    for sid, entry in index.items():
        meta_path = SESSIONS_BASE / sid / "session_metadata.json"
        if not meta_path.exists():
            continue
        session = json.loads(meta_path.read_text())
        for turn in session.get("turns", []):
            pkg_dir_str = turn.get("answer_package_dir")
            if pkg_dir_str:
                pkg_dir = Path(pkg_dir_str)
                if not pkg_dir.exists():
                    session_ref_issues.append({
                        "session_id": sid,
                        "turn": turn.get("turn"),
                        "missing_package": str(pkg_dir),
                    })

    # All packages with integrity issues
    all_pkg_integrity_issues = []
    for pkg_rel in sorted(all_pkgs):
        integrity = check_package_integrity(Path(pkg_rel))
        if integrity["issues"]:
            all_pkg_integrity_issues.append({
                "package_path": pkg_rel,
                "issues": integrity["issues"],
            })

    total_orphans = len(orphan_pkgs)
    total_ref_issues = len(session_ref_issues)
    total_integrity_issues = len(all_pkg_integrity_issues)

    return {
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "sessions_indexed": len(index),
        "total_packages_found": len(all_pkgs),
        "orphan_packages": [o["package_path"] for o in orphan_details],
        "orphan_package_details": orphan_details,
        "session_missing_references": session_ref_issues,
        "package_integrity_issues": all_pkg_integrity_issues,
        "summary": {
            "orphan_count": total_orphans,
            "session_ref_issues_count": total_ref_issues,
            "integrity_issues_count": total_integrity_issues,
        },
    }


def write_reports(result: dict) -> None:
    """Write JSON and Markdown reports."""
    OUTPUT_BASE.mkdir(parents=True, exist_ok=True)

    json_path = OUTPUT_BASE / "orphan_packages_report.json"
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False))

    # Markdown report
    md_lines = [
        "# Orphan Package Detection Report",
        "",
        f"**Scanned:** {result['scanned_at']}",
        f"**Sessions indexed:** {result['sessions_indexed']}",
        f"**Total packages found:** {result['total_packages_found']}",
        "",
        "## Summary",
        "",
        f"- Orphan packages: **{result['summary']['orphan_count']}**",
        f"- Sessions with missing package refs: **{result['summary']['session_ref_issues_count']}**",
        f"- Packages with integrity issues: **{result['summary']['integrity_issues_count']}**",
        "",
    ]

    if result["orphan_packages"]:
        md_lines.append("## Orphan Packages")
        md_lines.append("")
        for detail in result["orphan_package_details"]:
            md_lines.append(f"- `{detail['package_path']}` — issues: {detail['issues'] or 'none'}")
        md_lines.append("")
    else:
        md_lines.append("## Orphan Packages")
        md_lines.append("*None found.*")
        md_lines.append("")

    if result["session_missing_references"]:
        md_lines.append("## Sessions with Missing Package References")
        md_lines.append("")
        for issue in result["session_missing_references"]:
            md_lines.append(f"- Session `{issue['session_id']}` turn {issue['turn']}: missing `{issue['missing_package']}`")
        md_lines.append("")
    else:
        md_lines.append("## Sessions with Missing Package References")
        md_lines.append("*None found.*")
        md_lines.append("")

    if result["package_integrity_issues"]:
        md_lines.append("## Packages with Integrity Issues")
        md_lines.append("")
        for issue in result["package_integrity_issues"]:
            md_lines.append(f"- `{issue['package_path']}`: {issue['issues']}")
        md_lines.append("")
    else:
        md_lines.append("## Packages with Integrity Issues")
        md_lines.append("*None found.*")
        md_lines.append("")

    md_lines.append("---")
    md_lines.append("*This report was generated by detect_orphan_packages.py (ODL-5G). No files were deleted.*")

    md_path = OUTPUT_BASE / "ORPHAN_PACKAGES_REPORT.md"
    md_path.write_text("\n".join(md_lines))

    print(f"Reports written:")
    print(f"  JSON: {json_path}")
    print(f"  MD:   {md_path}")


def main():
    parser = argparse.ArgumentParser(description="Detect Orphan Answer Packages")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    result = detect_orphans()

    print(f"\nOrphan Detection Results:")
    print(f"  Sessions indexed:   {result['sessions_indexed']}")
    print(f"  Total packages:    {result['total_packages_found']}")
    print(f"  Orphan packages:    {result['summary']['orphan_count']}")
    print(f"  Missing refs:       {result['summary']['session_ref_issues_count']}")
    print(f"  Integrity issues:   {result['summary']['integrity_issues_count']}")

    if args.verbose:
        print(f"\nOrphan packages: {result['orphan_packages']}")
        print(f"Session ref issues: {result['session_missing_references']}")

    write_reports(result)

    if result['summary']['orphan_count'] > 0:
        print("\n⚠️  Orphan packages detected — review ORPHAN_PACKAGES_REPORT.md")
        return 0  # Not an error, just reporting

    return 0


if __name__ == "__main__":
    sys.exit(main())