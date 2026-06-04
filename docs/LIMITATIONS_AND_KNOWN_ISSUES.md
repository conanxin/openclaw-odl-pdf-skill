# Known Limitations — odl-pdf Skill v0.5.0

---

## Extraction Limitations

### No OCR
- Stream-only PDF extraction — no optical character recognition
- Image-only scanned PDFs will produce empty/no content
- **Workaround:** Use a PDF with selectable text; for scanned documents, use an external OCR pipeline

### No Hybrid Backend Server
- `opendataloader-pdf` fast/local mode only
- No `--hybrid`, `--ocr`, or server mode flags
- All parsing is local, single-shot CLI invocation

### Semantic Text Rewriting
- Chunks preserve original text exactly
- No LLM rewrite, no summarization, no rephrasing
- Citation fidelity is preserved — chunk text matches source PDF exactly

### --use-struct-tree May Silently No-Op
- PDF structure tree detection is PDF-specific
- Falls back to default reading order when unavailable
- No error raised when it no-ops — silently ignored

### --table-method pdfminer Not Supported
- Use `default` or `cluster` table methods
- `pdfminer` method will be rejected or ignored

### --markdown-page-separator May Silently No-Op
- Page separator is format-dependent
- Falls back silently when unsupported

---

## Retrieval Store Limitations

### FTS5 Unavailable — Python Keyword Fallback
- FTS5 extension not available in this Python/sqlite3 build
- Python keyword scoring used as fallback
- Retrieval quality depends on keyword overlap, not semantic similarity

### No Vector/Semantic Search
- Keyword-only retrieval; no embedding similarity
- Misspellings and synonym variations may reduce recall
- Query expansion not yet implemented

### No Bidirectional Sync
- Session store and retrieval store are separate systems
- No automatic sync when packages are added
- Manual `build_retrieval_store.py` rerun required after new packages

### Large Session Export Excludes DB
- `session_export.py` does not include `retrieval_store.db` (too large)
- Recipients need to rebuild retrieval store from packages if needed

---

## Session Management Limitations

### No Package Compaction
- No automatic compaction of small/failed packages
- Cleanup is dry-run only; actual deletion requires manual operation
- Orphan packages accumulate until explicitly cleaned

### No Session Merge
- Sessions cannot be merged or split
- Cross-session queries work at the retrieval level, not session level

### Session Close Is Soft
- Closing a session only updates metadata
- Turn packages and session files remain on disk
- No enforcement of "no new turns" — relies on caller discipline

### Session ID Uniqueness
- Session IDs are generated client-side
- Duplicate IDs can cause confusion
- Use `session_index.py rebuild` to deduplicate

### Tag Limits
- Tags are plain strings, case-sensitive
- No tag hierarchy or aliasing
- Filter requires exact tag match (all tags)

---

## Output Limitations

### No Portable JSON Schema
- Output JSON schema may change between versions
- Chunks/citations schema stabilized at ODL-3A
- Answer package schema stabilized at ODL-5D

### No Streaming Output
- All operations are batch/file-based
- No real-time streaming results
- For streaming use cases, poll the output directory

### No Multi-PDF Single Session
- Each session represents a single retrieval store / context
- Multiple PDFs in one session via batch_parse → single store
- But multi-PDF session semantics not explicitly designed

---

## Performance Considerations

### Large PDF Handling
- PDFs > 100 pages: single-file mode, no chunking control
- Use `batch_parse.py` for multi-PDF workloads
- Memory usage scales with PDF size

### Session Index Rebuild Cost
- `session_index.py rebuild` scans all session directories
- Cost scales with number of sessions (not turns)
- Run rebuild sparingly; `session_index.py list` uses cached index

### Package Duplication
- If the same query is run multiple times, new packages are created each time
- No deduplication by query hash
- Use `session_resume.py` with same session ID to avoid duplication

---

*Limitations documented in ODL-5G. Most have workarounds documented in OPERATION_RUNBOOK.md.*