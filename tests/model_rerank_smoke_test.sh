#!/usr/bin/env bash
set -euo pipefail

SKILL_DIR="$HOME/.openclaw/workspace/skills/odl-pdf"
ODL5A_STORE="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite"
ODL5A_EVAL="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/retrieval_eval_results.json"
OUTPUT_DIR="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5b-model-rerank"
REPORT_DIR="$HOME/.openclaw/workspace/reports/opendataloader_pdf_integration"

mkdir -p "$OUTPUT_DIR"

echo "=== ODL-5B: Model Rerank Baseline ==="
echo ""

# Step 1: Inspect OpenClaw model capabilities
echo "=== Step 1: Inspect OpenClaw Model Capabilities ==="
python3 "$SKILL_DIR/scripts/inspect_openclaw_model_capabilities.py"
CAPABILITY_RESULT=$?

if [ $CAPABILITY_RESULT -ne 0 ]; then
    echo "⚠️ OpenClaw model capability inspection returned non-zero — continuing anyway"
fi

echo ""

# Step 2: Run smoke test queries
echo "=== Step 2: Run Model Rerank Smoke Test ==="

QUERIES=(
    "What is the role of attention in transformer models?"
    "How does BERT pre-training work?"
    "What is masked language modeling?"
    "What benchmark results are reported?"
    "Which tables compare model performance?"
    "What does the ARC Prize report say about benchmark progress?"
    "How are transformer architectures structured?"
    "Which document discusses multi-column scientific paper layout?"
)

SUCCESS_COUNT=0
FAIL_COUNT=0

for i in "${!QUERIES[@]}"; do
    qnum=$((i+1))
    query="${QUERIES[$i]}"
    short_query=$(echo "$query" | cut -d'?' -f1 | tr ' ' '_' | head -c 40)
    
    echo "--- Query $qnum: ${query:0:60}... ---"
    
    python3 "$SKILL_DIR/scripts/query_model_rerank.py" \
        --retrieval-store "$ODL5A_STORE" \
        --query "$query" \
        --candidate-k 20 \
        --top-k 5 \
        --output-json "$OUTPUT_DIR/q${qnum}_${short_query}.json" \
        --output-md "$OUTPUT_DIR/q${qnum}_${short_query}.md" \
        --model-id "MiniMax-M2.7" 2>&1
    
    if [ $? -eq 0 ]; then
        SUCCESS_COUNT=$((SUCCESS_COUNT+1))
        echo "  ✅ Query $qnum succeeded"
    else
        FAIL_COUNT=$((FAIL_COUNT+1))
        echo "  ❌ Query $qnum failed"
    fi
    echo ""
done

echo "=== Model Rerank Summary: $SUCCESS_COUNT/${#QUERIES[@]} succeeded ==="
echo ""

# Step 3: Run evaluation
echo "=== Step 3: Evaluate Model Rerank ==="
python3 "$SKILL_DIR/scripts/evaluate_model_rerank.py" \
    --store "$ODL5A_STORE" \
    --output-dir "$OUTPUT_DIR" \
    --model-id "MiniMax-M2.7" 2>&1

echo ""

# Step 4: Compare with keyword baseline
echo "=== Step 4: Compare Keyword vs Model Rerank ==="
if [ -f "$ODL5A_EVAL" ]; then
    python3 "$SKILL_DIR/scripts/compare_keyword_vs_model_rerank.py" \
        --odl5a-eval-json "$ODL5A_EVAL" \
        --odl5b-eval-json "$OUTPUT_DIR/model_rerank_eval_results.json" \
        --output-dir "$OUTPUT_DIR" 2>&1
else
    echo "⚠️ ODL-5A eval JSON not found, skipping comparison"
fi

echo ""

# Step 5: Validate outputs
echo "=== Step 5: Validate Model Rerank Outputs ==="
python3 "$SKILL_DIR/scripts/validate_model_rerank_outputs.py" \
    --store "$ODL5A_STORE" \
    --input-dir "$OUTPUT_DIR" 2>&1

VALIDATE_RESULT=$?

echo ""
echo "=== DONE ==="
echo "STATUS: $([ $VALIDATE_RESULT -eq 0 ] && echo 'PASS' || echo 'PARTIAL')"
echo "Model rerank successes: $SUCCESS_COUNT/${#QUERIES[@]}"
echo "Output: $OUTPUT_DIR"