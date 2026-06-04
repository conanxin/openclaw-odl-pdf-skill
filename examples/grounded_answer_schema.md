# Grounded Answer Schema

## JSON Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["answer", "citations_used", "reasoning_chains", "confidence", "answer_page_span"],
  "properties": {
    "answer": {
      "type": "string",
      "minLength": 10,
      "description": "The synthesized answer using only provided chunks. Must cite chunk_ids like [chunk-id]."
    },
    "citations_used": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["chunk_id", "page"],
        "properties": {
          "chunk_id": {
            "type": "string",
            "pattern": "^chunk-[a-f0-9]+$",
            "description": "Must match a chunk_id from the provided candidates"
          },
          "page": {
            "type": "integer",
            "minimum": 1,
            "description": "Page number from the chunk's page_numbers metadata"
          },
          "reason": {
            "type": "string",
            "minLength": 5,
            "description": "Brief explanation of what this chunk contributes"
          }
        }
      }
    },
    "reasoning_chains": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["chunk_id", "step", "supports"],
        "properties": {
          "chunk_id": {
            "type": "string",
            "pattern": "^chunk-[a-f0-9]+$"
          },
          "step": {
            "type": "string",
            "minLength": 10
          },
          "supports": {
            "type": "boolean"
          }
        }
      }
    },
    "confidence": {
      "type": "string",
      "enum": ["high", "medium", "low"],
      "description": "How well the chunks answer the query"
    },
    "answer_page_span": {
      "type": "object",
      "properties": {
        "start_page": {
          "type": ["integer", "null"],
          "minimum": 1
        },
        "end_page": {
          "type": ["integer", "null"],
          "minimum": 1
        }
      }
    }
  }
}
```

## Validation Rules

1. `citations_used[].chunk_id` must exist in the provided candidate chunks
2. `citations_used[].page` must be in the chunk's `page_numbers` list
3. `answer` must contain at least one chunk_id reference
4. `reasoning_chains` must have at least one entry if `citations_used` is non-empty
5. `confidence` must be one of: `high`, `medium`, `low`
6. `answer_page_span.end_page >= answer_page_span.start_page` when both are non-null

## Audit Requirements

For each answer, the audit log must record:
- Timestamp
- Query
- Candidates used (chunk_ids)
- Raw model response (text block only, not thinking)
- Parsed JSON
- Validation results
- Whether any citations were filtered for being invalid