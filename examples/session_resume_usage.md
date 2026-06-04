# Session Resume Usage

## Overview

`session_resume.py` adds a new query turn to an existing session. Prior turns are injected as conversation context (NOT evidence).

## Basic Usage

```bash
python3 session_resume.py \
  --session-id session-20260604-061817-26c78f \
  --query "What are the differences between BERT and RoBERTa?" \
  --retrieval-store ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite \
  --mode keyword_boost_rerank \
  --use-model true
```

## With Context Injection

```bash
python3 session_resume.py \
  --session-id session-20260604-061817-26c78f \
  --query "How does the NSP task work in BERT?" \
  --retrieval-store ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite \
  --mode keyword_boost_rerank \
  --use-model true \
  --context-turns 2
```

Injects the last 2 turns' queries and answer summaries as conversation history in the synthesis prompt.

## Output

```
[ODL-5F:1/5] Retrieving candidates (evidence from retrieval_store only)...
      candidates: 6 | top→chunk-f69955
      rerank: applied | top→chunk-f69955

[ODL-5F:2/5] Synthesizing grounded answer...
      status: success
      model_used: True | fallback: False
      citations: 3

[ODL-5F:3/5] Exporting answer package...
      validation: PASS (16/16 checks)

[ODL-5F:5/5] Updating session metadata...

============================================================
ODL-5F SESSION RESUME — COMPLETE
============================================================
  Session: session-20260604-061817-26c78f
  Turn: 4
  Query: What are the differences between BERT and RoBERTa?
  Status: success
  Citations: 3
  Validation: PASS
  Output: <OPENCLAW_WORKSPACE>/outputs/odl-pdf/odl5d-answer-package-export/session-20260604-061817-26c78f/20260604_065728_...
  Context injection: 2 turns (synthesis prompt only, NOT evidence)
```

## Context Injection Behavior

**Prior turns' answers are NOT used as evidence.** They appear only in the synthesis prompt:

```
## Conversation History (reference only, NOT evidence)

**Turn 1: Q:** How does BERT pre-training work?
**A:** BERT uses a bidirectional transformer encoder trained on two tasks...

---

Current query: What are the differences between BERT and RoBERTa?
```

The retrieval step for each new turn searches ONLY the retrieval store — never prior answers.

## Creating a New Session

Sessions are created via `session_store.py`:

```bash
python3 session_store.py create \
  --session-id my-new-session \
  --retrieval-store ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite \
  --mode-default keyword_boost_rerank
```

Then immediately resume:

```bash
python3 session_resume.py \
  --session-id my-new-session \
  --query "First question..." \
  ...
```

## Session Index After Resume

After a resume, rebuild the index to reflect the updated session:

```bash
python3 session_index.py rebuild
```