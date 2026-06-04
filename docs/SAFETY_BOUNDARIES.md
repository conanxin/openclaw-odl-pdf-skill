# Safety Boundaries — odl-pdf Skill v0.5.0

All scripts in the odl-pdf skill MUST respect these boundaries at all times.

---

## Absolute Rules (Never Violate)

### No New Dependencies
- `pip install`, `uv pip install`, `conda install` — never run during operation
- All capabilities use Python standard library or existing venv packages
- Python standard library only: `tarfile`, `json`, `sqlite3`, `pathlib`, `hashlib`, `datetime`, `subprocess`

### No System Python
- Always use `~/.openclaw/workspace/tools/opendataloader-pdf/venv/bin/python`
- Never use system `python3` or bare `python`
- Wrapper scripts must reference the venv python explicitly

### No Embedding Model Downloads
- Do not download embedding models during operation
- Chunk output is text-only; no vectors generated
- Keyword scoring used as fallback for FTS5 unavailability

### No Vector Database Integration
- No Milvus, Qdrant, Weaviate, Chroma, or similar
- SQLite retrieval store used for all chunk/citation storage
- FTS5 with Python keyword fallback — no external vector DB

### No OpenClaw Model Config Change
- Do not modify `openclaw.json`, `gateway.env`, or any model configuration
- No API key changes, no model overrides

### No Private PDF Auto-Read
- Requires explicit user-provided path
- Refuses paths containing: `/.ssh/`, `/.gnupg/`, `/Browser/`, `/Token/`, `/Credentials/`
- No scanning of user home directory for PDFs

### No PDF Re-parsing
- Existing outputs must NOT be regenerated without explicit user request
- Each phase's outputs are treated as immutable artifacts
- Re-parse only with explicit `--reparse` flag from user

### No ClaimLens Source Code Access
- Skill scripts must not read ClaimLens internal paths
- No copying of ClaimLens logic into skill scripts

### No Cloud/OpenClaw/Node Modification
- No modification of cloud infrastructure
- No agent code changes outside workspace
- No changes to Hermes, 小径, or other external projects

### No git push / commit from Skill Scripts
- Scripts never call `git push`, `git commit`, or any git remote operation
- Snapshotting is done by the human or agent, not by skill scripts

### No Long-Running Server Creation
- All operations are single-shot or batch
- No `http.server`, no Flask, no FastAPI servers
- No background daemon processes

### No cron / systemd Service Creation
- No cron jobs or systemd units created by skill scripts
- Scheduling is handled externally by the human

### No File Deletion Without Explicit User Request
- `session_archive.py` only updates metadata, does NOT delete files
- `session_close.py` only updates metadata, does NOT delete files
- `cleanup_dry_run.py` is DRY-RUN ONLY — `no_delete_performed=true` always
- Orphan detection never deletes, only reports
- Session export never deletes source files

### No Thinking Block Extraction
- Scripts never extract JSON from thinking blocks
- Scripts never read thinking block output files
- No parsing of model `thinking` field content

---

## Operational Rules

### Session State Transitions
```
active → closed (via session_close.py close)
closed → active (via session_close.py reopen --reopen)
active → archived (via session_archive.py archive)
archived → active (via session_archive.py unarchive)
```
Closed sessions can be reopened. Archived sessions can be unarchived. No other transitions.

### Evidence Rule
- Prior turns are NEVER used as evidence in answer synthesis
- Prior turns are injected as prompt context only (for coherence)
- All citations must come from retrieval store chunks, not from prior answers

### Export Safety
- Session export excludes: private PDFs, API keys, retrieval_store.db
- Export manifest includes: sha256 + size_bytes for verification
- Export is a snapshot, not a move — original session remains intact

---

*Safety boundaries defined in ODL-5G. Violations should be reported immediately.*