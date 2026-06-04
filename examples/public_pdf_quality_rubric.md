# Public PDF Quality Rubric

**Purpose:** Define quality standards for real public PDF validation in odl-pdf pipeline.
**Applies to:** ODL-3B and later real-PDF validation runs.

---

## Quality Grades

| Grade | Meaning | Action |
|-------|---------|--------|
| **PASS** | All structural checks OK; no major issues detected | Ready for RAG pipeline |
| **PARTIAL** | Usable but some quality issues | Document issues; proceed with caution |
| **FAIL** | Output missing, JSON invalid, or critical quality failure | Fix pipeline before proceeding |
| **REVIEW_NEEDED** | Auto-check inconclusive; human review recommended | Manual inspection required |

---

## Per-Document Checks

### 1. Markdown Readability

**What:** `document.md` — is it readable?

**Checks:**
- File exists and non-empty
- ≥ 5 non-blank lines
- Blank line ratio < 80%

**Grades:**
- ✅ OK — passes all checks
- ⚠️ PARTIAL — high blank ratio (60–80%)
- ❌ FAIL — empty or fewer than 5 content lines

### 2. Page Number Coverage

**What:** How many elements have `page number` field?

**Checks:**
- Count elements with page number
- Calculate coverage percentage
- List unique pages

**Grades:**
- ✅ PASS — coverage ≥ 90%
- ⚠️ PARTIAL — coverage 50–90%
- ❌ FAIL — coverage < 50%

### 3. Bounding Box Coverage

**What:** How many elements have `bounding box`?

**Checks:**
- Count elements with bbox
- Calculate coverage percentage

**Grades:**
- ✅ PASS — coverage ≥ 90%
- ⚠️ PARTIAL — coverage 50–90%
- ❌ FAIL — coverage < 50%

### 4. Chunk Quality

**What:** Are chunks well-formed and reasonably sized?

**Checks:**
- Chunk count (expected: depends on document size, 1–50 typical)
- Average char count (target: 800–2000)
- Min/max char count
- Short chunks (< 100 chars)
- Very short chunks (< 30 chars)
- Chunks without `citation_ids`

**Grades:**
- ✅ PASS — avg 500–3000 chars, < 20% short, all have citation_ids
- ⚠️ PARTIAL — avg outside range or > 30% short chunks
- ❌ FAIL — avg < 200 chars or > 50% empty chunks

### 5. Citation Quality

**What:** Are citations complete with bbox and chunk refs?

**Checks:**
- Total citation count
- BBox coverage percentage
- Citations without `chunk_ids`

**Grades:**
- ✅ PASS — bbox coverage ≥ 90%, < 20% without chunk refs
- ⚠️ PARTIAL — bbox 50–90% or 20–50% without chunk refs
- ❌ FAIL — bbox < 50% or > 50% without chunk refs

### 6. Element Type Distribution

**What:** Does the document have a reasonable mix of element types?

**Expected types in research papers/reports:**
- paragraph (majority)
- heading
- table
- list
- image / figure
- caption

**Checks:**
- Count per type
- Identify missing expected types
- Flag unusual distributions (e.g., no headings, only one type)

---

## Heuristic Checks (Non-Deterministic)

These checks use pattern matching and statistical heuristics.
**Do not treat as definitive** — they flag things that may need human review.

### A. Header/Footer Contamination

**What:** Are page headers/footers leaking into markdown?

**Heuristic:** Look for lines matching patterns like:
- `^\d+\s+\|\|` (page_num || header)
- `^arxiv:`
- `^\s*(Figure|Table)\s+\d+$` at unusual positions

**Flag if:** > 5 suspicious lines AND likely repeated patterns across pages

### B. Table Fragmentation

**What:** Are tables being over-fragmented into tiny pieces?

**Heuristic:** If document has > 5 tables but avg rows/table < 2, fragmentation may be occurring.

**Flag if:** `avg_rows_per_table < 2` AND `table_count > 5`

### C. Multi-Column Reading Order

**What:** Could there be left-to-right reading order issues in multi-column PDFs?

**Heuristic:** If x-range (max x0 - min x0) > 400pt on a page with many elements, layout may be multi-column.

**Flag if:** `x_range > 400pt` on pages with > 10 elements

**Note:** Cannot definitively detect reading order problems from bbox data alone. Always mark as heuristic.

### D. Very Short Chunks

**What:** Are chunks too short to be useful for RAG?

**Flag if:** > 30% of chunks have < 30 chars OR > 20% have < 100 chars

---

## Chunk Size Guidance

| Document Type | Target chunk-size | Expected chunks |
|--------------|-------------------|-----------------|
| Short article (< 10 pages) | 800–1200 | 2–10 |
| Research paper (10–30 pages) | 1000–1500 | 5–30 |
| Long report (30+ pages) | 1200–2000 | 10–50+ |

**Char count target:** 800–2500 chars per chunk
- Too short (< 300): may lack sufficient context
- Too long (> 5000): may exceed context window efficiency

---

## Citation-to-Chunk Consistency

After `build_citations` + `update_chunk_citation_ids`:
- Every chunk should have `citation_ids` list
- Every citation should have `chunk_ids` list
- The sets should be consistent (all chunk IDs in citations should exist in chunks.jsonl)

**Check:** For each document:
```bash
# Get unique chunk IDs from citations
cut -d'"' -f4 citations.jsonl | grep "^chunk-" | sort -u > cite_chunks.txt

# Get unique chunk IDs from chunks  
cut -d'"' -f2 chunks.jsonl | grep "^chunk-" | sort -u > chunk_ids.txt

# These should match
diff cite_chunks.txt chunk_ids.txt
```

---

## Quality Report Template

```markdown
# Public PDF Quality Rubric Report

## Quality Grades

| doc_id | Quality | Chunks | Citations | Markdown | BBox | Issues |
|--------|---------|--------|-----------|---------|------|--------|

## Per-Document Results

### [doc_id] — [GRADE]

#### Markdown Readability
- Status: [OK/PARTIAL/FAIL]
- Size: [X] bytes | Lines: [Y] | Blank%: [Z]%

#### Page Number Coverage
- Unique pages: [N] — [list]
- Coverage: [X]%

#### Bounding Box Coverage
- Coverage: [X]%

#### Element Types
- Total: [N] | Unique: [M]
- [type]: [count]

#### Chunk Quality
- Count: [N] | Avg char: [X] | Min/Max: [N]/[M]
- Short (<100): [N] | Very short (<30): [N]
- Without citation_ids: [N]

#### Citation Quality
- Count: [N] | BBox coverage: [X]%
- Without chunk refs: [N]

#### Heuristic Flags
- [header_footer]: [FINDING]
- [table_fragmentation]: [FINDING]
- [ multicolumn]: [FINDING]

#### All Issues
- [issue 1]
- [issue 2]
```

---

## Pass/Fail Decision Framework

```
IF markdown_check = FAIL → overall = FAIL
ELIF markdown_check = PARTIAL AND chunks_analysis = FAIL → overall = FAIL
ELIF citations_analysis = FAIL → overall = FAIL
ELIF very_short_chunks > 50% → overall = PARTIAL
ELIF header_footer_contaminated AND issues.length >= 3 → overall = PARTIAL
ELIF bbox_coverage < 50% → overall = PARTIAL
ELIF all checks = OK AND no heuristic flags → overall = PASS
ELIF some heuristic flags but structural OK → overall = REVIEW_NEEDED
```

---

## Known Limitations

1. **Reading order in multi-column PDFs**: BBox heuristic cannot definitively confirm left-to-right reading order
2. **Table structure preservation**: Complex tables with merged cells may not extract correctly
3. **Equation/image caption linking**: Captions are extracted but may not correctly link to their referent
4. **Footnotes/endnotes**: Numbered references may appear as inline text rather than note markers
5. **Non-Latin scripts**: Quality for CJK/Arabic scripts not fully tested

---

*Rubric version: 1.0 | Created: 2026-06-03 | ODL-3B phase*