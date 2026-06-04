# Session Usage Examples

This guide shows how to use the session layer for multi-turn PDF Q&A workflows.

## Basic Session Workflow

```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf
STORE=./outputs/retrieval_store.sqlite

# Step 1: Create a session
python3 "$SKILL_DIR/scripts/session_store.py" create \
  --session-id session-example-001

# Step 2: Ask first question
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id session-example-001 \
  --query "What is the main contribution of this paper?" \
  --retrieval-store "$STORE" \
  --output ./outputs/answer-packages/

# Step 3: Ask follow-up question (prior turns injected automatically)
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id session-example-001 \
  --query "How does this compare to prior work?" \
  --retrieval-store "$STORE" \
  --output ./outputs/answer-packages/

# Step 4: Search across sessions
python3 "$SKILL_DIR/scripts/session_search.py" \
  --query "methodology" \
  --retrieval-store "$STORE" \
  --top-k 5

# Step 5: List all sessions
python3 "$SKILL_DIR/scripts/session_index.py" list

# Step 6: Show session details
python3 "$SKILL_DIR/scripts/session_index.py" show --session-id session-example-001
```

## Session Tagging

```bash
# Add tags to organize sessions
python3 "$SKILL_DIR/scripts/session_tags.py" add \
  --session-id session-example-001 \
  --tag research \
  --tag benchmark

# List tags for a session
python3 "$SKILL_DIR/scripts/session_tags.py" list --session-id session-example-001

# Filter sessions by tag
python3 "$SKILL_DIR/scripts/session_tags.py" filter --tag research

# Remove a tag
python3 "$SKILL_DIR/scripts/session_tags.py" remove \
  --session-id session-example-001 \
  --tag benchmark
```

## Session Filtering

```bash
# List active sessions only
python3 "$SKILL_DIR/scripts/session_index.py" list --status active

# List sessions created after a date
python3 "$SKILL_DIR/scripts/session_index.py" list \
  --created-after 2026-01-01 \
  --status active

# Full-text search in session titles/queries
python3 "$SKILL_DIR/scripts/session_index.py" list --query "methodology"

# JSON output
python3 "$SKILL_DIR/scripts/session_index.py" list \
  --tag research \
  --status active \
  --json
```

## Session Close and Reopen

```bash
# Close a session (no new turns)
python3 "$SKILL_DIR/scripts/session_close.py" close \
  --session-id session-example-001

# Check close status
python3 "$SKILL_DIR/scripts/session_close.py" status \
  --session-id session-example-001

# Reopen to add more turns
python3 "$SKILL_DIR/scripts/session_close.py" reopen \
  --session-id session-example-001

# Close again
python3 "$SKILL_DIR/scripts/session_close.py" close \
  --session-id session-example-001
```

## Session Export and Archive

```bash
# Export session to .tar.gz
python3 "$SKILL_DIR/scripts/session_export.py" export \
  --session-id session-example-001 \
  --output-dir ./exports/

# Verify the export manifest
python3 "$SKILL_DIR/scripts/session_export.py" verify-manifest \
  --manifest ./exports/session-example-001_manifest.json

# Archive (metadata-only, no files deleted)
python3 "$SKILL_DIR/scripts/session_archive.py" archive \
  --session-id session-example-001

# Unarchive
python3 "$SKILL_DIR/scripts/session_archive.py" unarchive \
  --session-id session-example-001
```

## Multi-Session Management

```bash
# Create multiple sessions for different papers
python3 "$SKILL_DIR/scripts/session_store.py" create --session-id bert-session
python3 "$SKILL_DIR/scripts/session_store.py" create --session-id gpt3-session
python3 "$SKILL_DIR/scripts/session_store.py" create --session-id llama2-session

# Add turns to each
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id bert-session \
  --query "What is the key innovation in BERT?" \
  --retrieval-store "$STORE" \
  --output ./outputs/answer-packages/

# Rebuild index to discover all sessions
python3 "$SKILL_DIR/scripts/session_index.py" rebuild

# Search across all sessions
python3 "$SKILL_DIR/scripts/session_search.py" \
  --query "transformer architecture" \
  --retrieval-store "$STORE" \
  --top-k 10
```

## Session Repair

If a session's metadata becomes corrupted:

```bash
python3 "$SKILL_DIR/scripts/repair_session.py" \
  --session-id session-example-001
```

This rebuilds `session_metadata.json` from `session_events.jsonl`.

## Adding Custom Metadata

```bash
# Update session title
python3 "$SKILL_DIR/scripts/session_index.py" update \
  --session-id session-example-001 \
  --title "BERT Paper Analysis"

# Update description
python3 "$SKILL_DIR/scripts/session_index.py" update \
  --session-id session-example-001 \
  --description "Multi-turn analysis of BERT pre-training tasks"
```

## Session Data Directory

Sessions are stored at:

```
<OUTPUT_BASE>/odl-pdf/odl5e-sessions/
└── <session_id>/
    ├── session_metadata.json    # Session metadata (tags, status, turns)
    └── session_events.jsonl    # Append-only event log
```

Each answer package is stored at:

```
<OUTPUT_BASE>/odl-pdf/odl5d-answer-package-export/
└── <session_id>/
    └── <timestamp>_<query_slug>/
        ├── answer.json
        ├── answer.md
        ├── ANSWER_REPORT.md
        ├── citations.json
        ├── evidence_chunks.json
        └── validation_report.json
```
