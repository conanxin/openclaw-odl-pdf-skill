# Retrieval Store Schema

## Overview

The retrieval store is a SQLite database that indexes ODL-4B normalized chunks and citations. It provides query → chunk → citation → page/bbox backlink resolution for RAG evaluation without external APIs.

**No embedding model is used** — retrieval is via SQLite FTS5 BM25 or Python keyword scoring.

---

## SQLite Schema

### Table: `documents`

| Column | Type | Description |
|--------|------|-------------|
| `doc_id` | TEXT PRIMARY KEY | Document identifier |
| `source_pdf` | TEXT NOT NULL | Source PDF filename |
| `title` | TEXT | Document title |
| `source_type` | TEXT NOT NULL | e.g. `hybrid-normalized`, `fast-local` |
| `created_at` | TEXT NOT NULL | ISO timestamp |
| `chunk_count` | INTEGER DEFAULT 0 | Number of chunks |
| `citation_count` | INTEGER DEFAULT 0 | Number of citations |
| `normalization_mode` | TEXT | `hybrid-normalized` or `fast-local` |

---

### Table: `chunks`

| Column | Type | Description |
|--------|------|-------------|
| `chunk_id` | TEXT PRIMARY KEY | Unique chunk ID |
| `parent_chunk_id` | TEXT | Original oversized chunk (from normalization) |
| `doc_id` | TEXT NOT NULL | Parent document ID |
| `text` | TEXT NOT NULL | Chunk text content |
| `char_count` | INTEGER NOT NULL | Character count |
| `token_estimate` | INTEGER NOT NULL | Estimated token count |
| `page_numbers_json` | TEXT NOT NULL | JSON array of page numbers |
| `bbox_list_json` | TEXT NOT NULL | JSON array of bounding boxes |
| `citation_ids_json` | TEXT NOT NULL | JSON array of citation IDs |
| `element_types_json` | TEXT NOT NULL | JSON array of element types |
| `heading_path_json` | TEXT | JSON array of heading hierarchy |
| `source_pdf` | TEXT NOT NULL | Source PDF filename |
| `normalization_reason` | TEXT | Why this chunk was split |

---

### Table: `citations`

| Column | Type | Description |
|--------|------|-------------|
| `citation_id` | TEXT PRIMARY KEY | Unique citation ID |
| `doc_id` | TEXT NOT NULL | Parent document ID |
| `source_pdf` | TEXT NOT NULL | Source PDF filename |
| `page_number` | INTEGER NOT NULL | Page number |
| `bbox_json` | TEXT NOT NULL | JSON array [x0, y0, x1, y1] |
| `element_type` | TEXT | Element type |
| `element_index` | INTEGER | Element index on page |
| `text_preview` | TEXT | First 200 chars |
| `full_text` | TEXT | Full citation text (truncated at 2000) |
| `chunk_ids_json` | TEXT NOT NULL | JSON array of chunk IDs that cite this |

---

### Table: `retrieval_runs`

| Column | Type | Description |
|--------|------|-------------|
| `run_id` | TEXT PRIMARY KEY | Run UUID |
| `query` | TEXT NOT NULL | Query string |
| `created_at` | TEXT NOT NULL | ISO timestamp |
| `result_count` | INTEGER DEFAULT 0 | Number of results |
| `notes` | TEXT | Optional notes |
| `retrieval_method` | TEXT | `fts5-bm25` or `python-keyword` |

---

### Virtual Table: `chunks_fts` (FTS5)

Full-text search index on `chunks.text`. Used for BM25 ranking.

| Column | Type |
|--------|------|
| `chunk_id` | TEXT UNIQUE |
| `text` | TEXT |

---

## Retrieval Flow

```
User Query
    ↓
SQLite FTS5 BM25 (or Python keyword scoring)
    ↓
chunks table (ranked by relevance)
    ↓
citation_ids_json → resolve → citations table
    ↓
page_number + bbox_json → page-level citation
    ↓
Return: chunk_id, doc_id, score, page_numbers, bbox_list, citations[]
```

---

## Citation Backlink Resolution

1. **Chunk → Citations**: `chunks.citation_ids_json` → list of `citation_id`
2. **Citation → Page**: `citations.page_number` (INTEGER)
3. **Citation → BBox**: `citations.bbox_json` (JSON array [x0, y0, x1, y1])
4. **Citation → Text**: `citations.text_preview` (first 200 chars)

---

## FTS Fallback

If FTS5 is not available:
- Python keyword scoring (`python_keyword_score()`) scores all chunks by term frequency
- No external dependencies required
- Results are ranked by keyword match score

---

## Build Command

```bash
python3 scripts/build_retrieval_store.py \
  --input-root ~/.openclaw/workspace/outputs/odl-pdf/odl4b-hybrid-chunk-normalization \
  --output-dir ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store \
  --store-name odl5a_public_pdf_store \
  --prefer-normalized true \
  --include-citations true
```

---

## Query Command

```bash
python3 scripts/query_retrieval_store.py \
  --store ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite \
  --query "attention mechanism" \
  --top-k 5 \
  --with-citations true \
  --output-json ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/q_attention_mechanism.json \
  --output-md ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/q_attention_mechanism.md
```