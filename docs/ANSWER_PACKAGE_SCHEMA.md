# Answer Package Schema

## Overview

An **Answer Package** is the output of a single query turn. It contains the structured answer, citations, evidence chunks, retrieval trace, and validation report.

## Directory Structure

```
<timestamp>_<query_slug>/
├── answer.json              # Required: structured answer
├── answer.md                 # Required: human-readable answer (markdown)
├── ANSWER_REPORT.md          # Required: full report with citations inline
├── citations.json           # Required: citation table
├── evidence_chunks.json     # Required: source chunks used
├── retrieval_trace.json     # Optional: retrieval debug info
└── validation_report.json   # Required: completeness check
```

## answer.json

```json
{
  "version": "1.0",
  "query": "What specific pre-training tasks does BERT use?",
  "answer_text": "BERT uses two pre-training tasks: ...",
  "answer_type": "synthesis",
  "model_used": "<OPENCLAW_CONFIGURED_MODEL>",
  "num_citations": 5,
  "num_evidence_chunks": 3,
  "timestamp": "2026-06-04T06:25:56.123456+00:00",
  "session_id": "session-example-001",
  "turn_number": 1,
  "citation_ids": ["c_001", "c_002", "c_003", "c_004", "c_005"]
}
```

**Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `version` | string | Schema version (currently "1.0") |
| `query` | string | Original user query |
| `answer_text` | string | Raw answer text from model |
| `answer_type` | string | "synthesis", "extractive_fallback", or "keyword_fallback" |
| `model_used` | string | Model ID used (placeholder in open source) |
| `num_citations` | int | Number of citations in answer |
| `num_evidence_chunks` | int | Number of evidence chunks retrieved |
| `timestamp` | string | ISO 8601 timestamp |
| `session_id` | string | Session ID |
| `turn_number` | int | Turn number within session |
| `citation_ids` | array[string] | List of citation IDs used |

## answer.md

Markdown-formatted answer with inline citation markers.

```markdown
# Q: What specific pre-training tasks does BERT use?

BERT uses two pre-training tasks: **Masked Language Modeling (MLM)** and **Next Sentence Prediction (NSP)**.

## Masked Language Modeling (MLM)

BERT randomly masks [~15%] of input tokens and predicts the original vocabulary [c_001]. This allows the model to understand context from both left and right [c_002].

## Next Sentence Prediction (NSP)

BERT predicts whether a given sentence pair has the correct ordering [c_003]. The input is [CLS] A [SEP] B [SEP], and the model predicts whether B follows A [c_004].

...
```

**Citation format:** `[c_XXX]` inline markers, where `XXX` is the `citation_id`.

## ANSWER_REPORT.md

Full human-readable report combining answer and citations in one document.

```markdown
# Answer Report

**Query:** What specific pre-training tasks does BERT use?
**Timestamp:** 2026-06-04T06:25:56+00:00
**Session:** session-example-001
**Turn:** 1

---

## Answer

BERT uses two pre-training tasks: ...

## Citations

| ID | Page | Label | Text |
|----|------|-------|------|
| c_001 | 3 | Paragraph 1 | "...masked language modeling..." |
| c_002 | 3 | Paragraph 2 | "...bidirectional context..." |

## Evidence Summary

3 chunks retrieved from retrieval store.
```

## citations.json

```json
{
  "version": "1.0",
  "citations": [
    {
      "citation_id": "c_001",
      "page_number": 3,
      "bbox": [38.5, 410.2, 554.7, 450.0],
      "label": "Paragraph 1",
      "text": "...masked language modeling...",
      "doc_id": "my-document",
      "chunk_id": "chunk_001"
    },
    {
      "citation_id": "c_002",
      "page_number": 3,
      "bbox": [38.5, 370.0, 554.7, 405.0],
      "label": "Paragraph 2",
      "text": "...bidirectional context...",
      "doc_id": "my-document",
      "chunk_id": "chunk_002"
    }
  ]
}
```

**Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `citation_id` | string | Unique citation ID (e.g., "c_001") |
| `page_number` | int | Page number in source PDF (1-indexed) |
| `bbox` | array[float] | Bounding box [x0, y0, x1, y1] in PDF points |
| `label` | string | Semantic label (Paragraph, Table, Figure, etc.) |
| `text` | string | Citation text snippet |
| `doc_id` | string | Document ID in retrieval store |
| `chunk_id` | string | Chunk ID in retrieval store |

## evidence_chunks.json

```json
{
  "version": "1.0",
  "chunks": [
    {
      "chunk_id": "chunk_001",
      "doc_id": "my-document",
      "text": "...full chunk text...",
      "page_number": 3,
      "element_type": "paragraph",
      "chunk_index": 0,
      "num_tokens_approx": 150
    },
    {
      "chunk_id": "chunk_002",
      "doc_id": "my-document",
      "text": "...full chunk text...",
      "page_number": 3,
      "element_type": "paragraph",
      "chunk_index": 1,
      "num_tokens_approx": 140
    }
  ]
}
```

## validation_report.json

```json
{
  "version": "1.0",
  "overall_status": "PASS",
  "checks": [
    {"check": "answer_json_exists", "status": "PASS"},
    {"check": "answer_text_not_empty", "status": "PASS"},
    {"check": "citations_array_not_empty", "status": "PASS"},
    {"check": "all_citation_ids_resolved", "status": "PASS"},
    {"check": "page_numbers_in_range", "status": "PASS"},
    {"check": "bboxes_valid", "status": "PASS"},
    {"check": "evidence_chunks_match_citations", "status": "PASS"}
  ],
  "num_checks": 7,
  "passed": 7,
  "failed": 0,
  "skipped": 0
}
```

## Answer Type Values

| Value | Description |
|-------|-------------|
| `synthesis` | Model synthesized a novel answer from evidence |
| `extractive_fallback` | Model returned no citations; keyword extraction used |
| `keyword_fallback` | Keyword-based answer (low-confidence fallback) |

## Notes

- `bbox` coordinates are in PDF point units (72 points = 1 inch)
- `bbox` format: `[x0, y0, x1, y1]` where y0 is from bottom
- Page numbers are 1-indexed (first page = 1)
- Citation IDs are zero-padded: `c_001`, `c_002`, ..., `c_999`
- For `extract` answer type, the fallback system generates citations from keyword overlap
