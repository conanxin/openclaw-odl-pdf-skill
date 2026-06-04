#!/usr/bin/env bash
# answer_package_export_test.sh — ODL-5D Answer Package Export Test
set -eu

SCRIPT_DIR="$HOME/.openclaw/workspace/skills/odl-pdf/scripts"
STORE="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite"
OUTPUT_BASE="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5d-answer-package-export"

echo "=========================================="
echo "ODL-5D Answer Package Export — Test Suite"
echo "=========================================="
echo ""

mkdir -p "$OUTPUT_BASE"

# Test 1: Single query — keyword_boost mode
echo "[TEST 1] Single query — keyword_boost mode"
python3 "$SCRIPT_DIR/answer_pdf_query.py" \
    --query "What is attention in transformer models?" \
    --retrieval-store "$STORE" \
    --output-dir "$OUTPUT_BASE/test1" \
    --top-k 6 \
    --candidate-k 20 \
    --mode keyword_boost \
    2>&1
echo ""

# Test 2: Single query — keyword_boost_rerank mode (recommended)
echo "[TEST 2] Single query — keyword_boost_rerank mode"
python3 "$SCRIPT_DIR/answer_pdf_query.py" \
    --query "How does BERT pre-training work?" \
    --retrieval-store "$STORE" \
    --output-dir "$OUTPUT_BASE/test2" \
    --top-k 6 \
    --candidate-k 20 \
    --mode keyword_boost_rerank \
    2>&1
echo ""

# Test 3: Table query — keyword_boost_rerank
echo "[TEST 3] Table query — keyword_boost_rerank"
python3 "$SCRIPT_DIR/answer_pdf_query.py" \
    --query "Which tables compare model performance?" \
    --retrieval-store "$STORE" \
    --output-dir "$OUTPUT_BASE/test3" \
    --top-k 8 \
    --candidate-k 30 \
    --mode keyword_boost_rerank \
    2>&1
echo ""

# Test 4: keyword_only mode
echo "[TEST 4] keyword_only mode"
python3 "$SCRIPT_DIR/answer_pdf_query.py" \
    --query "What benchmark results are reported?" \
    --retrieval-store "$STORE" \
    --output-dir "$OUTPUT_BASE/test4" \
    --mode keyword_only \
    2>&1
echo ""

# Test 5: Validate all packages
echo "[TEST 5] Validating all exported packages"
FAILED=0
for pkg_dir in "$OUTPUT_BASE"/test*/*/; do
    if [ -d "$pkg_dir" ] && [ -f "$pkg_dir/answer.json" ]; then
        echo "  Validating: $pkg_dir"
        python3 "$SCRIPT_DIR/validate_answer_package.py" \
            --package-dir "$pkg_dir" \
            --retrieval-store "$STORE" \
            2>&1 || FAILED=$((FAILED + 1))
    fi
done
echo ""

# Test 6: Render batch report
echo "[TEST 6] Rendering batch report"
python3 "$SCRIPT_DIR/render_answer_report.py" \
    --batch-dir "$OUTPUT_BASE" \
    --output "$OUTPUT_BASE/BATCH_SUMMARY.md" \
    2>&1
echo ""

# Final summary
echo "=========================================="
echo "ODL-5D TEST SUMMARY"
echo "=========================================="
echo "  Output base: $OUTPUT_BASE"
echo "  Packages: $(find "$OUTPUT_BASE" -name answer.json 2>/dev/null | wc -l)"
echo "  Failed validations: $FAILED"
echo ""

if [ $FAILED -eq 0 ]; then
    echo "  ✅ ALL TESTS PASSED"
else
    echo "  ❌ $FAILED PACKAGES FAILED VALIDATION"
fi

echo ""
echo "  Report: $OUTPUT_BASE/BATCH_SUMMARY.md"
echo ""