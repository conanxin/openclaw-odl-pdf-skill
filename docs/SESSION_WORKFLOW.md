# Session Workflow

## What Is a Session?

A **Session** is a persistent multi-turn conversation workflow. Each session:
- Stores turn history in `session_metadata.json`
- Logs all events in `session_events.jsonl`
- Has a unique `session_id`
- Can be closed, reopened, archived, tagged, and exported

Sessions are **metadata-only** — the actual answer packages remain in `odl5d-answer-package-export/`.

## Session Lifecycle

```
  ┌─────────────┐
  │   active    │ ← New session starts here
  └──────┬──────┘
         │ session_close.close()
         ▼
  ┌─────────────┐
  │   closed    │ ← Terminal state (no new turns)
  └──────┬──────┘
         │ session_close.reopen()
         ▼
  ┌─────────────┐
  │   active    │ ← Can reopen to add more turns
  └──────┬──────┘
         │ session_archive.archive()
         ▼
  ┌─────────────┐
  │  archived   │ ← Long-term storage; no new turns
  └─────────────┘
```

## Creating a Session

```bash
python3 scripts/session_store.py create --session-id my-session-001
```

Creates `sessions/<session_id>/session_metadata.json` and `session_events.jsonl`.

## Adding Turns

```bash
python3 scripts/session_query.py \
  --session-id my-session-001 \
  --query "What is the methodology?" \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --output ./outputs/answer-packages/
```

Each turn:
1. Retrieves from the retrieval store
2. Synthesizes a grounded answer
3. Writes the answer package to `odl5d-answer-package-export/<session_id>/<timestamp>_query/`
4. Logs the turn in `session_metadata.json` and `session_events.jsonl`

**Context Injection:** Prior turns are injected as conversation context into the synthesis prompt. They are NOT used as evidence — each turn's evidence comes only from the retrieval store.

## Multi-Turn Context

```python
# From session_query.py — how context is built
prior_turns = session['turns'][-2:]  # Last 2 turns
context_lines = []
for turn in prior_turns:
    context_lines.append(f"Q: {turn['query']}")
    context_lines.append(f"A: {turn.get('answer_text', '[answer]')}")
context = "\n".join(context_lines)
```

## Session Index

```bash
# Rebuild from all session_metadata.json files
python3 scripts/session_index.py rebuild

# List all sessions
python3 scripts/session_index.py list

# Filter by tag
python3 scripts/session_index.py list --tag research --status active

# Filter by date
python3 scripts/session_index.py list --created-after 2026-01-01 --json
```

The session index is **derived** — rebuilt from `session_metadata.json` files. It is not a dual-write.

## Session Tagging

```bash
# Add tags
python3 scripts/session_tags.py add --session-id my-session-001 --tag research --tag benchmark

# List tags
python3 scripts/session_tags.py list --session-id my-session-001

# Filter by tag across all sessions
python3 scripts/session_tags.py filter --tag benchmark

# Remove tag
python3 scripts/session_tags.py remove --session-id my-session-001 --tag benchmark
```

Tags are written to both `session_metadata.json` and `session_index.json`.

## Session Export

```bash
python3 scripts/session_export.py export --session-id my-session-001
```

Exports to `exports/<session_id>.tar.gz` containing:
- `session_metadata.json`
- `session_events.jsonl`
- All answer packages in the session's `answer_package_dir`

Plus a SHA256 manifest.

```bash
# Verify export
python3 scripts/session_export.py verify-manifest --manifest exports/<session_id>_manifest.json

# List all exports
python3 scripts/session_export.py list-exports
```

## Session Archive

```bash
# Archive (metadata-only, no files deleted)
python3 scripts/session_archive.py archive --session-id my-session-001

# Unarchive
python3 scripts/session_archive.py unarchive --session-id my-session-001
```

Archive only sets `archived: true` in `session_metadata.json`. All answer packages remain intact and valid.

## Idempotent Rerun

If a session is re-run (e.g., after a crash), already-processed turns are skipped:

```python
# From session_query.py
for turn in session.get('turns', []):
    if turn['status'] == 'success':
        log_event(f"Turn {turn_number}: already processed, skipping")
        continue
    # ... process new turn
```

## Session Repair

```bash
python3 scripts/repair_session.py --session-id my-session-001
```

Repairs corrupted or incomplete session metadata by re-reading `session_events.jsonl` and rebuilding `session_metadata.json`.

## Searching Across Sessions

```bash
python3 scripts/session_search.py \
  --query "methodology" \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --top-k 5
```

Searches session titles, queries, and answers across all sessions.
