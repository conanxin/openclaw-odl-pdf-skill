#!/bin/bash
# odl-pdf skill: smoke_test.sh
# Quick shell smoke test for the skill wrapper.
# Does NOT install dependencies, does NOT read private PDFs.
# Uses only ODL-1 sample PDF.

set -euo pipefail

SKILL_DIR="$HOME/.openclaw/workspace/skills/odl-pdf"
VENV_BIN="$HOME/.openclaw/workspace/tools/opendataloader-pdf/venv/bin"
ODL1_SAMPLE="$HOME/.openclaw/workspace/tools/opendataloader-pdf/inputs/sample_odl1_smoke_test.pdf"
OUTPUT_DIR="$HOME/.openclaw/workspace/outputs/odl-pdf/odl2-smoke-test"
REPORT_DIR="$HOME/.openclaw/workspace/reports/opendataloader_pdf_integration"

echo "=== odl-pdf Smoke Test ==="
echo ""

# Check ODL-1 sample PDF
if [ ! -f "$ODL1_SAMPLE" ]; then
    echo "❌ ODL-1 sample PDF not found: $ODL1_SAMPLE"
    exit 1
fi
echo "✅ ODL-1 sample PDF found"

# Check venv CLI
if [ ! -x "$VENV_BIN/opendataloader-pdf" ]; then
    echo "❌ opendataloader-pdf CLI not found: $VENV_BIN/opendataloader-pdf"
    exit 1
fi
echo "✅ opendataloader-pdf CLI found"

# Check parse_pdf.py
if [ ! -f "$SKILL_DIR/scripts/parse_pdf.py" ]; then
    echo "❌ parse_pdf.py not found: $SKILL_DIR/scripts/parse_pdf.py"
    exit 1
fi
echo "✅ parse_pdf.py found"

# Clean output dir
rm -rf "$OUTPUT_DIR"
mkdir -p "$OUTPUT_DIR"

# Run smoke parse
echo ""
echo "Running parse_pdf.py..."
python3 "$SKILL_DIR/scripts/parse_pdf.py" \
    --input "$ODL1_SAMPLE" \
    --output-dir "$OUTPUT_DIR" \
    --job-id "odl2-smoke-test" \
    --formats markdown,json,html

echo ""
echo "=== Output files ==="
ls -lh "$OUTPUT_DIR/"
ls -lh "$OUTPUT_DIR/logs/" 2>/dev/null || true

# Verify
PASS=true
for fname in document.md document.json document.html extraction_manifest.json; do
    if [ -f "$OUTPUT_DIR/$fname" ]; then
        echo "✅ $fname exists ($(wc -c < "$OUTPUT_DIR/$fname") bytes)"
    else
        echo "❌ $fname missing"
        PASS=false
    fi
done

echo ""
echo "=== Final Result ==="
if [ "$PASS" = true ]; then
    echo "✅ STATUS: PASS"
else
    echo "❌ STATUS: FAIL"
fi

echo ""
echo "Output directory: $OUTPUT_DIR"
echo "Report: $REPORT_DIR/ODL2_SKILL_WRAPPER_REPORT.md"