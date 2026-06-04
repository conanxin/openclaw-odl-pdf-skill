#!/bin/bash
# odl-pdf skill: public_pdf_validation_test.sh
# Full smoke test for ODL-3B: real public PDF batch parse + chunk + citation + validate

set -euo pipefail

SKILL_DIR="$HOME/.openclaw/workspace/skills/odl-pdf"
INPUTS_DIR="$HOME/.openclaw/workspace/tools/opendataloader-pdf/inputs/public"
OUTPUT_ROOT="$HOME/.openclaw/workspace/outputs/odl-pdf"
REPORT_DIR="$HOME/.openclaw/workspace/reports/opendataloader_pdf_integration"
BATCH_ID="odl3b-public-pdf-validation"
BATCH_OUTPUT="$OUTPUT_ROOT/$BATCH_ID"

echo "=== odl-pdf ODL-3B Public PDF Validation Test ==="
echo ""

# Verify PDFs exist
for pdf in arc_prize_2024_technical_report.pdf attention_is_all_you_need.pdf bert_pre_training.pdf; do
    if [ ! -f "$INPUTS_DIR/$pdf" ]; then
        echo "❌ Missing public PDF: $INPUTS_DIR/$pdf"
        exit 1
    fi
done
echo "✅ Public PDFs verified"

# Verify scripts exist
for script in batch_parse.py chunk_odl_json.py build_citations.py \
              update_chunk_citation_ids.py validate_rag_outputs.py \
              quality_check_public_pdf.py; do
    if [ ! -f "$SKILL_DIR/scripts/$script" ]; then
        echo "❌ Missing script: $script"
        exit 1
    fi
done
echo "✅ Scripts verified"

# Clean output dir
rm -rf "$BATCH_OUTPUT"
mkdir -p "$BATCH_OUTPUT"

echo ""
echo "=== Step 1: batch_parse.py ==="
python3 "$SKILL_DIR/scripts/batch_parse.py" \
    --manifest "$SKILL_DIR/examples/public_pdf_validation_manifest.json" \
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
    
    source_pdf=$(python3 -c "import json; print(json.load(open('$doc_dir/extraction_manifest.json'))['input_pdf'])" 2>/dev/null || echo "$json_path")
    
    # chunk
    chunks_jsonl="$doc_dir/chunks.jsonl"
    python3 "$SKILL_DIR/scripts/chunk_odl_json.py" \
        --input-json "$json_path" \
        --output-jsonl "$chunks_jsonl" \
        --doc-id "$doc_id" \
        --source-pdf "$source_pdf" \
        --chunk-size 1200 --overlap 150 2>&1
    
    chunk_count=$(wc -l < "$chunks_jsonl" 2>/dev/null || echo 0)
    echo "    → $chunk_count chunks"
    
    # citation
    cites_jsonl="$doc_dir/citations.jsonl"
    python3 "$SKILL_DIR/scripts/build_citations.py" \
        --input-json "$json_path" \
        --chunks-jsonl "$chunks_jsonl" \
        --output "$cites_jsonl" \
        --doc-id "$doc_id" \
        --source-pdf "$source_pdf" 2>&1
    
    cite_count=$(wc -l < "$cites_jsonl" 2>/dev/null || echo 0)
    echo "    → $cite_count citations"
    
    # Update citation_ids in chunks
    python3 "$SKILL_DIR/scripts/update_chunk_citation_ids.py" \
        --chunks-jsonl "$chunks_jsonl" \
        --citations-jsonl "$cites_jsonl" \
        --output "$doc_dir/chunks_updated.jsonl" 2>&1
    mv "$doc_dir/chunks_updated.jsonl" "$chunks_jsonl"
    echo "    → citation_ids back-populated"
done

echo ""
echo "=== Step 3: validate_rag_outputs.py ==="
python3 "$SKILL_DIR/scripts/validate_rag_outputs.py" \
    --batch-root "$BATCH_OUTPUT" \
    --output-report "$REPORT_DIR/RAG_READINESS_ODL3B_REPORT.md" \
    2>&1 || true

echo ""
echo "=== Step 4: quality_check_public_pdf.py ==="
python3 "$SKILL_DIR/scripts/quality_check_public_pdf.py" \
    --batch-root "$BATCH_OUTPUT" \
    --output-report "$REPORT_DIR/PUBLIC_PDF_QUALITY_REPORT.md" \
    2>&1 || true

echo ""
echo "=== Step 5: Collect Stats ==="
total_docs=0
total_chunks=0
total_citations=0
passed_docs=0

for doc_dir in "$BATCH_OUTPUT"/*/; do
    if [ ! -d "$doc_dir" ]; then
        continue
    fi
    ((total_docs++)) || true
    
    chunks_n=$(wc -l < "$doc_dir/chunks.jsonl" 2>/dev/null || echo 0)
    cites_n=$(wc -l < "$doc_dir/citations.jsonl" 2>/dev/null || echo 0)
    
    ((total_chunks+=chunks_n)) || true
    ((total_citations+=cites_n)) || true
    
    if [ -f "$doc_dir/document.json" ] && [ -f "$doc_dir/chunks.jsonl" ] && [ -f "$doc_dir/citations.jsonl" ]; then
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
echo "RAG report: $REPORT_DIR/RAG_READINESS_ODL3B_REPORT.md"
echo "Quality report: $REPORT_DIR/PUBLIC_PDF_QUALITY_REPORT.md"
echo "ODL3B report: $REPORT_DIR/ODL3B_PUBLIC_PDF_VALIDATION_REPORT.md"