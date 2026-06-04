# Operation Runbook — odl-pdf Skill v0.5.0

Common operational tasks and troubleshooting guide.

---

## Session Lifecycle Operations

### Creating a Session
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_store.py create \
  --retrieval-store ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/retrieval_store.db
```
Session ID is auto-generated. Store the returned `session_id` for all subsequent operations.

### Running a Query in a Session
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/answer_pdf_query.py \
  --session-id <session_id> \
  --query "What is the main contribution of this paper?" \
  --retrieval-store ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/retrieval_store.db
```

### Resuming a Session
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_resume.py \
  --session-id <session_id> \
  --query "Follow-up question about methodology" \
  --retrieval-store ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/retrieval_store.db
```

### Tagging a Session
```bash
# Add tags
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_tags.py add \
  --session-id <session_id> --tag research --tag paper

# List tags
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_tags.py list \
  --session-id <session_id>

# Filter by tag
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_tags.py filter \
  --tag research --tag paper

# Remove tag
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_tags.py remove \
  --session-id <session_id> --tag review-needed
```

### Closing a Session
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_close.py close \
  --session-id <session_id>

# Force close without validation
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_close.py close \
  --session-id <session_id> --force
```

### Reopening a Closed Session
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_close.py reopen \
  --session-id <session_id>
```

### Exporting a Session
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_export.py export \
  --session-id <session_id>

# Verify the export
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_export.py verify-manifest \
  --manifest ~/.openclaw/workspace/outputs/odl-pdf/odl5g-release-hardening/exports/<session_id>_manifest.json
```

---

## Multi-Session Index Operations

### Rebuilding the Index
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_index.py rebuild
```

### Listing Sessions (with filters)
```bash
# List active sessions
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_index.py list

# Include archived
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_index.py list --include-archived

# Filter by tag
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_index.py list --tag research

# Filter by status
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_index.py list --status active

# Filter by date range
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_index.py list \
  --created-after 2026-06-01T00:00:00 --created-before 2026-06-30T23:59:59

# Query contains
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_index.py list \
  --query "methodology"

# JSON output
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_index.py list --json
```

### Searching Sessions
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_search.py search \
  --query "attention mechanism"
```

### Archiving a Session
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_archive.py archive \
  --session-id <session_id>

# Unarchive
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/session_archive.py unarchive \
  --session-id <session_id>
```

---

## Maintenance Operations

### Detecting Orphan Packages
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/detect_orphan_packages.py --verbose
```
Reports are written to `odl5g-release-hardening/`.

### Cleanup Dry Run
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/cleanup_dry_run.py --verbose
```
⚠️ **Dry run only** — `no_delete_performed=true` always.

### Running Regression Tests
```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/run_release_regression.py --verbose
```

---

## Troubleshooting

### "Session not found" after creation
- Check `session_index.py rebuild` to refresh the index
- Session directories are in `outputs/odl-pdf/odl5e-sessions/`

### "No chunks found" during query
- Run `build_retrieval_store.py` to rebuild the store
- Check that PDFs were parsed in `odl3a-batch-smoke-test/`

### FTS5 error during query
- This is expected — Python keyword fallback will be used automatically
- Check `retrieval_store_smoke_test.sh` for validation of fallback

### Session export is very large
- Expected if session has many turn packages
- `retrieval_store.db` is NOT included (excluded by design)
- If > 100MB, consider archiving some older sessions first

### Tags not appearing in filtered listing
- Run `session_index.py rebuild` to refresh tags from session metadata
- Tags are written to both `session_metadata.json` and `session_index.json`

---

*Runbook generated by ODL-5G. For safety boundaries see SAFETY_BOUNDARIES.md.*