---
name: odl-pdf
description: Parse PDFs into Markdown, JSON, HTML — with batch processing, RAG chunking, citation metadata, retrieval store, grounded answer synthesis, persistent sessions, and multi-session lifecycle management. Uses local OpenDataLoader PDF toolchain.
version: 0.5.0
tags:
  - pdf
  - parsing
  - extraction
  - markdown
  - json
  - html
  - document-processing
  - opendataloader
  - batch-processing
  - rag
  - chunking
  - citations
  - retrieval-store
  - session-management
  - answer-synthesis
requires:
  - python
  - java (bundled in opendataloader-pdf JAR)
environment:
  - OPENCLAW_WORKSPACE
  - PATH (for java)
skill_type: document-processing
author: ODL Skill Wrapper (v0.5.0)
created: 2026-06-03
updated: 2026-06-04
license: MIT
github: https://github.com/openclaw/openclaw-odl-pdf-skill
---

# odl-pdf — OpenDataLoader PDF Skill v0.5.0

## What This Skill Does

Parses PDF files into **Markdown**, **JSON**, and **HTML** using the local `opendataloader-pdf` CLI (fast/local mode, no server required). Supports full RAG pipeline: chunk generation, citation building, SQLite retrieval store, grounded answer synthesis, and persistent multi-session lifecycle management.

## GitHub Open-Source Edition

This is the open-source edition of the odl-pdf skill. It is published under the MIT License.

**Repository:** https://github.com/openclaw/openclaw-odl-pdf-skill

**Note:** This project is an **OpenClaw skill wrapper**, not an official OpenDataLoader project. It wraps the OpenDataLoader PDF toolchain for use within the OpenClaw agent framework.

## When to Use

- User asks to "parse a PDF", "extract text from PDF", "convert PDF to markdown"
- Building a reading archive or document knowledge base
- Running RAG queries against PDF content with citations
- Multi-session research workflow with persistent turn history
- Exporting session results for backup or handoff

## Capability Matrix

| Capability | Phase | Status |
|------------|-------|--------|
| Single PDF parse | ODL-2 | ✅ Stable |
| Batch PDF parse | ODL-3A | ✅ Stable |
| RAG chunk generation | ODL-3A | ✅ Stable |
| Citation building with page/bbox | ODL-3A | ✅ Stable |
| SQLite retrieval store (FTS5 + Python keyword fallback) | ODL-5A | ✅ Stable |
| Grounded answer synthesis | ODL-5C | ✅ Stable |
| Answer package export | ODL-5D | ✅ Stable |
| Persistent session workflow | ODL-5E | ✅ Stable |
| Session resume with context injection | ODL-5F | ✅ Stable |
| Multi-session global index | ODL-5F | ✅ Stable |
| Cross-session keyword search | ODL-5F | ✅ Stable |
| Session archive/unarchive | ODL-5F | ✅ Stable |
| Session tagging (add/remove/list/filter) | ODL-5G | ✅ New |
| Filtered session listing (--tag/--status/--date/--query/--json) | ODL-5G | ✅ New |
| Session close/finalize terminal state | ODL-5G | ✅ New |
| Session reopen (--reopen flag) | ODL-5G | ✅ New |
| Session export to .tar.gz with sha256 manifest | ODL-5G | ✅ New |
| Orphan package detection | ODL-5G | ✅ New |
| Cleanup dry-run (no-delete mode) | ODL-5G | ✅ New |
| Release regression matrix | ODL-5G | ✅ New |

## Quick Start

```bash
# Clone this skill
git clone https://github.com/openclaw/openclaw-odl-pdf-skill.git ~/.openclaw/skills/odl-pdf

# Parse a PDF
python3 ~/.openclaw/skills/odl-pdf/scripts/parse_pdf.py \
  --input /path/to/input.pdf \
  --output ./outputs/parsed.json

# Build chunks and citations
python3 ~/.openclaw/skills/odl-pdf/scripts/chunk_odl_json.py \
  --input ./outputs/parsed.json \
  --output ./outputs/chunks.json

python3 ~/.openclaw/skills/odl-pdf/scripts/build_citations.py \
  --chunks ./outputs/chunks.json \
  --output ./outputs/citations.json

# Build retrieval store
python3 ~/.openclaw/skills/odl-pdf/scripts/build_retrieval_store.py \
  --chunks ./outputs/chunks.json \
  --citations ./outputs/citations.json \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --doc-id my-document

# Query with session
python3 ~/.openclaw/skills/odl-pdf/scripts/session_query.py \
  --session-id my-session \
  --query "What is the main contribution?" \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --output ./outputs/answer-packages/
```

See `docs/QUICKSTART.md` for the full guide.

## Common Workflows

### Single PDF Parse → Answer
```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf
INPUT_PDF=/path/to/input.pdf
OUTPUT_DIR=./outputs

python3 "$SKILL_DIR/scripts/parse_pdf.py" \
  --input "$INPUT_PDF" \
  --output "$OUTPUT_DIR/parsed.json"
```

### Batch Parse → Chunk → Citation → Store
```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf
STORE=./outputs/retrieval_store.sqlite

python3 "$SKILL_DIR/scripts/batch_parse.py" \
  --manifest ./examples/sample_batch_manifest.json \
  --retrieval-store "$STORE"

python3 "$SKILL_DIR/scripts/build_retrieval_store.py" \
  --chunks ./outputs/chunks.json \
  --citations ./outputs/citations.json \
  --retrieval-store "$STORE" \
  --doc-id my-document
```

### Query with Session
```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf
STORE=./outputs/retrieval_store.sqlite

python3 "$SKILL_DIR/scripts/session_store.py" create --session-id my-session
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id my-session \
  --query "What is the main contribution?" \
  --retrieval-store "$STORE" \
  --output ./outputs/answer-packages/
```

### Session Tag + Filter + Close + Export
```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf

python3 "$SKILL_DIR/scripts/session_tags.py" add --session-id my-session --tag research
python3 "$SKILL_DIR/scripts/session_index.py" list --tag research
python3 "$SKILL_DIR/scripts/session_close.py" close --session-id my-session
python3 "$SKILL_DIR/scripts/session_export.py" export --session-id my-session --output-dir ./exports/
```

## Commands

### Parse Commands
| Command | Description |
|---------|-------------|
| `parse_pdf.py` | Single PDF parse with markdown/json/html output |
| `batch_parse.py` | Batch PDF parse |
| `chunk_odl_json.py` | Generate RAG chunks from JSON |
| `build_citations.py` | Build citation index |

### Retrieval Commands
| Command | Description |
|---------|-------------|
| `build_retrieval_store.py` | Build SQLite retrieval store |
| `validate_retrieval_store.py` | Validate store structure |

### Session Commands
| Command | Description |
|---------|-------------|
| `session_store.py` | Session CRUD (create/load/add_turn/log_event) |
| `session_query.py` | Query with context injection |
| `repair_session.py` | Repair from orphaned packages |
| `validate_session_integrity.py` | Validate single session |
| `session_index.py` | Global session index (rebuild/list/show/update) |
| `session_resume.py` | Resume session with new query |
| `session_search.py` | Cross-session keyword search |
| `session_archive.py` | Archive/unarchive sessions |
| `session_tags.py` | Tag management (add/remove/list/filter) |
| `session_close.py` | Close/reopen terminal state |
| `session_export.py` | Export session to .tar.gz |

### Maintenance Commands
| Command | Description |
|---------|-------------|
| `detect_orphan_packages.py` | Detect orphan answer packages |
| `cleanup_dry_run.py` | Cleanup candidate dry-run (no delete) |
| `run_release_regression.py` | Run regression matrix |
| `generate_release_readiness_report.py` | Generate release readiness report |

## Safety Boundaries

| Boundary | Rule |
|----------|------|
| **No private PDF auto-read** | **Do not read private PDFs unless explicitly authorized by the user.** Always require explicit `--input` path from the user. |
| **No system Python** | Always uses the venv Python from the OpenDataLoader toolchain |
| **No new dependencies** | No pip install during operation |
| **No embedding models** | Chunks are text-only, keyword scoring fallback |
| **No vector DB** | SQLite only, no external vector database |
| **Sensitive path block** | Refuses paths containing `/.ssh/`, `/.gnupg/`, `/Browser/`, `/Token/`, `/Credentials/` |
| **No file deletion on close/archive** | Only metadata changes |
| **Cleanup is dry-run only** | `no_delete_performed=true` always |
| **No git push** | Does not commit or push |
| **No OpenClaw config change** | Does not modify openclaw.json or gateway config |
| **Prior turns NOT evidence** | Context injected as prompt, never as retrieval evidence |

## Known Limitations

| Limitation | Note |
|-----------|------|
| No OCR | Stream-only extraction — scanned PDFs require OCR preprocessing |
| No hybrid/OCR/server | Fast/local mode only |
| FTS5 unavailable | Python keyword scoring fallback used automatically |
| Session export excludes retrieval_store.db | Too large, excluded by design |
| No bidirectional session/store sync | Manual rebuild required after changes |
| Cleanup is dry-run only | Actual deletion requires manual operation |

## Release Status

**Version:** 0.5.0 (Major Release)  
**Status:** Stable Observation / Bugfix-Only Freeze  
**ODL Phase:** ODL-5H  
**Date:** 2026-06-04

### Regression Status
All required stages PASS. Two stages SKIPPED (by design — ODL-2 would need PDF reparse, ODL-5A requires optional retrieval store).

### What's New in 0.5.0
- Session tagging (add/remove/list/filter)
- Filtered session listing with multiple filter dimensions
- Session close/finalize terminal state
- Session reopen capability
- Session export to .tar.gz with sha256 manifest
- Orphan package detection
- Cleanup dry-run (no-delete mode)
- Full release regression matrix
- Comprehensive documentation suite

## Documentation

| File | Description |
|------|-------------|
| `docs/ARCHITECTURE.md` | System architecture and data flow |
| `docs/QUICKSTART.md` | 5-step quick start guide |
| `docs/CLI_REFERENCE.md` | All scripts and arguments |
| `docs/ANSWER_PACKAGE_SCHEMA.md` | Output format specifications |
| `docs/SESSION_WORKFLOW.md` | Session lifecycle guide |
| `docs/SAFETY_BOUNDARIES.md` | What this skill will NOT do |
| `docs/LIMITATIONS.md` | Known limitations and edge cases |
| `docs/RELEASE_CHECKLIST.md` | Pre/post-release checklist |
| `docs/TROUBLESHOOTING.md` | Common issues and solutions |
| `examples/session_usage.md` | Session workflow examples |
| `examples/public_pdf_sources.md` | Public test PDF URLs |

## References

- OpenDataLoader PDF: https://github.com/opendataloader/opendataloader-pdf
- OpenClaw: https://github.com/openclaw/openclaw
