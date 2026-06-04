# Architecture

## Overview

`openclaw-odl-pdf-skill` is an OpenClaw skill that turns PDFs into **citation-grounded, page/bbox-traceable knowledge workflows**. It runs entirely locally, uses no vector DB, and requires no embedding model.

## Pipeline Architecture

```
                    ┌──────────────────────────────────────────┐
                    │         openclaw-odl-pdf Skill           │
                    │           (Python 3, stdlib)               │
                    └──────────────────────────────────────────┘

Input: PDF File
  │
  ▼
┌─────────────────────┐
│  parse_pdf.py       │  Parses PDF → ODL JSON (page, bbox, text)
│  (crawl4ai/native)  │  Output: JSON with per-block metadata
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│  chunk_odl_json.py  │  Splits into semantic chunks
│                     │  Output: chunks with type, headers, page info
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│  build_citations.py │  Builds citation table
│                     │  Output: citation_id → page, bbox, label
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│ build_retrieval_    │  Stores chunks + FTS5 in SQLite
│   store.py          │  Output: retrieval_store.sqlite
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│ retrieve_with_      │  Metadata-aware retrieval (no vector DB)
│ metadata_boost.py   │  Output: ranked chunk list with page/bbox
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│ synthesize_         │  Citation-grounded answer synthesis
│ grounded_answer.py  │  Output: answer.json + citations.json
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│ render_answer_      │  Renders ANSWER_REPORT.md
│   report.py         │  Output: human-readable report
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│ validate_answer_    │  Validates output completeness
│   package.py        │  Output: validation_report.json
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│ export_answer_      │  Exports all artifacts to answer package
│   package.py        │  Output: answer package dir or tar.gz
└─────────────────────┘
```

## Session Layer

```
Answer Package
  │
  ▼
┌─────────────────────┐
│  session_store.py  │  Creates session, logs events, manages turns
│                     │  Output: session_metadata.json, session_events.jsonl
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│  session_query.py  │  Adds new turn with prior context injection
│                     │  Prompt-only (NOT evidence injection)
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│  session_index.py   │  Global session index (rebuild, list, search)
│                     │  Output: session_index.json (derived, not dual-write)
└─────────────────────┘
  │
  ▼
┌─────────────────────┐
│  session_export.py  │  Export session to .tar.gz with SHA256 manifest
│                     │  Output: session_export.tar.gz + _manifest.json
└─────────────────────┘
```

## Key Design Principles

### 1. No Fake Data
Every citation, page number, and bbox comes from the actual PDF. No synthetic citations.

### 2. No Vector DB / No Embeddings
Retrieval uses FTS5 (SQLite full-text search) + Python keyword fallback. No embedding model needed.

### 3. Citation Traceability
Every answer chunk includes `citation_id`, `page_number`, and `bbox` back to the source PDF.

### 4. Fallback Preservation
When the model returns zero citations, `generate_extractive_fallback()` produces keyword-based citations with the same metadata structure.

### 5. Idempotent Rerun
Session rerun skips already-processed turns. No data corruption on re-execution.

### 6. Metadata-Only Archive
Session archiving only updates `session_metadata.json`. No files are deleted.

### 7. Session ≠ Evidence
Prior turns are injected as **conversation context** (for prompt synthesis only), NOT as evidence. Each turn's evidence comes only from the retrieval store.

## Data Directory Layout

```
outputs/odl-pdf/
├── odl5a-retrieval-store/        # Shared retrieval store
│   └── odl5a_public_pdf_store.sqlite
├── odl5d-answer-package-export/  # Per-session, per-turn answer packages
│   └── <session_id>/
│       └── <timestamp>_<query_slug>/
│           ├── answer.json
│           ├── answer.md
│           ├── ANSWER_REPORT.md
│           ├── citations.json
│           ├── evidence_chunks.json
│           ├── retrieval_trace.json
│           └── validation_report.json
├── odl5e-sessions/              # Session metadata
│   ├── session_index.json
│   └── <session_id>/
│       ├── session_metadata.json
│       └── session_events.jsonl
└── odl5g-release-hardening/     # Release artifacts (not for production use)
    └── exports/                 # Exported session tar.gz archives
```

## OpenClaw Integration

The skill uses OpenClaw's model gateway for answer synthesis. Configuration is via `~/.openclaw/openclaw.json` or environment variables. No hardcoded API keys in published scripts.

## Safety Boundaries

- **No private PDF auto-read** — requires explicit user authorization
- **No vector DB** — uses SQLite FTS5 only
- **No embedding model** — uses keyword search
- **No ClaimLens** — citation data comes from local PDF parsing
- **No git push** — local-only development
- **No file deletion on archive** — metadata-only operations
- **Cleanup is dry-run by default** — never deletes without explicit `--execute`
