#!/usr/bin/env bash
# model_rerank_reliability_hotfix_test.sh
# Tests ODL-5B.1 model rerank reliability hotfix
set -eu

SCRIPT_DIR="$HOME/.openclaw/workspace/skills/odl-pdf/scripts"
STORE="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite"
ODL5B_DIR="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5b-model-rerank"
OUTPUT_DIR="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5b1-model-rerank-hotfix"
MODEL_ID="MiniMax-M2.7"

echo "=========================================="
echo "ODL-5B.1 Model Rerank Reliability Hotfix"
echo "=========================================="
echo ""

mkdir -p "$OUTPUT_DIR"

# 1. model_response_adapter.py unit tests
echo "[TEST 1] model_response_adapter.py unit tests"
python3 "$SCRIPT_DIR/model_response_adapter.py" --test
echo "  PASS"
echo ""

# 2. test_rerank_prompt_variants.py
echo "[TEST 2] test_rerank_prompt_variants.py (3 variants, 8 queries)"
python3 "$SCRIPT_DIR/test_rerank_prompt_variants.py" \
    --retrieval-store "$STORE" \
    --output-dir "$OUTPUT_DIR" \
    --model-id "$MODEL_ID" 2>&1
echo ""

# 3. analyze_model_rerank_failures.py
echo "[TEST 3] analyze_model_rerank_failures.py"
python3 "$SCRIPT_DIR/analyze_model_rerank_failures.py" \
    --odl5b-dir "$ODL5B_DIR" \
    --odl5b1-dir "$OUTPUT_DIR" \
    --output-json "$OUTPUT_DIR/failure_taxonomy.json" 2>&1
echo ""

# 4. decide_rerank_gate.py
echo "[TEST 4] decide_rerank_gate.py"
VARIANT_RESULTS="$OUTPUT_DIR/variant_test_results.json"
if [ -f "$VARIANT_RESULTS" ]; then
    python3 "$SCRIPT_DIR/decide_rerank_gate.py" \
        --variant-results "$VARIANT_RESULTS" \
        --output-json "$OUTPUT_DIR/gate_decision.json" 2>&1
else
    echo "  SKIP: variant_test_results.json not found"
fi
echo ""

# 5. Print summary
echo "=========================================="
echo "TEST SUMMARY"
echo "=========================================="
echo ""

BEST_VARIANT="unknown"
BEST_COUNT=0
THINKING_ONLY=0
FAKE_IDS=0
TOP1_CHANGED=0
GATE_RESULT="unknown"

if [ -f "$OUTPUT_DIR/gate_decision.json" ]; then
    GATE_RESULT=$(python3 -c "import json; d=json.load(open('$OUTPUT_DIR/gate_decision.json')); print(d['decision'])" 2>/dev/null || echo "unknown")
fi

if [ -f "$VARIANT_RESULTS" ]; then
    BEST_VARIANT=$(python3 -c "import json; d=json.load(open('$VARIANT_RESULTS')); print(d.get('best_variant','unknown'))" 2>/dev/null || echo "unknown")
    BEST_COUNT=$(python3 -c "
import json
d=json.load(open('$VARIANT_RESULTS'))
best=d.get('best_variant','')
if best:
    print(d['variant_results'][best].get('successful_json', 0))
else:
    print(0)
" 2>/dev/null || echo "0")
    THINKING_ONLY=$(python3 -c "
import json
d=json.load(open('$VARIANT_RESULTS'))
best=d.get('best_variant','')
if best:
    print(d['variant_results'][best].get('thinking_only_failures', 0))
else:
    print(0)
" 2>/dev/null || echo "0")
    FAKE_IDS=$(python3 -c "
import json
d=json.load(open('$VARIANT_RESULTS'))
best=d.get('best_variant','')
if best:
    print(d['variant_results'][best].get('fake_id_failures', 0))
else:
    print(0)
" 2>/dev/null || echo "0")
    TOP1_CHANGED=$(python3 -c "
import json
d=json.load(open('$VARIANT_RESULTS'))
best=d.get('best_variant','')
if best:
    print(d['variant_results'][best].get('changed_top1_count', 0))
else:
    print(0)
" 2>/dev/null || echo "0")
fi

echo "  STATUS: COMPLETED"
echo "  Best prompt variant: $BEST_VARIANT"
echo "  Best JSON success count: $BEST_COUNT/8"
echo "  thinking-only failure count: $THINKING_ONLY"
echo "  fake ID count: $FAKE_IDS"
echo "  changed top1 count: $TOP1_CHANGED"
echo "  Decision gate result: $GATE_RESULT"
echo "  Output dir: $OUTPUT_DIR"
echo "  Report path: $HOME/.openclaw/workspace/reports/opendataloader_pdf_integration/ODL5B1_MODEL_RERANK_HOTFIX_REPORT.md"
echo ""