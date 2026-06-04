# Troubleshooting

## Common Issues

### "No such file or directory" when running scripts

```bash
# Check that OpenClaw is installed and the skill is in the right place
ls ~/.openclaw/skills/odl-pdf/scripts/

# If you copied the skill to a custom location, update SKILL_DIR
SKILL_DIR=/path/to/odl-pdf-skill
```

---

### "Permission denied" or module import errors

```bash
# Ensure scripts are executable
chmod +x ~/.openclaw/skills/odl-pdf/scripts/*.py

# If using a virtual environment
source .venv/bin/activate
python3 scripts/parse_pdf.py --help
```

---

### PDF parsing fails or produces empty output

```bash
# Try with explicit strategy
python3 scripts/parse_pdf.py \
  --input /path/to/input.pdf \
  --output output.json \
  --strategy native

# If the PDF is scanned (image-based), it cannot be parsed with this skill
# Consider using OCR tools first (Tesseract, pdf2image)
```

**Note:** This skill parses native PDF text. Scanned PDFs require OCR preprocessing.

---

### Retrieval returns no results

```bash
# Check that the retrieval store has data
python3 scripts/validate_retrieval_store.py \
  --retrieval-store ./outputs/retrieval_store.sqlite

# Verify chunks were stored
sqlite3 ./outputs/retrieval_store.sqlite "SELECT COUNT(*) FROM chunks;"

# Check the doc_id matches
sqlite3 ./outputs/retrieval_store.sqlite "SELECT DISTINCT doc_id FROM chunks;"
```

---

### Answer synthesis returns zero citations

This is by design for queries that don't match any chunk. The skill uses `generate_extractive_fallback()` to produce keyword-based citations with the same metadata structure. The answer is still produced, but it may be extractive rather than synthesis-based.

To improve recall:
1. Adjust `--top-k` in retrieval (more chunks = more potential citations)
2. Check that the retrieval store has chunks covering the query topic
3. Try using `--rerank` for model-based reranking (requires model configuration)

---

### Model not available for reranking/answer synthesis

```bash
# Check OpenClaw model configuration
openclaw status

# Or configure in ~/.openclaw/openclaw.json:
# {
#   "models": [
#     {"preset": "claude-sonnet-4-20250514"}
#   ]
# }
```

The skill uses OpenClaw's configured model gateway. If no model is configured, answer synthesis will fail gracefully (return error, not hang).

---

### Session query fails with "session not found"

```bash
# First create the session
python3 scripts/session_store.py create --session-id my-session-001

# Or rebuild the index (if sessions exist but aren't indexed)
python3 scripts/session_index.py rebuild
```

---

### session_index.json is out of sync

```bash
# Rebuild from all session_metadata.json files
python3 scripts/session_index.py rebuild

# Verify index
python3 scripts/session_index.py show --session-id <id>
```

The index is **derived** — it is rebuilt from `session_metadata.json` files, not dual-written. Run `rebuild` whenever sessions were created outside the normal workflow.

---

### Export verification fails

```bash
# Check that the export archive and manifest exist
ls exports/<session_id>.tar.gz
ls exports/<session_id>_manifest.json

# Re-export if manifest is missing
python3 scripts/session_export.py export --session-id <id>
```

---

### Cleanup dry-run shows items but `--execute` is needed

The dry-run report shows what **would** be removed. To actually delete orphan packages:

```bash
# First review the dry-run report
cat outputs/odl5g-release-hardening/CLEANUP_DRY_RUN.md

# If confirmed, run with execute flag
python3 scripts/cleanup_dry_run.py --execute
```

**Warning:** The `--execute` flag performs actual deletion. Review the dry-run report carefully.

---

### `sqlite3.OperationalError: no such table: chunks`

The retrieval store was not built. Run:

```bash
python3 scripts/build_retrieval_store.py \
  --chunks ./outputs/chunks.json \
  --citations ./outputs/citations.json \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --doc-id my-document
```

---

### Batch job fails partway through

```bash
# Resume from last checkpoint
python3 scripts/batch_parse.py \
  --manifest ./examples/sample_batch_manifest.json \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --resume
```

---

### Permission error on Windows/WSL

If running in WSL and encountering permission errors:

```bash
# WSL: ensure Windows defender isn't locking files
# Try: close any IDE that may have the files open
# Or copy to a Linux-native filesystem path
```

---

## Getting Help

```bash
# Check skill version
cat ~/.openclaw/skills/odl-pdf/SKILL.md | grep version

# Run the regression suite to check overall health
python3 scripts/run_release_regression.py --verbose

# Validate a specific session
python3 scripts/validate_session_integrity.py \
  --session-id <id> \
  --retrieval-store ./outputs/retrieval_store.sqlite
```
