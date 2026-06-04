# Expected Output Structure

## Standard Job Output Directory

```
~/.openclaw/workspace/outputs/odl-pdf/<job_id>/
├── document.md              # Markdown extraction
├── document.json           # Structured JSON
├── document.html           # HTML extraction
├── extraction_manifest.json # Job metadata
├── VALIDATION_REPORT.md     # Human-readable validation
└── logs/
    └── parse_stdout.txt     # CLI stdout/stderr log
```

## extraction_manifest.json Fields

| Field | Type | Description |
|-------|------|-------------|
| `job_id` | string | Unique job identifier |
| `input_pdf` | string | Absolute path to input PDF |
| `input_size_bytes` | int | File size |
| `tool` | string | Always "opendataloader-pdf" |
| `tool_version` | string | e.g. "2.4.7" |
| `venv_path` | string | Path to venv/bin |
| `parse_command` | string | Full CLI command |
| `output_files` | dict | {format: path} mapping |
| `generated_at` | string | ISO timestamp |
| `sanitize_enabled` | bool | Sanitization flag |
| `hybrid_enabled` | bool | Always false in ODL-2 |
| `ocr_enabled` | bool | Always false in ODL-2 |
| `page_count_detected` | int\|null | Detected page count |
| `formats_requested` | list | Requested formats |
| `has_markdown` | bool | markdown output present |
| `has_json` | bool | json output present |
| `has_html` | bool | html output present |
| `element_count` | int | Number of kids[] elements |
| `has_bbox` | bool | Bounding boxes present |
| `has_page_number` | bool | Page numbers present |
| `has_tables` | bool | Table elements present |
| `warnings` | list | Non-fatal issues |

## document.json Structure (opendataloader-pdf format)

```json
{
  "file name": "input.pdf",
  "number of pages": N,
  "author": null,
  "title": null,
  "creation date": null,
  "modification date": null,
  "kids": [
    {
      "type": "heading|paragraph|table|table row|table cell|caption",
      "pdfua_tag": "H1|H2|P|Table|...",
      "id": 1,
      "level": "Doctitle|Subtitle|...",
      "page number": 1,
      "bounding box": [x0, y0, x1, y1],
      "font": "Helvetica",
      "font size": 12.0,
      "text color": "[r, g, b]",
      "content": "...",
      ...additional fields depending on type
    }
  ]
}
```

### Bounding Box Format

`[x0, y0, x1, y1]` where:
- PDF coordinate system (origin at bottom-left)
- x0 = left edge, y0 = bottom edge
- x1 = right edge, y1 = top edge
- Values in points (1/72 inch)

### Element Types

| Type | Notes |
|------|-------|
| `heading` | Has `heading level`, `pdfua_tag` |
| `paragraph` | Plain text paragraphs |
| `caption` | Often linked to a table via `linked content id` |
| `table` | Container with `rows` array, `number of rows`, `number of columns` |
| `table row` | Child of table |
| `table cell` | Child of table row |
| `list` | Unordered or ordered list |
| `list item` | Individual bullet/numbered item |