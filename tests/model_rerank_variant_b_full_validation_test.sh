#!/usr/bin/env bash
# model_rerank_variant_b_full_validation_test.sh
set -eu

SCRIPT_DIR="$HOME/.openclaw/workspace/skills/odl-pdf/scripts"
STORE="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite"
OUTPUT_DIR="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5b2-variant-b-full-validation"
MODEL_ID="MiniMax-M2.7"

echo "=========================================="
echo "ODL-5B.2 Variant B Full Validation"
echo "=========================================="
echo ""

mkdir -p "$OUTPUT_DIR"

# 1. run_variant_b_full_validation.py — all 8 queries with variant_b_compact
echo "[STEP 1] Full 8-query validation with variant_b_compact"
python3 "$SCRIPT_DIR/run_variant_b_full_validation.py" \
    --retrieval-store "$STORE" \
    --output-dir "$OUTPUT_DIR" \
    --model-id "$MODEL_ID" \
    --max-attempts 2 2>&1
echo ""

# 2. diagnose_table_query_q5.py
echo "[STEP 2] Diagnosing q5 table query failure"
python3 "$SCRIPT_DIR/diagnose_table_query_q5.py" 2>&1
echo ""

# 3. finalize_model_rerank_gate.py
echo "[STEP 3] Final decision gate"
FULL_RESULTS="$OUTPUT_DIR/variant_b_full_results.json"
if [ -f "$FULL_RESULTS" ]; then
    python3 "$SCRIPT_DIR/finalize_model_rerank_gate.py" \
        --full-results "$FULL_RESULTS" \
        --q5-diagnosis "$OUTPUT_DIR/q5_diagnosis.json" \
        --output-json "$OUTPUT_DIR/final_gate_decision.json" 2>&1
else
    echo "  SKIP: variant_b_full_results.json not found"
fi
echo ""

# 4. Print summary
echo "=========================================="
echo "FINAL SUMMARY"
echo "=========================================="
GATE_RESULT="unknown"
BEST_VARIANT="variant_b_compact"
JSON_SUCCESS="0/8"

if [ -f "$OUTPUT_DIR/final_gate_decision.json" ]; then
    GATE_RESULT=$(python3 -c "import json; d=json.load(open('$OUTPUT_DIR/final_gate_decision.json')); print(d['decision'])" 2>/dev/null || echo "unknown")
fi

if [ -f "$OUTPUT_DIR/variant_b_full_results.json" ]; then
    JSON_SUCCESS=$(python3 -c "
import json
d=json.load(open('$OUTPUT_DIR/variant_b_full_results.json'))
print(f\"{d.get('successful_json', 0)}/{d.get('total_queries', 8)}\")" 2>/dev/null || echo "unknown")
fi

echo "  STATUS: ODL-5B.2 COMPLETE"
echo "  Best variant: $BEST_VARIANT"
echo "  JSON success: $JSON_SUCCESS"
echo "  Decision gate: $GATE_RESULT"
echo "  Output dir: $OUTPUT_DIR"
echo "  Report: $HOME/.openclaw/workspace/reports/opendataloader_pdf_integration/ODL5B2_VARIANT_B_FULL_VALIDATION_REPORT.md"
echo ""