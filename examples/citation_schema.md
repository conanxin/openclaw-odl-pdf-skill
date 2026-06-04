# Citation Schema

## Output File

`citations.jsonl` — one JSON object per line (JSONL)

## Fields

| Field | Type | Description |
|-------|------|-------------|
| `citation_id` | string | Unique ID, e.g. `cite-doc_id-element_id` |
| `doc_id` | string | Document ID |
| `source_pdf` | string | Absolute path to source PDF |
| `page_number` | int\|null | Page number where this element appears |
| `bbox` | list[float]\|null | Bounding box `[x0, y0, x1, y1]` or null if unavailable |
| `element_type` | string | Element type: `heading`, `paragraph`, `table`, `table row`, `table cell`, `caption`, etc. |
| `element_index` | int | Index of this element in the `kids[]` array |
| `element_id` | int\|string | Element's original ID from ODL JSON |
| `text_preview` | string | First 80 chars of text, truncated with `...` |
| `full_text` | string | Complete element text |
| `chunk_ids` | list[string] | IDs of chunks that contain this element's text |
| `has_bbox` | bool | Whether `bbox` is non-null |

## Example Citations

```json
{
  "citation_id": "cite-sample_odl3a_report-3",
  "doc_id": "sample_odl3a_report",
  "source_pdf": "<OPENCLAW_WORKSPACE>/tools/opendataloader-pdf/inputs/sample_odl3a_report.pdf",
  "page_number": 1,
  "bbox": [50.0, 700.0, 400.0, 720.0],
  "element_type": "heading",
  "element_index": 2,
  "element_id": 3,
  "text_preview": "1. Executive Summary...",
  "full_text": "1. Executive Summary",
  "chunk_ids": ["chunk-a1b2c3"],
  "has_bbox": true
}
```

```json
{
  "citation_id": "cite-sample_odl3a_report-4",
  "doc_id": "sample_odl3a_report",
  "source_pdf": "<OPENCLAW_WORKSPACE>/tools/opendataloader-pdf/inputs/sample_odl3a_report.pdf",
  "page_number": 1,
  "bbox": null,
  "element_type": "paragraph",
  "element_index": 3,
  "element_id": 4,
  "text_preview": "This report provides an overview of system performance across all deployed...",
  "full_text": "This report provides an overview of system performance across all deployed nodes.",
  "chunk_ids": ["chunk-a1b2c3", "chunk-d4e5f6"],
  "has_bbox": false
}
```

## Citation- Chunk Relationship

- One element → one citation
- One element may appear in multiple chunks (text overlaps across chunk boundaries)
- `chunk_ids` in citation = all chunks that contain this element's text
- `citation_ids` in chunk = all citations whose elements appear in that chunk

## Use Cases

### Citation-Backed RAG

When a chunk is retrieved, its `citation_ids` point to the exact source elements.
Use `citation_ids` to:
- Show inline citations in generated responses
- Link back to exact PDF locations
- Display source snippets with page numbers and bounding boxes

### Source Verification

Before attributing a claim to a document, verify the cited element's:
- `page_number` confirms the location
- `bbox` enables highlight rendering
- `text_preview` enables quick human verification
- `full_text` enables exact quote extraction