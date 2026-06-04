# openclaw-odl-pdf-skill

**A local OpenClaw skill for turning PDFs into citation-grounded, page/bbox-traceable knowledge workflows.**

Parse PDFs → extract chunks with citations → retrieve → synthesize answers → export answer packages. No vector DB. No embedding model. No private PDF auto-read.

---

## 中文说明

**简体中文用户请阅读：** [README.zh-CN.md](./README.zh-CN.md)

本项目是一个面向 OpenClaw 的本地 PDF ingestion / citation-grounded QA skill，可将 PDF 解析为 Markdown/JSON/HTML，生成 chunk 与 citation metadata，并支持带页码和 bbox 回链的问答。

---

## What This Is

`openclaw-odl-pdf-skill` is an OpenClaw agent skill that runs entirely locally. It parses PDFs using the OpenDataLoader PDF toolchain, builds citation-grounded answer packages, and manages persistent multi-turn research sessions.

**One-line pitch:** PDF parsing with page/bbox-traceable citations and zero infrastructure overhead.

**What problem it solves:** Research workflows that need to extract knowledge from PDFs with verifiable citations — every answer chunk links back to a specific page and bounding box in the source PDF. No black-box RAG. No vector database. No embedding model downloads.

---

## Features

| Feature | Description |
|---------|-------------|
| **PDF Parsing** | Parse PDFs to ODL JSON with page, bbox, text, element type |
| **Batch Processing** | Process multiple PDFs from a manifest |
| **Chunk Generation** | Semantic chunk splitting with type/header tracking |
| **Citation Building** | Citation tables with page number and bbox per citation |
| **Retrieval Store** | SQLite FTS5 + Python keyword fallback (no vector DB) |
| **Metadata-Aware Retrieval** | Element-type boosting (tables score higher) |
| **Grounded Answer Synthesis** | Citation-grounded answers with extractive fallback |
| **Answer Package** | Structured output: answer.json + citations.json + report |
| **Persistent Sessions** | Multi-turn conversations with context injection |
| **Session Index** | Global index with tag/status/date/query filters |
| **Session Export** | Export sessions to `.tar.gz` with SHA256 manifest |
| **Safety Boundaries** | No private PDF auto-read, no file deletion on archive |
| **Release Regression** | Full ODL phase regression matrix |
| **No Dependencies** | Python stdlib only at runtime |

---

## Architecture

```
PDF Input
  │
  ▼
┌──────────────────┐
│  parse_pdf.py    │  → ODL JSON (page, bbox, text, element_type)
└──────────────────┘
  │
  ▼
┌──────────────────┐
│ chunk_odl_json.py │  → Semantic chunks
└──────────────────┘
  │
  ▼
┌──────────────────┐
│ build_citations.py│  → Citation table (id → page, bbox, label)
└──────────────────┘
  │
  ▼
┌──────────────────┐
│build_retrieval_   │  → SQLite FTS5 + Python keyword fallback
│  store.py         │
└──────────────────┘
  │
  ▼
┌──────────────────────────┐
│retrieve_with_metadata_  │  → Ranked chunks with page/bbox
│  boost.py                │
└──────────────────────────┘
  │
  ▼
┌──────────────────────────┐
│synthesize_grounded_      │  → Citation-grounded answer
│  answer.py               │
└──────────────────────────┘
  │
  ▼
┌──────────────────────┐
│ export_answer_      │  → Answer package (answer.json +
│   package.py        │    citations.json + report)
└──────────────────────┘
  │
  ▼
┌──────────────────────┐
│  session_store.py   │  → Persistent session metadata
└──────────────────────┘
```

**Session layer** adds multi-turn context injection and global session index — see `docs/SESSION_WORKFLOW.md`.

---

## Requirements

- **Python:** 3.10+
- **Java:** Required by OpenDataLoader PDF JAR (bundled in the venv)
- **OpenClaw:** Required for answer synthesis (model gateway)
- **No:** vector DB, embedding model, pip dependencies at runtime

---

## Installation

### Option 1: Via OpenClaw Skills

```bash
# If OpenClaw's skill installer is available
openclaw skills install odl-pdf
```

### Option 2: Manual Clone

```bash
# Clone into OpenClaw skills directory
git clone https://github.com/openclaw/openclaw-odl-pdf-skill.git \
  ~/.openclaw/skills/odl-pdf

# Verify installation
python3 ~/.openclaw/skills/odl-pdf/scripts/parse_pdf.py --help
```

### Option 3: Standalone (without OpenClaw model synthesis)

```bash
git clone https://github.com/openclaw/openclaw-odl-pdf-skill.git /path/to/odl-pdf
cd /path/to/odl-pdf

# PDF parsing and chunking only (no answer synthesis)
python3 scripts/parse_pdf.py --input /path/to/input.pdf --output ./outputs/parsed.json
python3 scripts/chunk_odl_json.py --input ./outputs/parsed.json --output ./outputs/chunks.json
python3 scripts/build_citations.py --chunks ./outputs/chunks.json --output ./outputs/citations.json
python3 scripts/build_retrieval_store.py --chunks ./outputs/chunks.json --citations ./outputs/citations.json \
  --retrieval-store ./outputs/retrieval_store.sqlite --doc-id my-document
```

> **Note:** Answer synthesis requires an OpenClaw-configured model gateway. All other components run standalone.

---

## Quick Start

### 1. Parse a PDF

```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf
INPUT_PDF=/path/to/input.pdf
OUTPUT_DIR=./outputs

python3 "$SKILL_DIR/scripts/parse_pdf.py" \
  --input "$INPUT_PDF" \
  --output "$OUTPUT_DIR/$(basename "$INPUT_PDF").json"
```

**Output:** `output.json` — array of page blocks with text, page number, bbox, element type.

### 2. Chunk and Build Citations

```bash
ODL_JSON=$OUTPUT_DIR/$(basename "$INPUT_PDF").json

python3 "$SKILL_DIR/scripts/chunk_odl_json.py" \
  --input "$ODL_JSON" \
  --output "$OUTPUT_DIR/chunks.json"

python3 "$SKILL_DIR/scripts/build_citations.py" \
  --chunks "$OUTPUT_DIR/chunks.json" \
  --output "$OUTPUT_DIR/citations.json"
```

**Output:** `chunks.json` + `citations.json`

### 3. Build Retrieval Store

```bash
RETRIEVAL_STORE=$OUTPUT_DIR/retrieval_store.sqlite

python3 "$SKILL_DIR/scripts/build_retrieval_store.py" \
  --chunks "$OUTPUT_DIR/chunks.json" \
  --citations "$OUTPUT_DIR/citations.json" \
  --retrieval-store "$RETRIEVAL_STORE" \
  --doc-id "$(basename "$INPUT_PDF" .pdf)"
```

**Output:** `retrieval_store.sqlite` (FTS5 full-text search)

### 4. Ask Questions with Session

```bash
SESSION_ID=my-session-001
QUERY="What is the main contribution of this paper?"

python3 "$SKILL_DIR/scripts/session_store.py" create --session-id "$SESSION_ID"

python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id "$SESSION_ID" \
  --query "$QUERY" \
  --retrieval-store "$RETRIEVAL_STORE" \
  --output "$OUTPUT_DIR/answer-packages/"
```

**Output:** `answer-packages/<session_id>/<timestamp>_query/` containing:
- `answer.json` — structured answer
- `answer.md` — human-readable answer
- `citations.json` — citation list with page/bbox
- `ANSWER_REPORT.md` — full report
- `validation_report.json` — completeness check

### 5. Export the Session

```bash
python3 "$SKILL_DIR/scripts/session_export.py" export \
  --session-id "$SESSION_ID" \
  --output-dir "$OUTPUT_DIR/exports/"
```

**Output:** `session_<id>.tar.gz` + `session_<id>_manifest.json` (SHA256 checksums)

---

## Batch Parsing

```bash
python3 scripts/batch_parse.py \
  --manifest ./examples/sample_batch_manifest.json \
  --retrieval-store ./outputs/retrieval_store.sqlite
```

**Manifest format** (`examples/sample_batch_manifest.json`):
```json
[
  {
    "doc_id": "my-document",
    "pdf_path": "/path/to/input.pdf",
    "metadata": {"title": "My Paper", "source": "arxiv"}
  }
]
```

---

## Session Workflow

```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf

# Create session
python3 "$SKILL_DIR/scripts/session_store.py" create --session-id research-session

# Ask questions (each creates a new turn)
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id research-session --query "What methodology is used?" \
  --retrieval-store ./outputs/retrieval_store.sqlite --output ./outputs/answer-packages/

python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id research-session --query "How does this compare to BERT?" \
  --retrieval-store ./outputs/retrieval_store.sqlite --output ./outputs/answer-packages/

# List sessions
python3 "$SKILL_DIR/scripts/session_index.py" list

# Search across sessions
python3 "$SKILL_DIR/scripts/session_search.py" \
  --query "methodology" \
  --retrieval-store ./outputs/retrieval_store.sqlite

# Tag session
python3 "$SKILL_DIR/scripts/session_tags.py" add \
  --session-id research-session --tag research --tag benchmark

# Filter by tag
python3 "$SKILL_DIR/scripts/session_tags.py" filter --tag benchmark

# Close session
python3 "$SKILL_DIR/scripts/session_close.py" close --session-id research-session

# Export closed session
python3 "$SKILL_DIR/scripts/session_export.py" export \
  --session-id research-session --output-dir ./exports/
```

See `docs/SESSION_WORKFLOW.md` for the full session lifecycle.

---

## CLI Reference

Full reference at `docs/CLI_REFERENCE.md`. Key commands:

| Command | Description |
|---------|-------------|
| `parse_pdf.py` | Single PDF parse |
| `batch_parse.py` | Batch PDF parse |
| `chunk_odl_json.py` | Semantic chunk generation |
| `build_citations.py` | Citation table builder |
| `build_retrieval_store.py` | SQLite retrieval store builder |
| `retrieve_with_metadata_boost.py` | Metadata-aware retrieval |
| `synthesize_grounded_answer.py` | Citation-grounded answer synthesis |
| `session_store.py` | Session create/show |
| `session_query.py` | Add turn with context |
| `session_index.py` | Global index (rebuild/list/show/update) |
| `session_search.py` | Cross-session search |
| `session_tags.py` | Tag add/remove/list/filter |
| `session_close.py` | Close/reopen terminal state |
| `session_export.py` | Export to .tar.gz |
| `session_archive.py` | Archive/unarchive (metadata-only) |
| `detect_orphan_packages.py` | Find orphan answer packages (read-only) |
| `cleanup_dry_run.py` | Cleanup simulation (no real deletion) |
| `validate_answer_package.py` | Validate output completeness |
| `run_release_regression.py` | Run regression matrix |
| `generate_release_readiness_report.py` | Generate release report |

---

## Answer Package Schema

Each query produces a complete answer package at `outputs/odl-pdf/odl5d-answer-package-export/<session_id>/<timestamp>_query/`:

```
answer.json              # Structured answer with model_used, num_citations, answer_type
answer.md               # Markdown answer with inline [c_XXX] citation markers
ANSWER_REPORT.md        # Full human-readable report with citations table
citations.json         # Citation table: citation_id → page, bbox, label, text
evidence_chunks.json    # Source chunks used for this answer
validation_report.json  # Completeness check (PASS/FAIL per check)
```

See `docs/ANSWER_PACKAGE_SCHEMA.md` for full schema.

---

## Safety Boundaries

| Boundary | Rule |
|----------|------|
| **No private PDF auto-read** | Do not read private PDFs unless explicitly authorized. Always require explicit `--input` path. |
| **No vector DB** | SQLite FTS5 only — no Chroma/Qdrant/Milvus |
| **No embedding model** | Keyword search fallback — no sentence transformers |
| **No file deletion on archive** | `session_archive.py` only updates metadata |
| **Cleanup is dry-run only** | `cleanup_dry_run.py` with `no_delete_performed=true` always |
| **Sensitive path block** | Refuses paths containing `/.ssh/`, `/.gnupg/`, `/Browser/`, `/Token/` |
| **No OpenClaw config change** | Never modifies openclaw.json or gateway config |
| **Prior turns NOT evidence** | Context injected as prompt only — each turn's evidence comes from retrieval store |

See `docs/SAFETY_BOUNDARIES.md` for the full list.

---

## Known Limitations

| Limitation | Note |
|-----------|------|
| No OCR | Stream-only extraction. Scanned PDFs need OCR preprocessing first. |
| No hybrid/OCR/server mode | Fast/local mode only — no server-side processing |
| FTS5 unavailable | Python keyword fallback used automatically |
| Session export excludes store | `retrieval_store.sqlite` too large, excluded by design |
| Cleanup is dry-run only | Actual deletion requires manual `--execute` flag |
| No bidirectional sync | Session index rebuilt from metadata, not dual-written |
| Answer synthesis requires model | OpenClaw model gateway needed for `synthesize_grounded_answer.py` |

See `docs/LIMITATIONS.md` for the full list.

---

## Troubleshooting

**"No such file or directory" when running scripts**
```bash
ls ~/.openclaw/skills/odl-pdf/scripts/
# If missing, clone the skill:
git clone https://github.com/openclaw/openclaw-odl-pdf-skill.git ~/.openclaw/skills/odl-pdf
```

**PDF parsing fails or produces empty output**
```bash
# Try explicit strategy
python3 scripts/parse_pdf.py --input /path/to/input.pdf --output output.json --strategy native
# If still empty, the PDF is likely scanned (image-based) — this skill requires text-based PDFs
```

**Answer synthesis returns zero citations**
```bash
# Check retrieval store has data
sqlite3 ./outputs/retrieval_store.sqlite "SELECT COUNT(*) FROM chunks;"
# Adjust top-k for more chunks:
python3 scripts/session_query.py --session-id my-session --query "..." \
  --retrieval-store ./outputs/retrieval_store.sqlite --output ./outputs/answer-packages/ \
  --top-k 30
```

**Session query fails with "session not found"**
```bash
python3 scripts/session_store.py create --session-id my-session
# Or rebuild the index:
python3 scripts/session_index.py rebuild
```

See `docs/TROUBLESHOOTING.md` for more.

---

## Roadmap

**v0.5.x (current: stable observation / bugfix-only)**
- Bugfix releases only
- No new features

**v0.6+ (future, not yet planned)**
- ODL-6A: ClaimLens citation metadata integration
- ODL-6B: Hybrid docling for enhanced table/figure extraction
- ODL-6C: Webhook notifications for batch jobs
- Multi-PDF retrieval across document boundaries
- PDF output (annotated PDF with highlighted citations)

---

## License

MIT License. See `LICENSE`.

**Note:** This project is an OpenClaw skill wrapper, not an official OpenDataLoader project.

---

## Acknowledgements

- **OpenDataLoader PDF** — https://github.com/opendataloader/opendataloader-pdf
- **OpenClaw** — https://github.com/openclaw/openclaw
- **crawl4ai** — for HTML/Markdown extraction components
- **SQLite FTS5** — for full-text search without external dependencies
