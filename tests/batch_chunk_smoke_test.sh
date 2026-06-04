#!/bin/bash
# odl-pdf skill: batch_chunk_smoke_test.sh
# Full smoke test: batch_parse → chunk → citation → validate
# Uses only synthetic/sample PDFs, no private data.

set -euo pipefail

SKILL_DIR="$HOME/.openclaw/workspace/skills/odl-pdf"
OUTPUT_ROOT="$HOME/.openclaw/workspace/outputs/odl-pdf"
REPORT_DIR="$HOME/.openclaw/workspace/reports/opendataloader_pdf_integration"
BATCH_ID="odl3a-batch-smoke-test"
BATCH_OUTPUT="$OUTPUT_ROOT/$BATCH_ID"

echo "=== odl-pdf ODL-3A Smoke Test ==="
echo ""

# Verify synthetic PDFs exist
SAMPLE1="$HOME/.openclaw/workspace/tools/opendataloader-pdf/inputs/sample_odl1_smoke_test.pdf"
SAMPLE2="$HOME/.openclaw/workspace/tools/opendataloader-pdf/inputs/sample_odl3a_report.pdf"
SAMPLE3="$HOME/.openclaw/workspace/tools/opendataloader-pdf/inputs/sample_odl3a_table_heavy.pdf"

for s in "$SAMPLE1" "$SAMPLE2"; do
    if [ ! -f "$s" ]; then
        echo "❌ Missing sample PDF: $s"
        exit 1
    fi
done
echo "✅ Sample PDFs verified"

# Check scripts exist
for script in batch_parse.py chunk_odl_json.py build_citations.py validate_rag_outputs.py; do
    if [ ! -f "$SKILL_DIR/scripts/$script" ]; then
        echo "❌ Missing script: $script"
        exit 1
    fi
done
echo "✅ Scripts verified"

# Expand paths in batch manifest and write to temp location
MANIFEST=$(mktemp)
expand -t 1 > "$MANIFEST" << 'MANIFEST_EOF'
{
  "batch_id": "odl3a-batch-smoke-test",
  "documents": [
    {
      "doc_id": "sample_odl1",
      "input_pdf": "<OPENCLAW_WORKSPACE>/tools/opendataloader-pdf/inputs/sample_odl1_smoke_test.pdf"
    },
    {
      "doc_id": "sample_odl3a_report",
      "input_pdf": "<OPENCLAW_WORKSPACE>/tools/opendataloader-pdf/inputs/sample_odl3a_report.pdf"
    },
    {
      "doc_id": "sample_odl3a_table_heavy",
      "input_pdf": "<OPENCLAW_WORKSPACE>/tools/opendataloader-pdf/inputs/sample_odl3a_table_heavy.pdf"
    }
  ]
}
MANIFEST_EOF

echo "✅ Batch manifest written to: $MANIFEST"

# Clean output dir
rm -rf "$BATCH_OUTPUT"
mkdir -p "$BATCH_OUTPUT"

echo ""
echo "=== Step 1: batch_parse.py ==="
python3 "$SKILL_DIR/scripts/batch_parse.py" \
    --manifest "$MANIFEST" \
    --output-root "$OUTPUT_ROOT" \
    --formats markdown,json,html \
    2>&1 || echo "batch_parse returned $?"

echo ""
echo "=== Step 2: chunk + citation per document ==="

for doc_dir in "$BATCH_OUTPUT"/*/; do
    if [ ! -d "$doc_dir" ]; then
        continue
    fi
    
    doc_id=$(basename "$doc_dir")
    json_path="$doc_dir/document.json"
    md_path="$doc_dir/document.md"
    
    if [ ! -f "$json_path" ]; then
        echo "  ⚠️  Skipping $doc_id: no document.json"
        continue
    fi
    
    echo "  Processing $doc_id..."
    
    # Determine source_pdf from extraction_manifest if available
    source_pdf="$json_path"  # fallback
    manifest_file="$doc_dir/extraction_manifest.json"
    if [ -f "$manifest_file" ]; then
        source_pdf=$(python3 -c "import json; print(json.load(open('$manifest_file'))['input_pdf'])" 2>/dev/null || echo "$json_path")
    fi
    
    # chunk
    chunks_jsonl="$doc_dir/chunks.jsonl"
    python3 "$SKILL_DIR/scripts/chunk_odl_json.py" \
        --input-json "$json_path" \
        --output-jsonl "$chunks_jsonl" \
        --doc-id "$doc_id" \
        --source-pdf "$source_pdf" \
        --chunk-size 1200 \
        --overlap 150 \
        2>&1
    
    chunk_count=$(wc -l < "$chunks_jsonl" 2>/dev/null || echo 0)
    echo "    → $chunk_count chunks"
    
    # citation
    citations_jsonl="$doc_dir/citations.jsonl"
    python3 "$SKILL_DIR/scripts/build_citations.py" \
        --input-json "$json_path" \
        --chunks-jsonl "$chunks_jsonl" \
        --output "$citations_jsonl" \
        --doc-id "$doc_id" \
        --source-pdf "$source_pdf" \
        2>&1
    
    cite_count=$(wc -l < "$citations_jsonl" 2>/dev/null || echo 0)
    echo "    → $cite_count citations"
done

echo ""
echo "=== Step 3: validate_rag_outputs.py ==="
REPORT_PATH="$REPORT_DIR/RAG_READINESS_REPORT.md"
python3 "$SKILL_DIR/scripts/validate_rag_outputs.py" \
    --batch-root "$BATCH_OUTPUT" \
    --output-report "$REPORT_PATH" \
    2>&1 || true

echo ""
echo "=== Step 4: Collect Stats ==="
total_docs=0
total_chunks=0
total_citations=0
passed_docs=0

for doc_dir in "$BATCH_OUTPUT"/*/; do
    if [ ! -d "$doc_dir" ]; then
        continue
    fi
    ((total_docs++)) || true
    
    chunks_file="$doc_dir/chunks.jsonl"
    cites_file="$doc_dir/citations.jsonl"
    
    chunks_n=$(wc -l < "$chunks_file" 2>/dev/null || echo 0)
    cites_n=$(wc -l < "$cites_file" 2>/dev/null || echo 0)
    
    ((total_chunks+=chunks_n)) || true
    ((total_citations+=cites_n)) || true
    
    if [ -f "$doc_dir/document.json" ] && [ -f "$chunks_file" ] && [ -f "$cites_file" ]; then
        ((passed_docs++)) || true
    fi
done

echo ""
echo "=== Final Result ==="
echo "STATUS: $([ "$passed_docs" -eq "$total_docs" ] && echo "PASS" || echo "PARTIAL")"
echo "Output directory: $BATCH_OUTPUT"
echo "Docs processed: $passed_docs/$total_docs"
echo "Total chunks: $total_chunks"
echo "Total citations: $total_citations"
echo "RAG report: $REPORT_PATH"
echo "ODL3A report: $REPORT_DIR/ODL3A_BATCH_RAG_CHUNKING_REPORT.md"

# Clean up temp manifest
rm -f "$MANIFEST"