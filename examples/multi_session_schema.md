# Multi-Session Schema

## Overview

ODL-5F manages multiple independent sessions, each tracked in:
```
~/.openclaw/workspace/outputs/odl-pdf/odl5e-sessions/
```

## Global Session Index

`session_index.json` at `~/.openclaw/workspace/outputs/odl-pdf/odl5e-sessions/session_index.json`

```json
{
  "version": "1.0",
  "generated_at": "2026-06-04T...",
  "sessions": {
    "<session_id>": {
      "session_id": "<id>",
      "title": "<first query or 'Untitled Session'>",
      "created_at": "<iso timestamp>",
      "updated_at": "<iso timestamp>",
      "status": "active | archived | closed",
      "turn_count": 3,
      "last_query": "<most recent query>",
      "retrieval_store": "/path/to/store.sqlite",
      "package_root": "/path/to/packages/",
      "package_count": 3,
      "last_package": "20260604_061852_...",
      "archived": false,
      "tags": [],
      "mode_default": "keyword_boost_rerank"
    }
  }
}
```

## Session Metadata

Each session directory: `~/.openclaw/workspace/outputs/odl-pdf/odl5e-sessions/<session_id>/`

File: `session_metadata.json`

```json
{
  "session_id": "<id>",
  "created_at": "<iso timestamp>",
  "updated_at": "<iso timestamp>",
  "retrieval_store": "/path/to/store.sqlite",
  "mode_default": "keyword_boost_rerank",
  "turn_count": 3,
  "status": "active",
  "safety_notes": [],
  "archived": false,
  "tags": [],
  "turns": [
    {
      "turn": 1,
      "query": "How does BERT pre-training work?",
      "mode": "keyword_boost_rerank",
      "answer_package_dir": "/path/to/package/",
      "fallback_used": false,
      "status": "success",
      "citations_count": 6,
      "safety_notes": [],
      "timestamp": "2026-06-04T06:18:52+00:00"
    }
  ]
}
```

## Session Events

`session_events.jsonl` — one JSON object per line:

```
{"type":"session_created","timestamp":"2026-06-04T06:18:17+00:00"}
{"type":"query_started","query":"How does BERT pre-training work?...","timestamp":"..."}
{"type":"retrieval_completed","candidates":20,"top_chunk_id":"chunk-abc123","timestamp":"..."}
{"type":"synthesis_completed","status":"success","fallback_used":false,"citations":6,"timestamp":"..."}
{"type":"turn_recorded","turn":1,"query":"How does BERT pre-training work?...","status":"success","timestamp":"..."}
```

## Answer Packages

Each turn exports a package at:
```
~/.openclaw/workspace/outputs/odl-pdf/odl5d-answer-package-export/<session_id>/<timestamp>_<slug>/
```

Files:
- `answer.json` — synthesis result + metadata
- `answer.md` — rendered answer
- `citations.json` — citations with page_number + bbox
- `evidence_chunks.json` — retrieved chunks
- `retrieval_trace.json` — retrieval trace
- `validation_report.json` — validation results
- `ANSWER_REPORT.md` — human-readable report

## Context Injection Rule

When resuming a session, prior turns' queries and answers are injected into the synthesis prompt as **conversation context only** — NOT as evidence. Evidence for each new turn comes ONLY from the retrieval store.

```
## Conversation History (reference only, NOT evidence)

**Turn 1: Q:** How does BERT pre-training work?
**A:** [summary from answer.json]

---

Current query: What about RoBERTa?
```

## Session State Machine

```
create_session → active
  add_turn → active (turn_count++)
  archive → archived (status=archived, archived=true)
  unarchive → active (status=active, archived=false)
  close → closed (status=closed)
```

## Key Invariants

1. `session_metadata.turn_count` = number of turns in `turns` array
2. Each turn's `answer_package_dir` points to a valid package directory
3. Package count >= turn_count (orphaned packages may exist from failed runs)
4. Archived sessions retain all files — no deletion on archive
5. Multi-turn context is NEVER used as evidence — only retrieval store provides evidence