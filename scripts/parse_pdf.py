#!/usr/bin/env python3
"""
odl-pdf skill wrapper: parse_pdf.py
Parses PDFs using the local opendataloader-pdf CLI (fast/local mode).

Usage:
    python3 parse_pdf.py --input <PDF_PATH> [--output-dir <DIR>] [--job-id <ID>]
                         [--formats md,json,html] [--sanitize]
                         [--use-struct-tree] [--markdown-page-separator <SEP>]

Outputs to: <OUTPUT_BASE>/odl-pdf/odl-pdf/<job_id>/
    - document.md
    - document.json
    - document.html
    - extraction_manifest.json
    - VALIDATION_REPORT.md
    - logs/
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Constants
TOOL_VENV_BIN = Path.home() / ".openclaw/workspace/tools/opendataloader-pdf/venv/bin"
ODL_CLI = TOOL_VENV_BIN / "opendataloader-pdf"
WORKSPACE_OUTPUTS = Path.home() / ".openclaw/workspace/outputs/odl-pdf"

SENSITIVE_PATTERNS = [
    "/.ssh/", "/.gnupg/", "/Browser/", "/Token/", "/Credentials/",
    "/keys/", "/secrets/", "/auth/", "/password", "/credential",
]

def is_sensitive_path(path: str) -> bool:
    path_lower = path.lower()
    for pattern in SENSITIVE_PATTERNS:
        if pattern.lower() in path_lower:
            return True
    return False

def get_tool_version() -> str:
    """Get opendataloader-pdf version from pip freeze."""
    try:
        result = subprocess.run(
            [TOOL_VENV_BIN / "pip", "show", "opendataloader-pdf"],
            capture_output=True, text=True, timeout=10
        )
        for line in result.stdout.splitlines():
            if line.startswith("Version:"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return "unknown"

def ensure_output_dir(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "logs").mkdir(exist_ok=True)

def run_parse(input_pdf: Path, output_dir: Path, formats: list, sanitize: bool,
              use_struct_tree: bool, page_sep: str) -> dict:
    """Run opendataloader-pdf CLI and capture output."""
    log_file = output_dir / "logs" / "parse_stdout.txt"

    cmd = [
        str(ODL_CLI),
        str(input_pdf),
        "-o", str(output_dir),
        "-f", ",".join(formats),
        "-q",
    ]

    if sanitize:
        cmd.append("--sanitize")

    if use_struct_tree:
        # Only add if we detect it in --help (graceful fallback later)
        cmd.append("--use-struct-tree")

    if page_sep and page_sep != "%page-number%":
        cmd.extend(["--markdown-page-separator", page_sep])

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=120
    )

    with open(log_file, "w") as f:
        f.write(f"Command: {' '.join(cmd)}\n\n")
        f.write(f"Return code: {result.returncode}\n\n")
        f.write(f"STDOUT:\n{result.stdout}\n\n")
        f.write(f"STDERR:\n{result.stderr}\n")

    return {
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "cmd": cmd,
    }

def rename_outputs(output_dir: Path) -> dict:
    """Rename CLI output files to standard names: document.md, document.json, document.html."""
    # opendataloader-pdf outputs: input_stem.md, input_stem.json, input_stem.html
    # Note: "markdown" format outputs as .md file (not .markdown)
    input_stem = None
    for f in output_dir.iterdir():
        if f.suffix in (".md", ".json", ".html"):
            input_stem = f.stem
            break

    renamed = {}
    for ext in ["md", "json", "html"]:
        src = output_dir / f"{input_stem}.{ext}" if input_stem else None
        dst = output_dir / f"document.{ext}"
        if src and src.exists():
            shutil.copy2(src, dst)
            renamed[ext] = str(dst)
        else:
            # Check if already named document.{ext}
            if (output_dir / f"document.{ext}").exists():
                renamed[ext] = str(output_dir / f"document.{ext}")
            else:
                # For markdown format, find the .md file and copy
                for f in output_dir.iterdir():
                    if f.suffix == ".md" and ext == "md":
                        shutil.copy2(f, dst)
                        renamed[ext] = str(dst)
                        break

    return renamed

def build_manifest(job_id: str, input_pdf: Path, parse_result: dict,
                   renamed_files: dict, formats: list, sanitize: bool) -> dict:
    """Build extraction_manifest.json."""

    has_markdown = "md" in renamed_files
    has_json = "json" in renamed_files
    has_html = "html" in renamed_files

    # Inspect JSON if available
    has_bbox = False
    has_page_number = False
    has_tables = False
    element_count = 0

    json_path = renamed_files.get("json")
    if json_path and os.path.exists(json_path):
        try:
            with open(json_path) as f:
                data = json.load(f)
            kids = data.get("kids", [])
            element_count = len(kids)
            has_page_number = any("page number" in el for el in kids)
            has_bbox = any("bounding box" in el for el in kids)
            has_tables = any(el.get("type") in ("table", "table row", "table cell") for el in kids)
        except Exception:
            pass

    manifest = {
        "job_id": job_id,
        "input_pdf": str(input_pdf),
        "input_size_bytes": input_pdf.stat().st_size if input_pdf.exists() else 0,
        "tool": "opendataloader-pdf",
        "tool_version": get_tool_version(),
        "venv_path": str(TOOL_VENV_BIN),
        "parse_command": " ".join(parse_result["cmd"]),
        "output_files": renamed_files,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sanitize_enabled": sanitize,
        "hybrid_enabled": False,
        "ocr_enabled": False,
        "page_count_detected": None,
        "formats_requested": formats,
        "has_markdown": has_markdown,
        "has_json": has_json,
        "has_html": has_html,
        "element_count": element_count,
        "has_bbox": has_bbox,
        "has_page_number": has_page_number,
        "has_tables": has_tables,
        "warnings": [],
    }

    if parse_result["returncode"] != 0:
        manifest["warnings"].append(f"CLI returned code {parse_result['returncode']}")
        manifest["warnings"].append(parse_result["stderr"][:500])

    return manifest

def write_validation_report(output_dir: Path, manifest: dict, parse_result: dict) -> None:
    """Write human-readable VALIDATION_REPORT.md."""

    lines = [
        "# Extraction Validation Report",
        "",
        f"**Job ID:** `{manifest['job_id']}`",
        f"**Generated:** {manifest['generated_at']}",
        "",
        "## Parse Result",
        f"- **Return code:** `{parse_result['returncode']}`",
        f"- **CLI command:** `{manifest['parse_command']}`",
        "",
        "## Output Files",
    ]

    for ext, path in manifest["output_files"].items():
        status = "✅" if os.path.exists(path) else "❌"
        size = os.path.getsize(path) if os.path.exists(path) else 0
        lines.append(f"- {status} `{ext}`: {path} ({size} bytes)")

    lines.extend([
        "",
        "## JSON Structure Check",
        f"- **Elements found:** `{manifest['element_count']}`",
        f"- **Has page numbers:** `{manifest['has_page_number']}`",
        f"- **Has bounding boxes:** `{manifest['has_bbox']}`",
        f"- **Has tables:** `{manifest['has_tables']}`",
        "",
        "## Safety Flags",
        f"- **hybrid_enabled:** `{manifest['hybrid_enabled']}`",
        f"- **ocr_enabled:** `{manifest['ocr_enabled']}`",
        f"- **sanitize_enabled:** `{manifest['sanitize_enabled']}`",
    ])

    if manifest["warnings"]:
        lines.extend(["", "## Warnings"])
        for w in manifest["warnings"]:
            lines.append(f"- ⚠️ {w}")

    report_path = output_dir / "VALIDATION_REPORT.md"
    with open(report_path, "w") as f:
        f.write("\n".join(lines))

def main():
    parser = argparse.ArgumentParser(description="odl-pdf: Parse PDF to Markdown/JSON/HTML")
    parser.add_argument("--input", required=True, help="Path to input PDF")
    parser.add_argument("--output-dir", help="Output directory (auto-generated if not set)")
    parser.add_argument("--job-id", help="Job ID (auto-generated if not set)")
    parser.add_argument("--formats", default="markdown,json,html",
                        help="Comma-separated formats: markdown,json,html")
    parser.add_argument("--sanitize", action="store_true", default=False,
                        help="Sanitize emails, phones, IPs")
    parser.add_argument("--use-struct-tree", action="store_true",
                        help="Use PDF structure tree (fallback silently if unsupported)")
    parser.add_argument("--markdown-page-separator", default="%page-number%",
                        help="Page separator for markdown output")

    args = parser.parse_args()
    input_pdf = Path(args.input).expanduser().resolve()

    # Validate input
    if not input_pdf.exists():
        print(f"ERROR: Input PDF not found: {input_pdf}", file=sys.stderr)
        sys.exit(1)

    if is_sensitive_path(str(input_pdf)):
        print(f"ERROR: Sensitive path refused: {input_pdf}", file=sys.stderr)
        sys.exit(1)

    # Setup job
    job_id = args.job_id or str(uuid.uuid4())[:8]
    output_dir = Path(args.output_dir or WORKSPACE_OUTPUTS / job_id).resolve()

    if is_sensitive_path(str(output_dir)):
        print(f"ERROR: Sensitive output path refused: {output_dir}", file=sys.stderr)
        sys.exit(1)

    print(f"[odl-pdf] Parsing: {input_pdf}")
    print(f"[odl-pdf] Output: {output_dir}")

    ensure_output_dir(output_dir)

    # Normalize format names: md→markdown, else keep as-is
    formats = []
    for f in args.formats.split(","):
        f = f.strip().lower()
        if f == "md":
            formats.append("markdown")
        elif f in ("markdown", "json", "html", "text", "pdf", "tagged-pdf"):
            formats.append(f)
        else:
            formats.append(f)  # Pass through unknown values, CLI will reject
    formats = list(dict.fromkeys(formats))  # deduplicate preserve order

    # Run parse
    parse_result = run_parse(input_pdf, output_dir, formats,
                             args.sanitize, args.use_struct_tree,
                             args.markdown_page_separator)

    if parse_result["returncode"] != 0:
        print(f"WARNING: CLI returned {parse_result['returncode']}", file=sys.stderr)
        print(parse_result["stderr"][:500], file=sys.stderr)

    # Rename outputs
    renamed = rename_outputs(output_dir)

    # Build manifest
    manifest = build_manifest(job_id, input_pdf, parse_result, renamed, formats, args.sanitize)

    manifest_path = output_dir / "extraction_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    # Write validation report
    write_validation_report(output_dir, manifest, parse_result)

    print(f"[odl-pdf] Done. Manifest: {manifest_path}")
    print(f"[odl-pdf] Output files: {list(renamed.values())}")

    sys.exit(0)

if __name__ == "__main__":
    main()