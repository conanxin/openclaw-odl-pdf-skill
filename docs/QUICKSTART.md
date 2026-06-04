# Quick Start

This guide gets you from PDF to citation-grounded answer in 5 steps.

## Prerequisites

- Python 3.10+
- OpenClaw installed and configured
- No vector DB, embedding model, or private API key required for basic pipeline

## Step 1: Clone or Copy This Skill

```bash
# If using OpenClaw's skill system:
openclaw skills install odl-pdf

# Or copy manually:
cp -r <skill-source>/ ~/.openclaw/skills/odl-pdf/
```

## Step 2: Parse a PDF

```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf
INPUT_PDF=/path/to/input.pdf
OUTPUT_DIR=./outputs/odl5a-retrieval-store

python3 "$SKILL_DIR/scripts/parse_pdf.py" \
  --input "$INPUT_PDF" \
  --output "$OUTPUT_DIR/$(basename "$INPUT_PDF").json"
```

**Output:** `output.json` — array of page blocks with text, page number, bbox, element type.

## Step 3: Chunk and Build Citations

```bash
ODL_JSON=./outputs/odl5a-retrieval-store/input.json

# Chunk the ODL JSON
python3 "$SKILL_DIR/scripts/chunk_odl_json.py" \
  --input "$ODL_JSON" \
  --output ./outputs/odl5b-chunks/

# Build citation table
python3 "$SKILL_DIR/scripts/build_citations.py" \
  --chunks ./outputs/odl5b-chunks/chunks.json \
  --output ./outputs/odl5b-chunks/citations.json
```

**Output:** `chunks.json` + `citations.json`

## Step 4: Build Retrieval Store

```bash
RETRIEVAL_STORE=./outputs/odl-pdf/odl5a-retrieval-store/retrieval_store.sqlite

python3 "$SKILL_DIR/scripts/build_retrieval_store.py" \
  --chunks ./outputs/odl5b-chunks/chunks.json \
  --citations ./outputs/odl5b-chunks/citations.json \
  --retrieval-store "$RETRIEVAL_STORE" \
  --doc-id "my-document"
```

**Output:** `retrieval_store.sqlite` (FTS5 + Python keyword fallback)

## Step 5: Ask Questions

```bash
SESSION_ID=my-session-001
QUERY="What is the methodology used in this paper?"

python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id "$SESSION_ID" \
  --query "$QUERY" \
  --retrieval-store "$RETRIEVAL_STORE" \
  --output ./outputs/answer-packages/
```

**Output:** `answer-packages/<session_id>/<timestamp>_query/` containing:
- `answer.json` — structured answer
- `answer.md` — human-readable answer
- `citations.json` — citation list with page/bbox
- `ANSWER_REPORT.md` — full report
- `validation_report.json` — completeness check

## Batch Mode

```bash
python3 "$SKILL_DIR/scripts/batch_parse.py" \
  --manifest ./examples/sample_batch_manifest.json \
  --retrieval-store "$RETRIEVAL_STORE"
```

See `examples/sample_batch_manifest.json` for the format.

## Session Workflow

```bash
# Create session
python3 "$SKILL_DIR/scripts/session_store.py" create --session-id my-session

# Ask questions (each creates a new turn)
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id my-session --query "First question?" --retrieval-store "$RETRIEVAL_STORE"
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id my-session --query "Follow-up question?" --retrieval-store "$RETRIEVAL_STORE"

# List sessions
python3 "$SKILL_DIR/scripts/session_index.py" list

# Search across sessions
python3 "$SKILL_DIR/scripts/session_search.py" --query "methodology" --retrieval-store "$RETRIEVAL_STORE"

# Export session
python3 "$SKILL_DIR/scripts/session_export.py" export --session-id my-session

# Archive session
python3 "$SKILL_DIR/scripts/session_archive.py" archive --session-id my-session
```

## Next Steps

- See `docs/CLI_REFERENCE.md` for full command reference
- See `docs/ANSWER_PACKAGE_SCHEMA.md` for output format details
- See `examples/session_lifecycle_usage.md` for session workflow examples
- See `docs/SAFETY_BOUNDARIES.md` for what this skill will NOT do
