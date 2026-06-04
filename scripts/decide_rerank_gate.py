#!/usr/bin/env python3
"""
decide_rerank_gate.py — Decision gate for model rerank.
Outputs one of:
- ENABLE_MODEL_RERANK: >= 7/8 JSON success, no fake IDs, citations intact
- CONDITIONAL_MODEL_RERANK: >= 6/8 JSON success but format risk; keyword default
- DISABLE_MODEL_RERANK: < 6/8 or thinking-only frequent or no top-k improvement
- BLOCKED: model not callable
"""

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class GateDecision:
    decision: str
    json_success_count: int
    json_success_rate: float
    thinking_only_count: int
    fake_id_count: int
    top1_changed_count: int
    citation_backlink_ok: int
    missing_citation: int
    missing_page: int
    missing_bbox: int
    reasoning: str
    variant_used: str = ""


THRESHOLD_ENABLE = 7  # 7/8 minimum for ENABLE
THRESHOLD_CONDITIONAL = 6  # 6/8 for CONDITIONAL


def decide(variant_results: dict) -> GateDecision:
    """Determine gate decision based on variant test results."""
    
    best_variant = variant_results.get("best_variant", "unknown")
    best_success = variant_results.get("best_json_success_rate", 0)
    all_results = variant_results.get("variant_results", {})
    
    # Aggregate totals across all variants (use best variant)
    if best_variant and best_variant in all_results:
        best_data = all_results[best_variant]
    else:
        best_data = {}
    
    total = best_data.get("total_queries", 8)
    json_success = best_data.get("successful_json", 0)
    thinking_only = best_data.get("thinking_only_failures", 0)
    no_text_block = best_data.get("no_text_block_failures", 0)
    invalid_json = best_data.get("invalid_json_failures", 0)
    schema_mismatch = best_data.get("schema_mismatch_failures", 0)
    fake_ids = best_data.get("fake_id_failures", 0)
    call_errors = best_data.get("model_call_errors", 0)
    changed_top1 = best_data.get("changed_top1_count", 0)
    citation_ok = best_data.get("citation_backlink_ok", 0)
    missing_cit = best_data.get("missing_citation", 0)
    missing_pg = best_data.get("missing_page", 0)
    missing_bbox = best_data.get("missing_bbox", 0)
    
    json_rate = json_success / total * 100 if total else 0
    total_format_failures = thinking_only + no_text_block + invalid_json + schema_mismatch
    
    reasoning_parts = []
    
    # Check BLOCKED first
    if call_errors >= total:
        return GateDecision(
            decision="BLOCKED",
            json_success_count=json_success,
            json_success_rate=json_rate,
            thinking_only_count=thinking_only,
            fake_id_count=fake_ids,
            top1_changed_count=changed_top1,
            citation_backlink_ok=citation_ok,
            missing_citation=missing_cit,
            missing_page=missing_pg,
            missing_bbox=missing_bbox,
            reasoning="Model not callable (all calls failed)",
            variant_used=best_variant,
        )
    
    # Check ENABLE
    if json_success >= THRESHOLD_ENABLE and fake_ids == 0 and citation_ok == total and missing_cit == 0:
        reasoning_parts.append(f"ENABLE: {json_success}/{total} JSON success, 0 fake IDs, citations intact")
        return GateDecision(
            decision="ENABLE_MODEL_RERANK",
            json_success_count=json_success,
            json_success_rate=json_rate,
            thinking_only_count=thinking_only,
            fake_id_count=fake_ids,
            top1_changed_count=changed_top1,
            citation_backlink_ok=citation_ok,
            missing_citation=missing_cit,
            missing_page=missing_pg,
            missing_bbox=missing_bbox,
            reasoning="; ".join(reasoning_parts),
            variant_used=best_variant,
        )
    
    # Check CONDITIONAL
    if json_success >= THRESHOLD_CONDITIONAL:
        reasoning_parts.append(f"CONDITIONAL: {json_success}/{total} JSON success (>= {THRESHOLD_CONDITIONAL}/8 threshold)")
        if fake_ids > 0:
            reasoning_parts.append(f"WARNING: {fake_ids} fake IDs detected")
        if total_format_failures > json_success:
            reasoning_parts.append(f"WARNING: format failures ({total_format_failures}) > successes ({json_success})")
        if changed_top1 == 0:
            reasoning_parts.append("NOTE: model did not change any top-1 result")
        return GateDecision(
            decision="CONDITIONAL_MODEL_RERANK",
            json_success_count=json_success,
            json_success_rate=json_rate,
            thinking_only_count=thinking_only,
            fake_id_count=fake_ids,
            top1_changed_count=changed_top1,
            citation_backlink_ok=citation_ok,
            missing_citation=missing_cit,
            missing_page=missing_pg,
            missing_bbox=missing_bbox,
            reasoning="; ".join(reasoning_parts),
            variant_used=best_variant,
        )
    
    # DISABLE
    reasoning_parts.append(f"DISABLE: {json_success}/{total} JSON success (< {THRESHOLD_CONDITIONAL}/8 threshold)")
    if thinking_only > json_success:
        reasoning_parts.append(f"thinking-only failures ({thinking_only}) > JSON successes ({json_success})")
    if fake_ids > 0:
        reasoning_parts.append(f"{fake_ids} fake IDs")
    if changed_top1 == 0 and json_success > 0:
        reasoning_parts.append("model did not change any top-1 result despite successes")
    
    return GateDecision(
        decision="DISABLE_MODEL_RERANK",
        json_success_count=json_success,
        json_success_rate=json_rate,
        thinking_only_count=thinking_only,
        fake_id_count=fake_ids,
        top1_changed_count=changed_top1,
        citation_backlink_ok=citation_ok,
        missing_citation=missing_cit,
        missing_page=missing_pg,
        missing_bbox=missing_bbox,
        reasoning="; ".join(reasoning_parts),
        variant_used=best_variant,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant-results", required=True, type=Path,
                        help="Path to variant_test_results.json")
    parser.add_argument("--output-json", type=Path, help="Output JSON file")
    args = parser.parse_args()
    
    if not args.variant_results.exists():
        print(f"[decide_gate] ERROR: Results not found: {args.variant_results}")
        return 1
    
    variant_results = json.load(open(args.variant_results))
    decision = decide(variant_results)
    
    print("="*70)
    print("DECISION GATE")
    print("="*70)
    print(f"\n  Decision: {decision.decision}")
    print(f"  Best variant: {decision.variant_used}")
    print(f"  JSON success: {decision.json_success_count}/8 ({decision.json_success_rate:.0f}%)")
    print(f"  thinking_only failures: {decision.thinking_only_count}")
    print(f"  fake ID count: {decision.fake_id_count}")
    print(f"  top1_changed: {decision.top1_changed_count}")
    print(f"  citation_backlink_ok: {decision.citation_backlink_ok}")
    print(f"  missing_citation: {decision.missing_citation}")
    print(f"  missing_page: {decision.missing_page}")
    print(f"  missing_bbox: {decision.missing_bbox}")
    print(f"\n  Reasoning: {decision.reasoning}")
    print()
    
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output_json, "w") as f:
            json.dump({
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "decision": decision.decision,
                "json_success_count": decision.json_success_count,
                "json_success_rate": decision.json_success_rate,
                "thinking_only_count": decision.thinking_only_count,
                "fake_id_count": decision.fake_id_count,
                "top1_changed_count": decision.top1_changed_count,
                "citation_backlink_ok": decision.citation_backlink_ok,
                "missing_citation": decision.missing_citation,
                "missing_page": decision.missing_page,
                "missing_bbox": decision.missing_bbox,
                "reasoning": decision.reasoning,
                "variant_used": decision.variant_used,
            }, f, indent=2)
        print(f"[decide_gate] Output: {args.output_json}")
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())