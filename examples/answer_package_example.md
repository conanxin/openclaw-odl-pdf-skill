# Answer Package Example (ODL-5D)

Example output from `answer_pdf_query.py` for the query: *"What is the role of attention in transformer models?"*

## Query

```
What is the role of attention in transformer models?
```

## answer.json

```json
{
  "query": "What is the role of attention in transformer models?",
  "answer_md": "Attention is the core mechanism in transformer models that allows each position to attend to all positions in the sequence. Unlike recurrent networks that process tokens sequentially, attention computes a weighted sum of all token representations in parallel, enabling direct dependencies regardless of distance. The key components are:\n\n- **Query (Q)**: representation of the current token seeking information\n- **Key (K)**: representation used to determine relevance to queries\n- **Value (V)**: the actual information to be aggregated\n\nThe output is computed as `Attention(Q, K, V) = softmax(QK^T / sqrt(d_k)) V` [C1]. This allows the model to dynamically weight different parts of the input based on their relevance to the current query.\n\nMulti-head attention runs this mechanism in parallel across multiple learned linear projections, allowing the model to attend to different representation subspaces simultaneously [C2].",
  "mode": "keyword_boost_rerank",
  "model_used": true,
  "fallback_used": false,
  "status": "success",
  "evidence_chunk_ids": [
    "chunk-38d31b",
    "chunk-91a2c4",
    "chunk-f7cf76"
  ],
  "citation_labels": ["C1", "C2", "C3", "C4"],
  "unsupported_claims": [],
  "invalid_citations": [],
  "safety_notes": [],
  "generated_at": "2026-06-04T12:00:00Z"
}
```

## citations.json

```json
[
  {
    "citation_label": "C1",
    "citation_id": "cit-001-003",
    "chunk_id": "chunk-38d31b",
    "page_number": 3,
    "bbox": [[0.15, 0.22], [0.85, 0.45]],
    "text_preview": "The attention mechanism allows each token to attend to all other tokens..."
  },
  {
    "citation_label": "C2",
    "citation_id": "cit-001-004",
    "chunk_id": "chunk-91a2c4",
    "page_number": 4,
    "bbox": [[0.1, 0.3], [0.9, 0.6]],
    "text_preview": "Multi-head attention runs h parallel attention layers..."
  },
  {
    "citation_label": "C3",
    "citation_id": "cit-002-007",
    "chunk_id": "chunk-f7cf76",
    "page_number": 7,
    "bbox": [[0.12, 0.15], [0.88, 0.72]],
    "text_preview": "Scaling laws for neural language models show..."
  }
]
```

## evidence_chunks.json

```json
[
  {
    "chunk_id": "chunk-38d31b",
    "doc_id": "doc-arxiv-1706-ATTENTION",
    "page_numbers": [3, 4],
    "heading_path": ["Attention Is All You Need", "3.2 Attention"],
    "element_types": ["paragraph"],
    "score_total": 0.947,
    "boost_reasons": ["query_hits_5*1.2", "heading_match+3*1.4"]
  },
  {
    "chunk_id": "chunk-91a2c4",
    "doc_id": "doc-arxiv-1706-ATTENTION",
    "page_numbers": [4, 5],
    "heading_path": ["Attention Is All You Need", "3.2 Attention"],
    "element_types": ["paragraph"],
    "score_total": 0.891,
    "boost_reasons": ["query_hits_4*1.2"]
  },
  {
    "chunk_id": "chunk-f7cf76",
    "doc_id": "doc-arxiv-2005-CHILDEBERT",
    "page_numbers": [7],
    "heading_path": ["Scaling Laws", "Abstract"],
    "element_types": ["paragraph"],
    "score_total": 0.634,
    "boost_reasons": ["doc_boost_architectural*1.4"]
  }
]
```

## retrieval_trace.json

```json
{
  "query": "What is the role of attention in transformer models?",
  "retrieval_mode": "keyword_boost_rerank",
  "candidate_k": 20,
  "top_k": 6,
  "candidates_returned": 6,
  "top_chunk_ids": [
    "chunk-38d31b",
    "chunk-91a2c4",
    "chunk-f7cf76",
    "chunk-269e44",
    "chunk-334d29"
  ],
  "rerank_applied": true
}
```

## ANSWER_REPORT.md (rendered)

```markdown
# Answer Report

**Query:** What is the role of attention in transformer models?
**Status:** success
**Model used:** true | **Fallback used:** false
**Generated:** 2026-06-04T12:00:00Z

---

## Answer

Attention is the core mechanism in transformer models that allows each position to attend to all positions in the sequence...

## Citations

| Label | Citation ID | Page | Chunk |
|-------|------------|------|-------|
| C1 | cit-001-003 | 3 | chunk-38d31b |
| C2 | cit-001-004 | 4 | chunk-91a2c4 |
| C3 | cit-002-007 | 7 | chunk-f7cf76 |

## Validation

- **All checks passed:** true
- **Checks:** 10/10 passed
- **Warnings:** 0

## Retrieval Trace

- **Mode:** keyword_boost_rerank
- **Candidates returned:** 6
- **Top chunk:** chunk-38d31b
```