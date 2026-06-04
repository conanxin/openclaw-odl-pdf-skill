#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$HOME/.openclaw/workspace/skills/odl-pdf/scripts"
ODL1_VENV="$HOME/.openclaw/workspace/tools/opendataloader-pdf/venv"
HYBRID_ROOT="$HOME/.openclaw/workspace/outputs/odl-pdf/odl4a-hybrid-docling-fast"
OUTPUT_ROOT="$HOME/.openclaw/workspace/outputs/odl-pdf/odl4b-hybrid-chunk-normalization"
FAST_ROOT="$HOME/.openclaw/workspace/outputs/odl-pdf/odl3b-public-pdf-validation"
REPORT_DIR="$HOME/.openclaw/workspace/reports/opendataloader_pdf_integration"

mkdir -p "$OUTPUT_ROOT"
mkdir -p "$REPORT_DIR"

echo "=== Step 1: Normalize hybrid chunks ==="
for doc in attention_is_all_you_need bert_pre_training arc_prize_2024_technical_report; do
    echo "--- $doc ---"
    OUT_DIR="$OUTPUT_ROOT/$doc"
    mkdir -p "$OUT_DIR"
    
    $ODL1_VENV/bin/python "$SCRIPT_DIR/normalize_hybrid_chunks.py" \
        --input-json "$HYBRID_ROOT/$doc/${doc}.json" \
        --input-chunks "$HYBRID_ROOT/$doc/chunks.jsonl" \
        --input-citations "$HYBRID_ROOT/$doc/citations.jsonl" \
        --output-chunks "$OUT_DIR/normalized_chunks.jsonl" \
        --output-citations "$OUT_DIR/normalized_citations.jsonl" \
        --doc-id "$doc" \
        --source-pdf "${doc}.pdf" \
        --target-chars 1600 \
        --max-chars 2400 \
        --overlap 150
done

echo ""
echo "=== Step 2: Validate normalized chunk sizes ==="
ALL_PASS=0
for doc in attention_is_all_you_need bert_pre_training arc_prize_2024_technical_report; do
    echo "--- $doc ---"
    $ODL1_VENV/bin/python "$SCRIPT_DIR/validate_chunk_size_policy.py" \
        --chunks-jsonl "$OUTPUT_ROOT/$doc/normalized_chunks.jsonl" \
        --target-chars 1600 \
        --max-chars 2400 || ALL_PASS=1
done

echo ""
echo "=== Step 3: Compare chunk profiles ==="
python3 "$OUTPUT_ROOT/stats_summary.py"

echo ""
echo "=== Result ==="
if [ $ALL_PASS -eq 0 ]; then
    echo "STATUS: PASS — All normalized chunks within policy"
else
    echo "STATUS: FAIL — Some chunks exceed max_chars"
fi
echo "Output: $OUTPUT_ROOT/"
