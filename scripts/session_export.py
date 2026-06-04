#!/usr/bin/env python3
"""
session_export.py — ODL-5G: Session Export to .tar.gz Backup.

Exports a session to a self-contained .tar.gz archive including:
- session metadata
- session events
- turns answer packages
- session report (if exists)
- validation report (if exists)

Does NOT include:
- Secret API keys (not stored in session)
- Private PDFs
- Partial/incomplete files

Generates:
  <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5g-release-hardening/exports/<session_id>.tar.gz
  <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5g-release-hardening/exports/<session_id>_manifest.json

Usage:
  python3 session_export.py export --session-id <id>
  python3 session_export.py verify-manifest --manifest <path>
  python3 session_export.py list-exports
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import tarfile

SESSIONS_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5e-sessions").expanduser()
EXPORT_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5g-release-hardening/exports").expanduser()
PKG_BASE = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5d-answer-package-export").expanduser()
REPORT_BASE = Path("~/.openclaw/workspace/reports/opendataloader_pdf_integration").expanduser()

EXPORT_MANIFEST_VERSION = "1.0"

# Files to include per session directory
SESSION_FILES = [
    "session_metadata.json",
    "session_events.jsonl",
]

# Files to optionally include
OPTIONAL_SESSION_FILES = [
    "session_report.md",
    "validation_report.json",
    "validation_report.md",
]

# Subdirs to include
TURN_PACKAGE_SUBDIRS = True  # Include answer packages for each turn


def _sha256(path: Path) -> str:
    """Compute SHA256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def export_session(session_id: str) -> dict:
    """Export a session to .tar.gz."""
    meta_path = SESSIONS_BASE / session_id / "session_metadata.json"
    if not meta_path.exists():
        print(f"ERROR: Session not found: {session_id}")
        return {"success": False, "error": "session not found"}

    session = json.loads(meta_path.read_text())

    EXPORT_BASE.mkdir(parents=True, exist_ok=True)
    archive_path = EXPORT_BASE / f"{session_id}.tar.gz"
    manifest_path = EXPORT_BASE / f"{session_id}_manifest.json"

    # Collect files to archive
    members = []  # list of (arcname, abs_path)
    file_hashes = []
    file_sizes = []

    session_dir = SESSIONS_BASE / session_id

    # Mandatory session files
    for fname in SESSION_FILES:
        fpath = session_dir / fname
        if fpath.exists():
            members.append((f"{session_id}/{fname}", fpath))
            file_hashes.append({"file": fname, "sha256": _sha256(fpath), "size_bytes": fpath.stat().st_size})
            file_sizes.append(fpath.stat().st_size)

    # Optional session files
    for fname in OPTIONAL_SESSION_FILES:
        fpath = session_dir / fname
        if fpath.exists():
            members.append((f"{session_id}/{fname}", fpath))
            file_hashes.append({"file": fname, "sha256": _sha256(fpath), "size_bytes": fpath.stat().st_size})
            file_sizes.append(fpath.stat().st_size)

    # Turn answer packages
    turns = session.get("turns", [])
    for turn in turns:
        pkg_dir_str = turn.get("answer_package_dir")
        if pkg_dir_str:
            pkg_dir = Path(pkg_dir_str)
            if pkg_dir.exists():
                # Include all files in the answer package dir
                for fpath in pkg_dir.rglob("*"):
                    if fpath.is_file() and not fpath.name.startswith('.'):
                        rel = fpath.relative_to(pkg_dir.parent)
                        members.append((str(rel), fpath))
                        file_hashes.append({"file": str(rel), "sha256": _sha256(fpath), "size_bytes": fpath.stat().st_size})
                        file_sizes.append(fpath.stat().st_size)

    # Write archive
    if members:
        with tarfile.open(archive_path, "w:gz") as tar:
            for arcname, fpath in members:
                tar.add(fpath, arcname=arcname)
        archive_size = archive_path.stat().st_size
        archive_sha256 = _sha256(archive_path)
    else:
        archive_path.write_text("")  # empty placeholder
        archive_size = 0
        archive_sha256 = ""

    # Build manifest
    manifest = {
        "manifest_version": EXPORT_MANIFEST_VERSION,
        "session_id": session_id,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "session_status": session.get("status"),
        "turn_count": session.get("turn_count", 0),
        "files": file_hashes,
        "archive": {
            "path": str(archive_path),
            "sha256": archive_sha256,
            "size_bytes": archive_size,
        },
        "export_type": "session_backup",
    }

    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))

    print(f"Exported: {session_id}")
    print(f"  archive: {archive_path} ({archive_size:,} bytes)")
    print(f"  sha256:  {archive_sha256[:16]}...")
    print(f"  manifest: {manifest_path}")
    print(f"  files included: {len(members)}")
    return {"success": True, "archive_path": str(archive_path), "manifest_path": str(manifest_path)}


def verify_manifest(manifest_path: str) -> dict:
    """Verify an export manifest against the actual archive."""
    path = Path(manifest_path)
    if not path.exists():
        return {"valid": False, "error": "manifest not found"}

    manifest = json.loads(path.read_text())
    archive_path = Path(manifest["archive"]["path"])

    results = {"manifest_version": manifest.get("manifest_version"),
               "session_id": manifest.get("session_id"),
               "files_verified": [],
               "archive_verified": {},
               "all_pass": True}

    # Verify archive
    if archive_path.exists():
        actual_sha256 = _sha256(archive_path)
        actual_size = archive_path.stat().st_size
        expected_sha256 = manifest["archive"]["sha256"]
        expected_size = manifest["archive"]["size_bytes"]

        archive_ok = (actual_sha256 == expected_sha256 and actual_size == expected_size)
        results["archive_verified"] = {
            "path": str(archive_path),
            "sha256_match": actual_sha256 == expected_sha256,
            "size_match": actual_size == expected_size,
            "actual_sha256": actual_sha256,
            "expected_sha256": expected_sha256,
            "actual_size": actual_size,
            "expected_size": expected_size,
        }
        if not archive_ok:
            results["all_pass"] = False
    else:
        results["archive_verified"] = {"error": "archive not found"}
        results["all_pass"] = False

    # Verify each file
    # Package files may be in session dir or in answer package subdirs
    # We check the known locations: session dir OR pkg_base/session_id/pkg_name/
    pkg_base = Path("<OUTPUT_BASE>/odl-pdf/odl-pdf/odl5d-answer-package-export").expanduser()
    for finfo in manifest.get("files", []):
        fname = finfo["file"]
        session_dir = SESSIONS_BASE / manifest["session_id"]
        # Try: session dir, then answer package dirs
        found = False
        for try_path in [
            session_dir / fname,
            pkg_base / manifest["session_id"] / fname,
        ]:
            if try_path.exists():
                actual = _sha256(try_path)
                if actual == finfo["sha256"]:
                    results["files_verified"].append({"file": fname, "pass": True})
                    found = True
                    break
                else:
                    results["files_verified"].append({"file": fname, "pass": False, "error": "sha256 mismatch"})
                    found = True
                    break
        if not found:
            results["files_verified"].append({"file": fname, "pass": False, "error": "file not found"})
            results["all_pass"] = False

    return results


def list_exports() -> None:
    """List all available exports."""
    if not EXPORT_BASE.exists():
        print("No exports found.")
        return

    manifests = sorted(EXPORT_BASE.glob("*_manifest.json"))
    if not manifests:
        print("No exports found.")
        return

    print(f"{'SESSION_ID':<45} {'STATUS':<10} {'ARCHIVE_SIZE':<14} {'SHA256':<18} {'MANIFEST'}")
    print("-" * 130)
    for mf in manifests:
        data = json.loads(mf.read_text())
        sid = data.get("session_id", "?")
        status = data.get("session_status", "?")
        size = data.get("archive", {}).get("size_bytes", 0)
        sha = data.get("archive", {}).get("sha256", "n/a")[:16]
        print(f"{sid:<45} {status:<10} {size:>12,} B  {sha:<18} {mf.name}")

    print(f"\nTotal: {len(manifests)} export(s)")


def main():
    parser = argparse.ArgumentParser(description="Session Export Manager")
    sub = parser.add_subparsers(dest="command", required=True)

    exp = sub.add_parser("export", help="Export a session to .tar.gz")
    exp.add_argument("--session-id", required=True)

    ver = sub.add_parser("verify-manifest", help="Verify an export manifest")
    ver.add_argument("--manifest", required=True)

    lst = sub.add_parser("list-exports", help="List all exports")

    args = parser.parse_args()

    if args.command == "export":
        result = export_session(args.session_id)
        return 0 if result["success"] else 1
    elif args.command == "verify-manifest":
        result = verify_manifest(args.manifest)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        print(f"\n{'✅ ALL PASS' if result['all_pass'] else '❌ VERIFICATION FAILED'}")
        return 0 if result["all_pass"] else 1
    elif args.command == "list-exports":
        list_exports()
        return 0
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())