# CLI Reference

All scripts are in `scripts/` and accept `--help` for usage details.

## PDF Parsing

### parse_pdf.py

```bash
python3 scripts/parse_pdf.py --input <pdf_path> --output <output.json>
```

Parses a PDF into ODL JSON format. Each block contains: `page`, `bbox`, `text`, `element_type`.

| Argument | Description |
|----------|-------------|
| `--input` | Path to input PDF |
| `--output` | Path to output JSON |
| `--strategy` | Parsing strategy: `auto`, `crawl4ai`, `native` (default: auto) |

---

### batch_parse.py

```bash
python3 scripts/batch_parse.py --manifest <manifest.json> --retrieval-store <store.sqlite>
```

Processes multiple PDFs from a batch manifest.

| Argument | Description |
|----------|-------------|
| `--manifest` | Path to batch manifest JSON |
| `--retrieval-store` | Path to output retrieval store |
| `--resume` | Resume from last checkpoint |

**Manifest format** (`sample_batch_manifest.json`):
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

## Chunking and Citations

### chunk_odl_json.py

```bash
python3 scripts/chunk_odl_json.py --input <odl_json> --output <output_dir> [--max-chars 1500]
```

Splits ODL JSON blocks into semantic chunks.

| Argument | Description |
|----------|-------------|
| `--input` | Path to ODL JSON from parse_pdf.py |
| `--output` | Path to output chunks JSON |
| `--max-chars` | Max characters per chunk (default: 1500) |
| `--overlap` | Overlap between chunks (default: 100) |

---

### build_citations.py

```bash
python3 scripts/build_citations.py --chunks <chunks.json> --output <citations.json>
```

Builds a citation table mapping `citation_id` → `page`, `bbox`, `label`.

---

## Retrieval Store

### build_retrieval_store.py

```bash
python3 scripts/build_retrieval_store.py \
  --chunks <chunks.json> \
  --citations <citations.json> \
  --retrieval-store <store.sqlite> \
  --doc-id <doc_id>
```

| Argument | Description |
|----------|-------------|
| `--chunks` | Path to chunks JSON |
| `--citations` | Path to citations JSON |
| `--retrieval-store` | Path to SQLite store |
| `--doc-id` | Document ID |
| `--batch` | Batch mode (multiple docs) |

---

## Retrieval

### retrieve_with_metadata_boost.py

```bash
python3 scripts/retrieve_with_metadata_boost.py \
  --retrieval-store <store.sqlite> \
  --query <query> \
  --doc-id <doc_id> \
  [--top-k 20] \
  [--rerank]
```

Metadata-aware retrieval with optional model reranking.

| Argument | Description |
|----------|-------------|
| `--retrieval-store` | Path to SQLite store |
| `--query` | Query string |
| `--doc-id` | Document ID (or "all" for all docs) |
| `--top-k` | Number of chunks to retrieve (default: 20) |
| `--rerank` | Enable model reranking |
| `--model` | Model ID for reranking (default: from OpenClaw config) |

---

## Answer Synthesis

### synthesize_grounded_answer.py

```bash
python3 scripts/synthesize_grounded_answer.py \
  --chunks <chunks.json> \
  --citations <citations.json> \
  --query <query> \
  --output <answer_dir/> \
  [--session-id <session_id>] \
  [--model <model_id>]
```

Citation-grounded answer synthesis with extractive fallback.

| Argument | Description |
|----------|-------------|
| `--chunks` | Path to chunks JSON |
| `--citations` | Path to citations JSON |
| `--query` | Query string |
| `--output` | Output directory for answer package |
| `--session-id` | Session ID (for multi-turn context) |
| `--model` | Model ID (default: from OpenClaw config) |
| `--stream` | Enable streaming output |

---

## Validation and Export

### validate_answer_package.py

```bash
python3 scripts/validate_answer_package.py --package-dir <pkg_dir> [--output-json <report.json>]
```

Validates an answer package for completeness.

**Checks:** answer.json exists, citations present, page numbers in range, no missing required files.

---

### export_answer_package.py

```bash
python3 scripts/export_answer_package.py --package-dir <pkg_dir> --output <output.tar.gz>
```

Exports an answer package to `.tar.gz`.

---

## Session Management

### session_store.py

```bash
python3 scripts/session_store.py create --session-id <id>
python3 scripts/session_store.py show --session-id <id>
```

Create or show session.

---

### session_query.py

```bash
python3 scripts/session_query.py \
  --session-id <id> \
  --query <query> \
  --retrieval-store <store.sqlite> \
  --output <dir/>
```

Add a new turn to an existing session with multi-turn context injection.

---

### session_index.py

```bash
python3 scripts/session_index.py rebuild
python3 scripts/session_index.py list
python3 scripts/session_index.py list --tag <tag> --status active --json
python3 scripts/session_index.py show --session-id <id>
python3 scripts/session_index.py update --session-id <id> --title "New Title"
```

Global session index manager.

| Argument | Description |
|----------|-------------|
| `--rebuild` | Rebuild index from session_metadata.json files |
| `--list` | List all sessions |
| `--tag` | Filter by tag |
| `--status` | Filter by status (active/closed/archived) |
| `--created-after` | Filter sessions created after date |
| `--created-before` | Filter sessions created before date |
| `--query` | Full-text search in session titles/queries |
| `--json` | Output as JSON |
| `--show` | Show session details |
| `--update` | Update session metadata |
| `--session-id` | Session ID |

---

### session_search.py

```bash
python3 scripts/session_search.py \
  --query <text> \
  --retrieval-store <store.sqlite> \
  [--session-id <id>] \
  [--top-k 10]
```

Cross-session keyword search.

---

### session_archive.py

```bash
python3 scripts/session_archive.py archive --session-id <id>
python3 scripts/session_archive.py unarchive --session-id <id>
```

Archive/unarchive sessions. **Metadata-only** — no files deleted.

---

### session_resume.py

```bash
python3 scripts/session_resume.py --session-id <id> --query <query> --retrieval-store <store.sqlite>
```

Add new turn with context from all prior turns.

---

### session_close.py

```bash
python3 scripts/session_close.py close --session-id <id> [--skip-validation]
python3 scripts/session_close.py reopen --session-id <id>
python3 scripts/session_close.py status --session-id <id>
```

Close, reopen, or check status of a session.

---

### session_tags.py

```bash
python3 scripts/session_tags.py add --session-id <id> --tag <tag> [--tag <tag> ...]
python3 scripts/session_tags.py remove --session-id <id> --tag <tag>
python3 scripts/session_tags.py list --session-id <id>
python3 scripts/session_tags.py filter --tag <tag> [--tag <tag> ...]
python3 scripts/session_tags.py list-all
```

Manage session tags.

---

### session_export.py

```bash
python3 scripts/session_export.py export --session-id <id> [--output-dir <dir>]
python3 scripts/session_export.py verify-manifest --manifest <manifest.json>
python3 scripts/session_export.py list-exports
```

Export session to `.tar.gz` with SHA256 manifest.

---

## Release and Validation

### run_release_regression.py

```bash
python3 scripts/run_release_regression.py [--verbose]
```

Run regression matrix across all ODL phases. Output: `regression_results.json` + `REGRESSION_RESULTS.md`.

---

### validate_session_integrity.py

```bash
python3 scripts/validate_session_integrity.py \
  --session-id <id> \
  --retrieval-store <store.sqlite>
```

Validate a session's metadata and event integrity.

---

### detect_orphan_packages.py

```bash
python3 scripts/detect_orphan_packages.py [--verbose]
```

Detect answer packages not referenced by any session. **Read-only** — no deletion.

---

### cleanup_dry_run.py

```bash
python3 scripts/cleanup_dry_run.py [--execute]
```

Simulate cleanup of orphan packages and inactive sessions. Use `--execute` for actual cleanup (requires explicit authorization).

---

### generate_release_readiness_report.py

```bash
python3 scripts/generate_release_readiness_report.py \
  [--regression-json <path>]
```

Generate release readiness report.
