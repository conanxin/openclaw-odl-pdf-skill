# Model Rerank Output Schema

## Output Files

### `model_rerank_results.json`
Full reranked result set for a single query.

```json
{
  "query": "What is the role of attention in transformer models?",
  "timestamp": "2026-06-03T13:30:00Z",
  "model_provider": "openclaw-configured",
  "model_id": "MiniMax-M2.7",
  "candidate_k": 20,
  "top_k": 5,
  "results": [
    {
      "rank": 1,
      "chunk_id": "chunk-ede293",
      "doc_id": "attention_is_all_you_need",
      "score_keyword": 2.0,
      "score_model": 95,
      "model_reason": "direct attention topic",
      "keyword_rank": 1,
      "text_preview": "9: 3.2 Attention > 9: 3.2.1 Scaled Dot-Product Attention...",
      "page_numbers": [1, 2, 3, 4, 5],
      "source_pdf": "attention_is_all_you_need.pdf",
      "citation_ids": ["cite-...", "..."],
      "citations": [
        {
          "citation_id": "cite-attention_is_all_you_need-1",
          "page_number": 2,
          "bbox": [108.0, 705.96, 190.814, 721.514],
          "element_type": "heading",
          "text_preview": "1 Introduction"
        }
      ]
    }
  ]
}
```

---

## Validation Rules

### Chunk ID
- Must exist in `retrieval_store.sqlite` chunks table
- No invented chunk_ids

### Citation IDs
- Must exist in `retrieval_store.sqlite` citations table
- Resolved citations must have page_number and bbox

### Score Range
- `score_keyword`: float, ≥ 0
- `score_model`: integer 0-100

### model_reason
- Required string, max 100 chars
- Never empty for successful rerank

---

## Validation Checklist

- [ ] JSON is valid
- [ ] All chunk_ids exist in store
- [ ] All citation_ids exist in store
- [ ] All citations have page_number and bbox
- [ ] model_reason present for all results
- [ ] No secret/token/API key in output
- [ ] No invented data

---

## Build Command

```bash
python3 scripts/query_model_rerank.py \
  --retrieval-store ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite \
  --query "What is the role of attention in transformer models?" \
  --candidate-k 20 \
  --top-k 5 \
  --output-json ~/.openclaw/workspace/outputs/odl-pdf/odl5b-model-rerank/q_attention.json \
  --output-md ~/.openclaw/workspace/outputs/odl-pdf/odl5b-model-rerank/q_attention.md
```