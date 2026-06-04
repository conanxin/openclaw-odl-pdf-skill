# Answer Query Usage (ODL-5D)

How to use the ODL-5D answer package pipeline from the odl-pdf skill.

## Quick Start

```bash
# Basic query (uses keyword_boost by default)
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/answer_pdf_query.py \
    --query "What is attention in transformer models?"

# Recommended mode: keyword_boost_rerank
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/answer_pdf_query.py \
    --query "What is attention in transformer models?" \
    --mode keyword_boost_rerank

# Custom output directory
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/answer_pdf_query.py \
    --query "What benchmark results are reported?" \
    --output-dir ~/.openclaw/workspace/outputs/odl-pdf/my-queries/

# Table query with more candidates
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/answer_pdf_query.py \
    --query "Which tables compare model performance?" \
    --top-k 8 \
    --candidate-k 30 \
    --mode keyword_boost_rerank
```

## Output

Each query produces a timestamped package in `<output-dir>/`:

```
~/.openclaw/workspace/outputs/odl-pdf/odl5d-answer-package-export/
└── 20260604_120000_what_is_the_role_of_attention/
    ├── answer.json           ✅ Core answer + metadata
    ├── answer.md             ✅ Markdown summary
    ├── citations.json       ✅ All resolved citations
    ├── evidence_chunks.json  ✅ Evidence chunk metadata
    ├── retrieval_trace.json  ✅ Retrieval trace
    ├── validation_report.json ✅ Validation results
    └── ANSWER_REPORT.md      ✅ Human-readable report
```

## Modes

| Mode | Description | Use Case |
|------|-------------|----------|
| `keyword_only` | Pure keyword retrieval | Fast, no model calls |
| `keyword_boost` | Keyword + metadata boost | Default, good balance |
| `keyword_boost_rerank` | + Optional model rerank | **Recommended** — highest accuracy |

## Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `--query` | (required) | Natural language query |
| `--retrieval-store` | auto | Path to retrieval store SQLite |
| `--output-dir` | auto | Output base directory |
| `--top-k` | 6 | Number of top candidates to return |
| `--candidate-k` | 20 | Number of candidates to retrieve |
| `--mode` | keyword_boost | Retrieval mode |
| `--use-model` | true | Use model for synthesis (vs extractive only) |

## Validation

Validate a package after export:

```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/validate_answer_package.py \
    --package-dir ~/.openclaw/workspace/outputs/odl-pdf/odl5d-answer-package-export/20260604_120000_what_is_the_role_of_attention/ \
    --retrieval-store ~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite
```

## Batch Rendering

Render a summary across multiple packages:

```bash
python3 ~/.openclaw/workspace/skills/odl-pdf/scripts/render_answer_report.py \
    --batch-dir ~/.openclaw/workspace/outputs/odl-pdf/odl5d-answer-package-export/ \
    --output ~/.openclaw/workspace/outputs/odl-pdf/odl5d-answer-package-export/BATCH_SUMMARY.md
```

## Programmatic Usage

```python
from pathlib import Path
from retrieve_with_metadata_boost import retrieve, safe_model_rerank
from synthesize_grounded_answer import synthesize_grounded_answer
from validate_grounded_answer import validate_grounded_answer
from export_answer_package import export_answer_package
from render_answer_report import render_single_report

# 1. Retrieve
store = Path("~/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite")
candidates = retrieve(store, "What is attention?", candidate_k=20, top_k=6, mode="keyword_boost")

# 2. Synthesize
result = synthesize_grounded_answer(store, "What is attention?", candidates)

# 3. Validate
validation = validate_grounded_answer(result, store)

# 4. Export
exported = export_answer_package(
    query="What is attention?",
    synthesis_result=result,
    candidates=candidates,
    validation_report=validation,
    retrieval_trace={"retrieval_mode": "keyword_boost", "candidates_returned": len(candidates), "top_chunk_ids": []},
    output_dir=Path("/tmp/my-query"),
)

# 5. Render report
report_path = render_single_report(Path("/tmp/my-query"), Path("/tmp/my-query/ANSWER_REPORT.md"))
```

## Pipeline Summary

```
Query → retrieve() → safe_model_rerank() (optional) → synthesize_grounded_answer()
         → validate_grounded_answer() → export_answer_package()
         → render_answer_report() → ANSWER_REPORT.md
```

## Status Values

| Status | Meaning | Action |
|--------|---------|--------|
| `success` | Answer synthesized | ✅ Use answer_md |
| `no_text_block` | Model returned thinking-only | 🔄 Extractive fallback used |
| `model_call_failed` | Network/timeout error | 🔄 Extractive fallback used |
| `no_candidates` | No chunks retrieved | ❌ Check query or store |
| `extractive_fallback` | use_model=false | ✅ Pure extractive answer |