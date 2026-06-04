# Answer Package Schema (ODL-5D)

Standard format for exported answer packages from the odl-pdf skill.

## Directory Structure

Each answer package is stored in a timestamped subdirectory:

```
<output-dir>/<timestamp>_<safe_query_slug>/
├── answer.json           — Core answer + metadata
├── answer.md             — Markdown summary of answer
├── citations.json        — All resolved citations
├── evidence_chunks.json  — Evidence chunk metadata
├── retrieval_trace.json — Retrieval parameters and trace
├── validation_report.json — Validation results
└── logs/                — (reserved for future use)
```

## Files

### answer.json

```json
{
  "query": "What is attention in transformer models?",
  "answer_md": "Attention is a mechanism that allows each token to attend to all other tokens...",
  "mode": "keyword_boost_rerank",
  "model_used": true,
  "fallback_used": false,
  "status": "success",
  "evidence_chunk_ids": [
    "chunk-abc123",
    "chunk-def456"
  ],
  "citation_labels": ["C1", "C2"],
  "unsupported_claims": [],
  "invalid_citations": [],
  "safety_notes": [],
  "generated_at": "2026-06-04T12:00:00Z"
}
```

**Required fields:** `query`, `answer_md`, `status`, `generated_at`

### citations.json

```json
[
  {
    "citation_label": "C1",
    "citation_id": "cit-001-001",
    "chunk_id": "chunk-abc123",
    "page_number": 3,
    "bbox": [[0.1, 0.2], [0.5, 0.8]],
    "text_preview": "The attention mechanism uses query-key-value..."
  }
]
```

**Required fields:** `citation_label`, `citation_id`, `chunk_id`, `page_number`

### evidence_chunks.json

```json
[
  {
    "chunk_id": "chunk-abc123",
    "doc_id": "doc-arxiv-1706",
    "page_numbers": [3, 4],
    "heading_path": ["Transformer", "Attention"],
    "element_types": ["paragraph"],
    "score_total": 0.823,
    "boost_reasons": ["query_hits_4*1.2", "heading_match+2*1.4"]
  }
]
```

**Required fields:** `chunk_id`, `doc_id`, `page_numbers`

### retrieval_trace.json

```json
{
  "query": "What is attention?",
  "retrieval_mode": "keyword_boost_rerank",
  "candidate_k": 20,
  "top_k": 6,
  "candidates_returned": 6,
  "top_chunk_ids": ["chunk-abc123", "chunk-def456"],
  "rerank_applied": true
}
```

**Required fields:** `query`, `retrieval_mode`, `candidates_returned`

### validation_report.json

See `validate_grounded_answer.py` output format.

## Modes

| Mode | Description |
|------|-------------|
| `keyword_only` | Pure keyword FTS5/BM25 retrieval |
| `keyword_boost` | Keyword + metadata boost (element type, heading match, etc.) |
| `keyword_boost_rerank` | Keyword + boost + optional safe model rerank (recommended) |

## Status Values

| Status | Meaning |
|--------|---------|
| `success` | Model synthesized a valid answer |
| `no_text_block` | Model returned thinking-only response → fallback used |
| `model_call_failed` | Network/timeout error → fallback used |
| `no_candidates` | No retrieval candidates found |
| `extractive_fallback` | Pure extractive mode (use_model=false) |