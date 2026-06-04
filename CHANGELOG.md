# Changelog

All notable changes to `openclaw-odl-pdf-skill` are documented in this file.

## [0.5.0] - 2026-06-04 — Initial Open-Source Preparation

### Added

- **PDF Parsing**: `parse_pdf.py` — parse PDFs into ODL JSON (page, bbox, text, element_type)
- **Batch Parsing**: `batch_parse.py` — process multiple PDFs from a manifest
- **Chunking**: `chunk_odl_json.py` — semantic chunk splitting with type/header tracking
- **Citation Building**: `build_citations.py` — build citation tables (citation_id → page, bbox, label)
- **Retrieval Store**: `build_retrieval_store.py` — SQLite FTS5 store with Python keyword fallback
- **Metadata-Aware Retrieval**: `retrieve_with_metadata_boost.py` — element-type boosting and reranking
- **Answer Synthesis**: `synthesize_grounded_answer.py` — citation-grounded synthesis with extractive fallback
- **Answer Validation**: `validate_answer_package.py` — completeness and integrity checks
- **Answer Rendering**: `render_answer_report.py` — human-readable ANSWER_REPORT.md
- **Session Store**: `session_store.py` — create and manage persistent sessions
- **Session Query**: `session_query.py` — multi-turn Q&A with context injection
- **Session Index**: `session_index.py` — global session index with tag/status/date filters
- **Session Search**: `session_search.py` — cross-session keyword search
- **Session Archive**: `session_archive.py` — metadata-only archive (no file deletion)
- **Session Resume**: `session_resume.py` — add turns with full prior context
- **Session Close/Reopen**: `session_close.py` — close, reopen, and status checks
- **Session Tags**: `session_tags.py` — tag management (add/remove/filter/list)
- **Session Export**: `session_export.py` — export session to `.tar.gz` with SHA256 manifest
- **Orphan Detection**: `detect_orphan_packages.py` — find unreferenced answer packages
- **Cleanup Dry Run**: `cleanup_dry_run.py` — safe cleanup simulation (no real deletion)
- **Release Regression**: `run_release_regression.py` — ODL phase regression matrix
- **Release Readiness**: `generate_release_readiness_report.py` — capability and safety validation

### Documentation

- `docs/ARCHITECTURE.md` — system architecture and data flow
- `docs/QUICKSTART.md` — 5-step quick start guide
- `docs/CLI_REFERENCE.md` — all scripts and arguments
- `docs/ANSWER_PACKAGE_SCHEMA.md` — output format specifications
- `docs/SESSION_WORKFLOW.md` — session lifecycle guide
- `docs/SAFETY_BOUNDARIES.md` — what the skill will NOT do
- `docs/LIMITATIONS.md` — known limitations and edge cases
- `docs/RELEASE_CHECKLIST.md` — pre/post-release checklist
- `docs/TROUBLESHOOTING.md` — common issues and solutions
- `examples/sample_batch_manifest.json` — batch manifest example
- `examples/session_usage.md` — session workflow examples
- `examples/public_pdf_sources.md` — public test PDF URLs

### Safety Boundaries (v0.5.0)

- No private PDF auto-read (requires explicit authorization)
- No vector DB / no embedding model required
- No ClaimLens citation data integration
- No local file deletion on archive (metadata-only)
- Cleanup is dry-run by default (never auto-deletes)
- No hardcoded API keys (uses OpenClaw model gateway)

### Status

**Current: Stable Observation / Bugfix-Only Baseline**

v0.5.0 is the baseline release. No new features are planned during the stable observation period. Only bugfixes and documentation improvements will be accepted.

### Known Limitations

- Scanned (image-based) PDFs require OCR preprocessing — this skill parses native PDF text
- Answer synthesis requires an OpenClaw-configured model gateway
- No multi-PDF retrieval (one retrieval store per document by default)
- Chunk quality depends on PDF structure quality

---

## [Unreleased] — Future Plans

Potential future work (not committed, subject to change):

- ODL-6A: ClaimLens integration for enhanced citation metadata
- ODL-6B: Hybrid docling (enhanced table/figure extraction)
- ODL-6C: Webhook notifications for long-running batch jobs
- Multi-PDF retrieval across document boundaries
- PDF output export (PDF → annotated PDF with highlighted citations)
