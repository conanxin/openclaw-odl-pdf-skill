#!/usr/bin/env python3
"""
finalize_model_rerank_gate.py — Generate final decision gate from full validation results.
Determines: ENABLE_MODEL_RERANK / CONDITIONAL_MODEL_RERANK / DISABLE_MODEL_RERANK / BLOCKED
"""

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


THRESHOLD_ENABLE = 7  # 7/8 minimum for ENABLE
THRESHOLD_CONDITIONAL = 6  # 6/8 for CONDITIONAL


@dataclass
class GateDecision:
    decision: str
    json_success_count: int
    json_success_rate: float
    thinking_only_count: int
    no_text_count: int
    invalid_json_count: int
    schema_mismatch_count: int
    fake_id_count: int
    model_call_error_count: int
    top1_changed_count: int
    citation_ok_count: int
    missing_citation_count: int
    missing_page_count: int
    missing_bbox_count: int
    reasoning: list
    STATUS: str = ""


def decide_gate(results: dict, q5_diagnosis: dict = None) -> GateDecision:
    """Determine final gate decision."""
    
    total = results.get("total_queries", 8)
    json_success = results.get("successful_json", 0)
    thinking_only = results.get("thinking_only_failures", 0)
    no_text = results.get("no_text_block_failures", 0)
    invalid_json = results.get("invalid_json_failures", 0)
    schema_mismatch = results.get("schema_mismatch_failures", 0)
    fake_ids = results.get("fake_id_failures", 0)
    model_errors = results.get("model_call_errors", 0)
    changed_top1 = results.get("changed_top1_count", 0)
    citation_ok = results.get("citation_backlink_ok", 0)
    missing_cit = results.get("missing_citation", 0)
    missing_pg = results.get("missing_page", 0)
    missing_bbox = results.get("missing_bbox", 0)
    
    json_rate = json_success / total * 100 if total else 0
    reasoning = []
    
    # BLOCKED check
    if model_errors >= total:
        reasoning.append(f"BLOCKED: all {total} model calls failed")
        return GateDecision(
            decision="BLOCKED",
            json_success_count=json_success,
            json_success_rate=json_rate,
            thinking_only_count=thinking_only,
            no_text_count=no_text,
            invalid_json_count=invalid_json,
            schema_mismatch_count=schema_mismatch,
            fake_id_count=fake_ids,
            model_call_error_count=model_errors,
            top1_changed_count=changed_top1,
            citation_ok_count=citation_ok,
            missing_citation_count=missing_cit,
            missing_page_count=missing_pg,
            missing_bbox_count=missing_bbox,
            reasoning=reasoning,
            STATUS="BLOCKED",
        )
    
    # ENABLE check
    if json_success >= THRESHOLD_ENABLE and fake_ids == 0 and citation_ok >= json_success and missing_cit == 0:
        reasoning.append(f"ENABLE_MODEL_RERANK: {json_success}/{total} JSON success (>= {THRESHOLD_ENABLE}/8 threshold)")
        reasoning.append("0 fake IDs, citations intact")
        if changed_top1 > 0:
            reasoning.append(f"model changed top-1 in {changed_top1}/{json_success} queries — meaningful reranking confirmed")
        return GateDecision(
            decision="ENABLE_MODEL_RERANK",
            json_success_count=json_success,
            json_success_rate=json_rate,
            thinking_only_count=thinking_only,
            no_text_count=no_text,
            invalid_json_count=invalid_json,
            schema_mismatch_count=schema_mismatch,
            fake_id_count=fake_ids,
            model_call_error_count=model_errors,
            top1_changed_count=changed_top1,
            citation_ok_count=citation_ok,
            missing_citation_count=missing_cit,
            missing_page_count=missing_pg,
            missing_bbox_count=missing_bbox,
            reasoning=reasoning,
            STATUS="PASS",
        )
    
    # CONDITIONAL check
    if json_success >= THRESHOLD_CONDITIONAL:
        reasoning.append(f"CONDITIONAL_MODEL_RERANK: {json_success}/{total} JSON success (>= {THRESHOLD_CONDITIONAL}/8 threshold)")
        if fake_ids > 0:
            reasoning.append(f"⚠️ WARNING: {fake_ids} fake chunk IDs detected — safety concern")
        if missing_cit > 0:
            reasoning.append(f"⚠️ WARNING: {missing_cit} missing citations")
        if changed_top1 == 0 and json_success > 0:
            reasoning.append("⚠️ NOTE: model did not change any top-1 result despite JSON successes")
        if json_success < THRESHOLD_ENABLE:
            reasoning.append(f"Below {THRESHOLD_ENABLE}/8 ENABLE threshold — requires manual review to proceed to ODL-5C")
        if q5_diagnosis and q5_diagnosis.get("causes"):
            reasoning.append(f"q5 diagnosis: {'; '.join(q5_diagnosis['causes'][:2])}")
        return GateDecision(
            decision="CONDITIONAL_MODEL_RERANK",
            json_success_count=json_success,
            json_success_rate=json_rate,
            thinking_only_count=thinking_only,
            no_text_count=no_text,
            invalid_json_count=invalid_json,
            schema_mismatch_count=schema_mismatch,
            fake_id_count=fake_ids,
            model_call_error_count=model_errors,
            top1_changed_count=changed_top1,
            citation_ok_count=citation_ok,
            missing_citation_count=missing_cit,
            missing_page_count=missing_pg,
            missing_bbox_count=missing_bbox,
            reasoning=reasoning,
            STATUS="PARTIAL",
        )
    
    # DISABLE
    reasoning.append(f"DISABLE_MODEL_RERANK: {json_success}/{total} JSON success (< {THRESHOLD_CONDITIONAL}/8 threshold)")
    if thinking_only > json_success:
        reasoning.append(f"thinking-only failures ({thinking_only}) > JSON successes ({json_success})")
    if fake_ids > 0:
        reasoning.append(f"{fake_ids} fake chunk IDs — safety violation")
    if missing_cit > 0 or missing_bbox > 0:
        reasoning.append("citation/page/bbox integrity issues")
    
    return GateDecision(
        decision="DISABLE_MODEL_RERANK",
        json_success_count=json_success,
        json_success_rate=json_rate,
        thinking_only_count=thinking_only,
        no_text_count=no_text,
        invalid_json_count=invalid_json,
        schema_mismatch_count=schema_mismatch,
        fake_id_count=fake_ids,
        model_call_error_count=model_errors,
        top1_changed_count=changed_top1,
        citation_ok_count=citation_ok,
        missing_citation_count=missing_cit,
        missing_page_count=missing_pg,
        missing_bbox_count=missing_bbox,
        reasoning=reasoning,
        STATUS="FAIL",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--full-results", required=True, type=Path,
                        help="Path to variant_b_full_results.json")
    parser.add_argument("--q5-diagnosis", default=None, type=Path,
                        help="Path to q5_diagnosis.json (optional)")
    parser.add_argument("--output-json", type=Path, help="Output JSON file")
    args = parser.parse_args()
    
    if not args.full_results.exists():
        print(f"[finalize_gate] ERROR: Results not found: {args.full_results}")
        return 1
    
    results = json.load(open(args.full_results))
    
    q5_diagnosis = None
    if args.q5_diagnosis and args.q5_diagnosis.exists():
        q5_diagnosis = json.load(open(args.q5_diagnosis))
    
    decision = decide_gate(results, q5_diagnosis)
    
    print("="*60)
    print("FINAL DECISION GATE")
    print("="*60)
    print(f"  STATUS: {decision.STATUS}")
    print(f"  Decision: {decision.decision}")
    print(f"  JSON success: {decision.json_success_count}/8 ({decision.json_success_rate:.0f}%)")
    print(f"  thinking_only: {decision.thinking_only_count}")
    print(f"  no_text_block: {decision.no_text_count}")
    print(f"  invalid_json: {decision.invalid_json_count}")
    print(f"  schema_mismatch: {decision.schema_mismatch_count}")
    print(f"  fake_chunk_ids: {decision.fake_id_count}")
    print(f"  model_call_errors: {decision.model_call_error_count}")
    print(f"  top1_changed: {decision.top1_changed_count}")
    print(f"  citation_backlink_ok: {decision.citation_ok_count}")
    print(f"  missing_citations: {decision.missing_citation_count}")
    print(f"  missing_pages: {decision.missing_page_count}")
    print(f"  missing_bboxes: {decision.missing_bbox_count}")
    print()
    print("  Reasoning:")
    for r in decision.reasoning:
        print(f"    - {r}")
    print()
    
    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "STATUS": decision.STATUS,
        "decision": decision.decision,
        "json_success_count": decision.json_success_count,
        "json_success_rate": decision.json_success_rate,
        "thinking_only_count": decision.thinking_only_count,
        "no_text_count": decision.no_text_count,
        "invalid_json_count": decision.invalid_json_count,
        "schema_mismatch_count": decision.schema_mismatch_count,
        "fake_id_count": decision.fake_id_count,
        "model_call_error_count": decision.model_call_error_count,
        "top1_changed_count": decision.top1_changed_count,
        "citation_ok_count": decision.citation_ok_count,
        "missing_citation_count": decision.missing_citation_count,
        "missing_page_count": decision.missing_page_count,
        "missing_bbox_count": decision.missing_bbox_count,
        "reasoning": decision.reasoning,
        "variant": "variant_b_compact",
        "model_id": "MiniMax-M2.7",
    }
    
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output_json, "w") as f:
            json.dump(output, f, indent=2)
        print(f"[finalize_gate] Output: {args.output_json}")
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())