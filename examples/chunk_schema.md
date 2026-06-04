# Chunk Schema

## Output File

`chunks.jsonl` — one JSON object per line (JSONL)

## Fields

| Field | Type | Description |
|-------|------|-------------|
| `chunk_id` | string | Unique chunk identifier, e.g. `chunk-a1b2c3` |
| `text` | string | The chunk text content (may contain multiple elements) |
| `doc_id` | string | Document ID from batch manifest |
| `element_types` | list[string] | Element types contained, e.g. `["paragraph", "heading"]` |
| `page_numbers` | list[int] | Sorted unique page numbers this chunk spans |
| `bbox_list` | list[list[float]] | List of bounding boxes, each `[x0, y0, x1, y1]` |
| `source_pdf` | string | Absolute path to source PDF |
| `char_count` | int | Character count of `text` |
| `token_estimate` | int | Rough token estimate (char_count / 4) |
| `heading_path` | string | Path of enclosing headings, e.g. `Doctitle: Title > Subtitle` |
| `table_refs` | list[string] | Table IDs referenced in this chunk, e.g. `["table-5"]` |
| `citation_ids` | list[string] | Citation IDs that cite elements in this chunk |

## Example Chunk

```json
{
  "chunk_id": "chunk-a1b2c3",
  "text": "Executive Summary\n\nThis report provides an overview of system performance.",
  "doc_id": "sample_odl3a_report",
  "element_types": ["heading", "paragraph"],
  "page_numbers": [1],
  "bbox_list": [[50.0, 700.0, 400.0, 720.0], [50.0, 650.0, 450.0, 680.0]],
  "source_pdf": "<OPENCLAW_WORKSPACE>/tools/opendataloader-pdf/inputs/sample_odl3a_report.pdf",
  "char_count": 87,
  "token_estimate": 22,
  "heading_path": "Doctitle: Quarterly Technical Report > Subtitle: Executive Summary",
  "table_refs": [],
  "citation_ids": ["cite-sample_odl3a_report-1", "cite-sample_odl3a_report-2"]
}
```

## Chunking Strategy

1. Walk `kids[]` elements in reading order
2. Accumulate elements until `chunk_size` chars would be exceeded
3. **Never split a table row** — entire row stays together
4. If a table exceeds `chunk_size`, split by row groups
5. If a single paragraph exceeds `chunk_size`, split at sentence boundaries
6. Overlap windows keep context across chunk boundaries (configurable `overlap` chars)

## Token Estimate

`token_estimate = max(1, char_count // 4)`

This is a rough heuristic; actual tokenizers may vary.

## Page Number Handling

- `page_numbers` is a **sorted unique list** — a chunk spanning pages 1, 1, 2, 3 would be `[1, 2, 3]`
- Empty list `[]` if no page info available