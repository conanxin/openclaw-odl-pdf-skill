#!/usr/bin/env bash
# grounded_answer_synthesis_test.sh — ODL-5C test runner
set -eu

SCRIPT_DIR="$HOME/.openclaw/workspace/skills/odl-pdf/scripts"
STORE="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite"
OUTPUT_DIR="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5c-grounded-answer-synthesis"

echo "=========================================="
echo "ODL-5C Grounded Answer Synthesis"
echo "=========================================="
echo ""

mkdir -p "$OUTPUT_DIR"

# Step 1: Run 3-mode comparison (the main evaluation)
echo "[STEP 1] 3-Mode Comparison (keyword vs boost vs rerank)"
python3 "$SCRIPT_DIR/compare_keyword_boost_rerank_answer.py" \
    --retrieval-store "$STORE" \
    --output-dir "$OUTPUT_DIR/comparison" \
    2>&1
echo ""

# Step 2: Run full 3-mode evaluation with detailed metrics
echo "[STEP 2] Full evaluation with GROUNDED_ANSWER_EVAL.md"
python3 "$SCRIPT_DIR/evaluate_answer_synthesis.py" \
    --retrieval-store "$STORE" \
    --output-dir "$OUTPUT_DIR/evaluation" \
    2>&1
echo ""

# Step 3: Print final summary
echo "=========================================="
echo "ODL-5C FINAL SUMMARY"
echo "=========================================="

COMP_SUMMARY="$OUTPUT_DIR/comparison/comparison_summary.json"
EVAL_RESULTS="$OUTPUT_DIR/evaluation/answer_eval_results.json"

if [ -f "$COMP_SUMMARY" ]; then
    KW_OK=$(python3 -c "import json; d=json.load(open('$COMP_SUMMARY')); print(d['keyword_only_success'])" 2>/dev/null || echo "N/A")
    BOOST_OK=$(python3 -c "import json; d=json.load(open('$COMP_SUMMARY')); print(d['keyword_boost_success'])" 2>/dev/null || echo "N/A")
    RR_OK=$(python3 -c "import json; d=json.load(open('$COMP_SUMMARY')); print(d['keyword_boost_rerank_success'])" 2>/dev/null || echo "N/A")
    BOOST_CHG=$(python3 -c "import json; d=json.load(open('$COMP_SUMMARY')); print(d['boost_changed_top1'])" 2>/dev/null || echo "N/A")
    RR_CHG=$(python3 -c "import json; d=json.load(open('$COMP_SUMMARY')); print(d['rerank_changed_top1'])" 2>/dev/null || echo "N/A")
    RR_ADD=$(python3 -c "import json; d=json.load(open('$COMP_SUMMARY')); print(d['rerank_additive_value'])" 2>/dev/null || echo "N/A")
    FALLBACK=$(python3 -c "import json; d=json.load(open('$COMP_SUMMARY')); print(d['fallback无损'])" 2>/dev/null || echo "N/A")
    REC=$(python3 -c "import json; d=json.load(open('$COMP_SUMMARY')); print(d['recommendation'])" 2>/dev/null || echo "N/A")
    Q5_IMP=$(python3 -c "import json; d=json.load(open('$COMP_SUMMARY')); print(d['q5_table_improvement'])" 2>/dev/null || echo "N/A")
    
    echo "  keyword_only success: $KW_OK"
    echo "  keyword+boost success: $BOOST_OK"
    echo "  keyword+boost+rerank success: $RR_OK"
    echo "  boost changed top-1: $BOOST_CHG"
    echo "  rerank changed top-1: $RR_CHG"
    echo "  rerank additive value: $RR_ADD"
    echo "  fallback无损: $FALLBACK"
    echo ""
    echo "  q5 table improvement: $Q5_IMP"
    echo ""
    echo "  Recommended mode: $REC"
fi

echo ""
echo "  Output dir: $OUTPUT_DIR"
echo "  Report: $OUTPUT_DIR/evaluation/GROUNDED_ANSWER_EVAL.md"
echo "  Final report: $HOME/.openclaw/workspace/reports/opendataloader_pdf_integration/ODL5C_GROUNDED_ANSWER_SYNTHESIS_REPORT.md"
echo ""