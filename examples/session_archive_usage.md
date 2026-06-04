# Session Archive Usage

## Overview

`session_archive.py` provides archive/unarchive operations. Archiving a session marks it as inactive but **never deletes any files**.

## Archive a Session

```bash
python3 session_archive.py archive --session-id session-20260604-061817-26c78f
```

Effect:
- Sets `session_metadata.archived = true`
- Sets `session_metadata.status = "archived"`
- Sets `session_metadata.archived_at` timestamp
- Updates `session_index.json`

## Unarchive a Session

```bash
python3 session_archive.py unarchive --session-id session-20260604-061817-26c78f
```

Effect:
- Sets `session_metadata.archived = false`
- Sets `session_metadata.status = "active"`
- Sets `session_metadata.unarchived_at` timestamp
- Updates `session_index.json`

## List Archived Sessions

```bash
python3 session_archive.py list-archived
```

Output:
```
Archived sessions: 2

SESSION_ID                                    STATUS     ARCHIVED_AT              TURN_COUNT  LAST_QUERY
------------------------------------------------------------------------------------------------------------------------
session-20260604-061714-710a7a                archived   2026-06-04T07:10:00+00:00  0           Untitled Session
session-20260604-061617-6e070f                archived   2026-06-04T07:10:05+00:00  0           Untitled Session
```

## Check Archive Status

```bash
python3 session_archive.py status --session-id session-20260604-061817-26c78f
```

Output:
```
Session: session-20260604-061817-26c78f
  archived:   True
  status:     archived
  archived_at: 2026-06-04T07:10:00+00:00
```

## Session Index Behavior

`session_index.py list` by default shows only **active** (non-archived) sessions:

```bash
python3 session_index.py list
```

To include archived sessions:

```bash
python3 session_index.py list --include-archived
```

## Safety Properties

1. **No file deletion**: Archive and unarchive only modify metadata files (`session_metadata.json` and `session_index.json`)
2. **No package deletion**: Answer packages remain intact and valid after archival
3. **Reversible**: Unarchive restores session to active state with full integrity
4. **Idempotent**: Archiving an already-archived session is a no-op (returns 0)

## Use Cases

- **Research review**: Archive sessions from completed research cycles
- **Cleanup without deletion**: Mark old sessions as inactive without losing data
- **Session segmentation**: Separate experimental sessions from production sessions