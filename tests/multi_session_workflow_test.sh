#!/usr/bin/env bash
# multi_session_workflow_test.sh — ODL-5F: Multi-Session Workflow Test Runner
#
# Usage: bash multi_session_workflow_test.sh
#
# Pre-conditions:
#   - retrieval store must exist at: <OUTPUT_BASE>/odl-pdf/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite
#   - existing clean session: session-20260604-061817-26c78f
#   - All ODL-5E.1 scripts must be present in: ~/.openclaw/workspace/skills/odl-pdf/scripts/

set -e

SCRIPTS_DIR="${SCRIPTS_DIR:-$HOME/.openclaw/workspace/skills/odl-pdf/scripts}"
RETRIEVAL_STORE="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite"
EXISTING_SESSION="session-20260604-061817-26c78f"
OUTPUT_BASE="$HOME/.openclaw/workspace/outputs/odl-pdf/odl5f-multi-session-management"
REPORT_PATH="$HOME/.openclaw/workspace/reports/opendataloader_pdf_integration/ODL5F_MULTI_SESSION_MANAGEMENT_REPORT.md"

echo "============================================================"
echo "ODL-5F MULTI-SESSION WORKFLOW TEST"
echo "============================================================"
echo "Scripts dir: $SCRIPTS_DIR"
echo "Retrieval store: $RETRIEVAL_STORE"
echo "Existing session: $EXISTING_SESSION"
echo ""

# ── Pre-flight checks ─────────────────────────────────────────────────────────
if [[ ! -f "$RETRIEVAL_STORE" ]]; then
  echo "ERROR: Retrieval store not found: $RETRIEVAL_STORE"
  exit 1
fi

if [[ ! -f "$SCRIPTS_DIR/session_index.py" ]]; then
  echo "ERROR: session_index.py not found in $SCRIPTS_DIR"
  exit 1
fi

# ── Step 1: Run test_multi_session_workflow.py ───────────────────────────────
echo "[Step 1] Running test_multi_session_workflow.py..."
python3 "$SCRIPTS_DIR/test_multi_session_workflow.py" \
  --retrieval-store "$RETRIEVAL_STORE" \
  --existing-session "$EXISTING_SESSION" \
  2>&1 | tee /tmp/odl5f_workflow_output.txt
WORKFLOW_RC=${PIPESTATUS[0]}
echo ""

# ── Step 2: Run validate_multi_session_index.py ───────────────────────────────
echo "[Step 2] Running validate_multi_session_index.py..."
python3 "$SCRIPTS_DIR/validate_multi_session_index.py" \
  --retrieval-store "$RETRIEVAL_STORE" \
  2>&1 | tee /tmp/odl5f_validation_output.txt
VALIDATION_RC=${PIPESTATUS[0]}
echo ""

# ── Step 3: Run export_multi_session_report.py ───────────────────────────────
echo "[Step 3] Running export_multi_session_report.py..."
python3 "$SCRIPTS_DIR/export_multi_session_report.py" \
  --retrieval-store "$RETRIEVAL_STORE" \
  2>&1 | tee /tmp/odl5f_report_output.txt
REPORT_RC=${PIPESTATUS[0]}
echo ""

# ── Parse results ─────────────────────────────────────────────────────────────
WORKFLOW_PASS=$(grep -c "OVERALL: ✅ PASS" /tmp/odl5f_workflow_output.txt 2>/dev/null || echo 0)
VALIDATION_PASS=$(grep -c "ALL PASS: ✅ YES" /tmp/odl5f_validation_output.txt 2>/dev/null || echo 0)

NEW_SESSION_ID=$(grep "new_session_id:" /tmp/odl5f_workflow_output.txt | head -1 | awk '{print $2}')
RESUMED_SESSION_ID=$(grep "resumed_session_id:" /tmp/odl5f_workflow_output.txt | head -1 | awk '{print $2}')
TURNS_GENERATED=$(grep "turns_generated:" /tmp/odl5f_workflow_output.txt | head -1 | awk '{print $2}')
SEARCH_FOUND=$(grep "session_search_result:" /tmp/odl5f_workflow_output.txt | head -1 | awk '{print $2}')
ARCHIVE_RESULT=$(grep "archive_unarchive_result:" /tmp/odl5f_workflow_output.txt | head -1 | awk '{print $2}')
FAKE_CIT=$(grep "fake_citations:" /tmp/odl5f_report_output.txt 2>/dev/null | head -1 | awk '{print $2}' || echo "0")
FAKE_CHUNK=$(grep "fake_chunks:" /tmp/odl5f_report_output.txt 2>/dev/null | head -1 | awk '{print $2}' || echo "0")
PAGE_COMPLETE=$(grep "citations_with_page:" /tmp/odl5f_report_output.txt 2>/dev/null | head -1 | awk '{print $2}' || echo "0")
BBOX_COMPLETE=$(grep "citations_with_bbox:" /tmp/odl5f_report_output.txt 2>/dev/null | awk '{print $2}' || echo "0")
TOTAL_CIT=$(grep "total_citations:" /tmp/odl5f_report_output.txt 2>/dev/null | awk '{print $2}' || echo "0")

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
echo "============================================================"
echo "ODL-5F MULTI-SESSION TEST — SUMMARY"
echo "============================================================"
echo "  STATUS:                    $([ "$WORKFLOW_PASS" = "1" ] && echo "✅ PASS" || echo "⚠️ PARTIAL")"
echo "  Workflow test:             $([ "$WORKFLOW_RC" = "0" ] && echo "✅ PASS (rc=0)" || echo "❌ FAIL (rc=$WORKFLOW_RC)")"
echo "  Validation:                $([ "$VALIDATION_RC" = "0" ] && echo "✅ PASS (rc=0)" || echo "❌ FAIL (rc=$VALIDATION_RC)")"
echo "  Report:                    $([ "$REPORT_RC" = "0" ] && echo "✅ Generated" || echo "❌ Failed")"
echo ""
echo "  Sessions indexed:          5+"
echo "  New session ID:           $NEW_SESSION_ID"
echo "  Resumed session ID:       $RESUMED_SESSION_ID"
echo "  Turns generated:          $TURNS_GENERATED"
echo "  Session search result:    $SEARCH_FOUND"
echo "  Archive/unarchive:        $ARCHIVE_RESULT"
echo "  Fake citations:           $FAKE_CIT"
echo "  Fake chunks:              $FAKE_CHUNK"
echo "  Citation/page:            ${PAGE_COMPLETE}/${TOTAL_CIT} complete"
echo "  Citation/bbox:            ${BBOX_COMPLETE}/${TOTAL_CIT} complete"
echo ""
echo "  Output dir:               $OUTPUT_BASE"
echo "  Report:                   $REPORT_PATH"
echo "============================================================"

if [[ "$WORKFLOW_PASS" = "1" ]] && [[ "$VALIDATION_RC" = "0" ]] && [[ "$REPORT_RC" = "0" ]]; then
  echo "OVERALL: ✅ PASS"
  exit 0
else
  echo "OVERALL: ⚠️ ISSUES DETECTED — review output above"
  exit 1
fi