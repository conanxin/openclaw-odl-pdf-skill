#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$HOME/.openclaw/workspace/skills/odl-pdf"
INPUT_ROOT="$HOME/.openclaw/workspace/outputs/odl-pdf/odl4b-hybrid-chunk-normalization"
OUTPUT_DIR="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store"
STORE_NAME="odl5a_public_pdf_store"
REPORT_DIR="$HOME/.openclaw/workspace/reports/opendataloader_pdf_integration"
REPORT_PATH="$REPORT_DIR/ODL5A_RETRIEVAL_STORE_REPORT.md"

mkdir -p "$OUTPUT_DIR"

echo "=== ODL-5A: Retrieval Store Baseline ==="
echo ""

# Step 1: Build store
echo "=== Step 1: Build Retrieval Store ==="
python3 "$SKILL_DIR/scripts/build_retrieval_store.py" \
    --input-root "$INPUT_ROOT" \
    --output-dir "$OUTPUT_DIR" \
    --store-name "$STORE_NAME" \
    --prefer-normalized true \
    --include-citations true

echo ""

# Step 2: Validate store
echo "=== Step 2: Validate Store ==="
python3 "$SKILL_DIR/scripts/validate_retrieval_store.py" \
    --store "$OUTPUT_DIR/${STORE_NAME}.sqlite"

echo ""

# Step 3: Run smoke evaluation
echo "=== Step 3: Smoke Evaluation ==="
python3 "$SKILL_DIR/scripts/evaluate_retrieval_smoke.py" \
    --store "$OUTPUT_DIR/${STORE_NAME}.sqlite" \
    --output-dir "$OUTPUT_DIR"

echo ""
echo "=== DONE ==="