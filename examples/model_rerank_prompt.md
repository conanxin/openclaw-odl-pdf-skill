# Model Rerank Prompt Schema

## Overview

ODL-5B uses an OpenClaw-configured LLM (MiniMax-M2.7) to rerank keyword retrieval candidates. The LLM acts as a relevance scorer — not as a question answerer.

---

## Prompt Structure

### System Instruction
```
You are a relevance scorer for a RAG system.
```

### Query
```
Given the query: "{query}"
```

### Candidates
```
And the following candidate chunks from a retrieval store:

[{index}] chunk_id={id} doc={doc} pages={pages} text="{preview}"
...
```

### Output Instruction
```
Your task: Score each chunk's relevance to the query on a scale of 0-100.
Return ONLY a valid JSON object with no additional text:
{
  "query": "{query}",
  "ranked_results": [
    {"chunk_id": "...", "relevance_score": 0-100, "reason": "..."},
    ...
  ]
}
```

### Rules
```
Rules:
- Only score chunks that are genuinely relevant to the query
- Lower scores for chunks with weak or tangential evidence
- Do NOT invent chunk_ids — use only the chunk_ids from the candidates above
- Do NOT modify chunk text
- Do NOT add fake page numbers or bboxes
- "reason" should be brief (under 30 chars)
- Include ALL candidates in ranked_results, even those with score 0
```

---

## Example

**Query:** "What is the role of attention in transformer models?"

**Candidates:**
```
[0] chunk_id=chunk-ede293 doc=attention_is_all_you_need pages=[1,2,3,4,5] text="9: 3.2 Attention > 9: 3.2.1 Scaled Dot-Product Attention > 9: 3.2.2 Multi-Head Attention..."
[1] chunk_id=chunk-7bdd99 doc=attention_is_all_you_need pages=[1,2] text="The Transformer follows this encoder-decoder architecture..."
```

**Expected Output:**
```json
{
  "query": "What is the role of attention in transformer models?",
  "ranked_results": [
    {"chunk_id": "chunk-ede293", "relevance_score": 95, "reason": "direct attention topic"},
    {"chunk_id": "chunk-7bdd99", "relevance_score": 75, "reason": "mentions transformer"}
  ]
}
```

---

## Why LLM Reranking?

Keyword scoring (ODL-5A) uses term frequency — it misses:
- Semantic similarity ("attention" ≈ "focus mechanism")
- Context understanding ("BERT pre-training" ≠ random mention)
- Cross-document relevance

LLM scoring captures these by understanding the query and evaluating whether a chunk genuinely addresses it.

---

## Model Used

- **Model:** MiniMax-M2.7 (via OpenClaw config)
- **Provider:** MiniMax API (anthropic-messages format)
- **Temperature:** 0.1 (low, for consistent scoring)
- **Max tokens:** 2048 (enough for JSON output with up to 20 candidates)

---

## Fallback Behavior

If model call fails:
1. Log the error
2. Fall back to keyword-only ranking
3. Mark `model_reason` as "keyword_only"
4. Continue with rerank pipeline — do NOT block on model failure

---

## Output Schema

Each reranked result contains:
- `rank` (int): Final ranked position
- `chunk_id` (str): From store
- `doc_id` (str): From store
- `score_keyword` (float): Original keyword score
- `score_model` (int 0-100): LLM-assigned relevance
- `model_reason` (str): LLM's brief justification
- `text_preview` (str): First 500 chars
- `page_numbers` (list): From store
- `source_pdf` (str): From store
- `citation_ids` (list): From store
- `citations` (list): Resolved with page_number, bbox, element_type, text_preview