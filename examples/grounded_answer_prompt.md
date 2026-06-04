# Grounded Answer Prompt Template

## Core Principle
Model generates answers **only** from provided chunks. No free-form fabrication. All citations are injected by the wrapper, not invented by the model.

## Prompt Structure

```
Answer the query using ONLY the chunks provided below. Do NOT invent or reference any information not contained in these chunks. Do NOT fabricate citation IDs.

Query: "USER_QUERY_HERE"

Provided Chunks:
[0] Chunk: chunk-abc123
    Doc: doc_id
    Heading: section/subsection
    Pages: [3, 4]
    Text: Lorem ipsum dolor sit amet...
    Citations:
      Citation[cite-xxx]: page=3, bbox=[x0,y0,x1,y1]

[1] Chunk: chunk-def456
    ...

Output STRICTLY this JSON format (no explanation, no preamble, no markdown fences):
{
  "answer": "A comprehensive answer to the query using only the provided chunks. Cite specific chunk_ids in your answer text like [chunk-id].",
  "citations_used": [
    {"chunk_id": "chunk-abc123", "page": 3, "reason": "States that attention mechanisms..."},
    ...
  ],
  "reasoning_chains": [
    {"chunk_id": "chunk-abc123", "step": "The chunk explains X which directly answers the query", "supports": true},
    {"chunk_id": "chunk-def456", "step": "The chunk provides additional context", "supports": true}
  ],
  "confidence": "high|medium|low",
  "answer_page_span": {"start_page": 3, "end_page": 7}
}
```

## Field Descriptions

### answer
- Must use information **only** from the provided chunks
- Cite chunk_ids in the answer text like `[chunk-id]`
- Be specific and factual
- If chunks don't fully answer, say so explicitly

### citations_used
- List ALL chunk_ids you referenced
- Include page number from chunk metadata
- Include a brief reason for citing this chunk

### reasoning_chains
- Show how each chunk contributes to the answer
- `supports: true` means the chunk helps answer the query
- `supports: false` means the chunk was considered but not helpful

### confidence
- `high`: Chunks fully and directly answer the query
- `medium`: Chunks partially answer the query, some information is missing
- `low`: Chunks don't adequately answer the query, significant information is missing

### answer_page_span
- Page range covered by all chunks used in the answer
- Must be valid page numbers from the chunk metadata

## Safety Rules

1. **NEVER** invent or fabricate citation IDs
2. **NEVER** reference information not in the provided chunks
3. **NEVER** use page numbers not in the chunk metadata
4. **ALWAYS** output valid JSON only (no markdown fences, no preamble)
5. If information is insufficient, say so and set confidence to "low"

## Example

**Query:** "What is the role of attention in transformers?"

**Answer JSON:**
```json
{
  "answer": "Attention mechanisms [chunk-abc123] allow each position in a sequence to attend to all positions in the previous layer, computing a weighted sum of values where weights are determined by the compatibility between query and key representations. This enables flexible dependency建模 regardless of distance. Multi-head attention [chunk-def456] runs this process in parallel with multiple attention heads, each learning different aspects of the relationships.",
  "citations_used": [
    {"chunk_id": "chunk-abc123", "page": 5, "reason": "Defines scaled dot-product attention and explains query-key-value formulation"},
    {"chunk_id": "chunk-def456", "page": 6, "reason": "Describes multi-head attention with 8 parallel attention heads"}
  ],
  "reasoning_chains": [
    {"chunk_id": "chunk-abc123", "step": "Defines the core attention computation", "supports": true},
    {"chunk_id": "chunk-def456", "step": "Extends to multi-head version", "supports": true}
  ],
  "confidence": "high",
  "answer_page_span": {"start_page": 5, "end_page": 6}
}
```