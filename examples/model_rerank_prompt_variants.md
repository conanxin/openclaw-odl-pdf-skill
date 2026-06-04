# Model Rerank Prompt Variants

## Variant A — Strict JSON

**Goal:** Maximize JSON parse success by being explicit that no text except JSON is allowed.

### Prompt

```
Score each chunk's relevance to the query: "What is the role of attention in transformer models?"

Chunk list:
[0] chunk_id=chunk-38d31b doc=attention_is_all_you_need pages=[10, 11, 12, 13, 14, 15] text="the attention function can be written as"
[1] chunk_id=chunk-cca371 doc=attention_is_all_you_need pages=[5, 6, 7, 8, 9] text="In addition to attention sub-layers, each of the layers"
...

OUTPUT ONLY THIS JSON. NO explanation. NO preamble. NO text before or after.
{"query": "...", "ranked_results": [{"chunk_id": "chunk_id_here", "relevance_score": 0-100, "reason": "brief"}]}

Rules:
- Score 0-100 based on relevance
- Use EXACT chunk_ids from the list above
- Include ALL 20 chunks even if score is 0
- "reason" max 20 characters
- Output ONLY the JSON
```

### Expected behavior
- Model returns only JSON in text block
- No thinking block or thinking block ignored by adapter
- Candidate-k=20

### Notes
- This is the closest to what query_model_rerank.py currently does
- Success rate: ~50% in baseline ODL-5B

---

## Variant B — Compact

**Goal:** Reduce task complexity by lowering candidate count and shortening previews.

### Prompt

```
Query: "What is the role of attention in transformer models?"

Candidates:
[0] chunk_id=chunk-38d31b doc=attention_is_all_you_need pages=[10, 11, 12, 13, 14, 15] preview="the attention function can be written as"
[1] chunk_id=chunk-cca371 doc=attention_is_all_you_need pages=[5, 6, 7, 8, 9] preview="In addition to attention sub-layers"
[2] chunk_id=chunk-b31b57 doc=bert_pre_training pages=[12, 13, 14] preview="abest = IsNext Input = [CLS] the man"

JSON ONLY:
{"query": "...", "ranked_results": [{"chunk_id": "...", "relevance_score": 0-100, "reason": "..."}]}

Include all 8 chunks. Use exact chunk_ids.
```

### Expected behavior
- Fewer candidates = less analysis = smaller thinking block
- Candidate-k=8
- Shortened previews (200 chars vs 300)

### Notes
- Hypothesis: smaller thinking block → more likely to produce text block with JSON
- Reduces token usage but may lower reranking quality

---

## Variant C — Score Table

**Goal:** Constrain output space with enumerated reason_code to reduce freeform text.

### Prompt

```
Rate relevance of each chunk to query: "What is the role of attention in transformer models?"

Chunk | Doc | Preview:
chunk-38d31b | attention_is_all_you_need | the attention function can be written as
chunk-cca371 | attention_is_all_you_need | In addition to attention sub-layers
chunk-b31b57 | bert_pre_training | abest = IsNext Input = [CLS] the man

Return ONLY valid JSON:
{"ranked_results": [{"chunk_id": "...", "relevance_score": 0, "reason_code": "direct|partial|weak|irrelevant"}]}

Include all 20 chunks. reason_code must be: direct, partial, weak, or irrelevant.
```

### Expected behavior
- reason_code is enum — no free text generation
- Simpler structured output
- model_reason field becomes reason_code

### Notes
- Reason codes map: 80-100=direct, 50-79=partial, 20-49=weak, 0-19=irrelevant
- More machine-readable output