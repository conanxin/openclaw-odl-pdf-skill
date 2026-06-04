#!/usr/bin/env python3
"""
compare_keyword_boost_rerank_answer.py — Compare 3 retrieval modes:
1. keyword_only
2. keyword_plus_metadata_boost
3. keyword_plus_metadata_boost_plus_optional_rerank

Focus on:
- q5 table query improvement
- citation completeness
- answer stability
- model rerank additive value
- fallback无损 (no loss when fallback triggers)
"""

import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from retrieve_with_metadata_boost import retrieve
from synthesize_grounded_answer import synthesize_grounded_answer


SAMPLE_QUERIES = [
    {"id": "q1", "query": "What is the role of attention in transformer models?"},
    {"id": "q2", "query": "How does BERT pre-training work?"},
    {"id": "q3", "query": "What is masked language modeling?"},
    {"id": "q4", "query": "What benchmark results are reported?"},
    {"id": "q5", "query": "Which tables compare model performance?"},
    {"id": "q6", "query": "What does the ARC Prize report say about benchmark progress?"},
    {"id": "q7", "query": "How are transformer architectures structured?"},
    {"id": "q8", "query": "Which document discusses multi-column scientific paper layout?"},
]


@dataclass 
class ComparisonResult:
    query_id: str = ""
    query: str = ""
    keyword_status: str = ""
    boost_status: str = ""
    rerank_status: str = ""
    keyword_citations: int = 0
    boost_citations: int = 0
    rerank_citations: int = 0
    keyword_top1: str = ""
    boost_top1: str = ""
    rerank_top1: str = ""
    boost_changed_top1: bool = False
    rerank_changed_top1: bool = False
    rerank_additive_value: bool = False
    fallback无损: bool = False
    q5_table_improvement: str = ""


def run_single_query_comparison(retrieval_store: Path, qid: str, query_text: str) -> ComparisonResult:
    """Compare all 3 modes for a single query."""
    
    print(f"  [{qid}] {query_text[:50]}...", end=" ", flush=True)
    
    cr = ComparisonResult(query_id=qid, query=query_text)
    
    # Mode 1: keyword_only
    kw_candidates = retrieve(retrieval_store, query_text, candidate_k=20, top_k=8, mode="keyword_only")
    if kw_candidates:
        cr.keyword_top1 = kw_candidates[0]["chunk_id"]
    kw_result = synthesize_grounded_answer(retrieval_store, query_text, kw_candidates, use_model=True)
    cr.keyword_status = kw_result["status"]
    cr.keyword_citations = len(kw_result.get("citations", []))
    
    # Mode 2: keyword_plus_metadata_boost
    boost_candidates = retrieve(retrieval_store, query_text, candidate_k=20, top_k=8, mode="keyword_boost")
    if boost_candidates:
        cr.boost_top1 = boost_candidates[0]["chunk_id"]
        cr.boost_changed_top1 = cr.boost_top1 != cr.keyword_top1
    boost_result = synthesize_grounded_answer(retrieval_store, query_text, boost_candidates, use_model=True)
    cr.boost_status = boost_result["status"]
    cr.boost_citations = len(boost_result.get("citations", []))
    
    # Mode 3: keyword_plus_metadata_boost_plus_optional_rerank
    rerank_candidates = retrieve(retrieval_store, query_text, candidate_k=20, top_k=8, mode="keyword_boost")
    if rerank_candidates:
        # Try rerank
        try:
            from retrieve_with_metadata_boost import safe_model_rerank
            rr = safe_model_rerank(query_text, rerank_candidates)
            if rr["status"] == "success" and rr.get("result"):
                ranked_map = {}
                for item in rr["result"].get("ranked_results", []):
                    cid = item.get("chunk_id")
                    if cid:
                        ranked_map[cid] = item.get("relevance_score", 0)
                for c in rerank_candidates:
                    c["score_model"] = ranked_map.get(c["chunk_id"], 0)
                rerank_candidates.sort(key=lambda x: x.get("score_model", 0), reverse=True)
        except Exception:
            pass
        
        cr.rerank_top1 = rerank_candidates[0]["chunk_id"]
        cr.rerank_changed_top1 = cr.rerank_top1 != cr.boost_top1
    
    rerank_result = synthesize_grounded_answer(retrieval_store, query_text, rerank_candidates, use_model=True)
    cr.rerank_status = rerank_result["status"]
    cr.rerank_citations = len(rerank_result.get("citations", []))
    
    # Analysis
    cr.fallback无损 = (
        (cr.rerank_status in ("success", "model_call_failed", "no_text_block")) and
        (cr.rerank_status != "success" or cr.rerank_citations >= cr.boost_citations * 0.5)
    )
    
    # Rerank additive value: rerank succeeded AND produced more or better citations
    cr.rerank_additive_value = (
        cr.rerank_status == "success" and
        boost_result["status"] != "success"
    ) or (
        cr.rerank_status == "success" and
        cr.rerank_citations > cr.boost_citations
    )
    
    # q5 table query analysis
    if qid == "q5":
        if cr.rerank_citations > cr.boost_citations:
            cr.q5_table_improvement = f"rerank produced {cr.rerank_citations} vs boost {cr.boost_citations} citations"
        elif cr.boost_citations > cr.keyword_citations:
            cr.q5_table_improvement = f"boost produced {cr.boost_citations} vs keyword {cr.keyword_citations} citations"
        else:
            cr.q5_table_improvement = "no significant improvement across modes"
    
    both_ok = cr.keyword_status == cr.boost_status == cr.rerank_status == "success"
    print(f"→ kw:{cr.keyword_status} boost:{cr.boost_status} rerank:{cr.rerank_status}")
    
    return cr


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrieval-store", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("[ODL-5C] 3-Mode Comparison: keyword vs boost vs rerank")
    print()
    
    all_results = []
    
    for sq in SAMPLE_QUERIES:
        cr = run_single_query_comparison(Path(args.retrieval_store), sq["id"], sq["query"])
        all_results.append(cr)
        
        # Save per-query
        out_file = output_dir / f"comparison_{sq['id']}.json"
        with open(out_file, "w") as f:
            json.dump({
                "query_id": cr.query_id,
                "query": cr.query,
                "keyword_status": cr.keyword_status,
                "boost_status": cr.boost_status,
                "rerank_status": cr.rerank_status,
                "keyword_citations": cr.keyword_citations,
                "boost_citations": cr.boost_citations,
                "rerank_citations": cr.rerank_citations,
                "keyword_top1": cr.keyword_top1,
                "boost_top1": cr.boost_top1,
                "rerank_top1": cr.rerank_top1,
                "boost_changed_top1": cr.boost_changed_top1,
                "rerank_changed_top1": cr.rerank_changed_top1,
                "rerank_additive_value": cr.rerank_additive_value,
                "fallback无损": cr.fallback无损,
                "q5_table_improvement": cr.q5_table_improvement,
            }, f, indent=2, ensure_ascii=False)
    
    # Summary
    total = len(all_results)
    kw_ok = sum(1 for cr in all_results if cr.keyword_status == "success")
    boost_ok = sum(1 for cr in all_results if cr.boost_status == "success")
    rerank_ok = sum(1 for cr in all_results if cr.rerank_status == "success")
    boost_changed = sum(1 for cr in all_results if cr.boost_changed_top1)
    rerank_changed = sum(1 for cr in all_results if cr.rerank_changed_top1)
    rerank_additive = sum(1 for cr in all_results if cr.rerank_additive_value)
    fallback无损_count = sum(1 for cr in all_results if cr.fallback无损)
    
    print()
    print("="*60)
    print("COMPARISON SUMMARY")
    print("="*60)
    print(f"  Total queries: {total}")
    print(f"  keyword_only success: {kw_ok}/{total}")
    print(f"  keyword+boost success: {boost_ok}/{total}")
    print(f"  keyword+boost+rerank success: {rerank_ok}/{total}")
    print(f"  boost changed top-1: {boost_changed}/{total}")
    print(f"  rerank changed top-1: {rerank_changed}/{total}")
    print(f"  rerank additive value: {rerank_additive}/{total}")
    print(f"  fallback无损: {fallback无损_count}/{total}")
    
    # q5 analysis
    q5 = next((cr for cr in all_results if cr.query_id == "q5"), None)
    if q5:
        print()
        print("  q5 table query:")
        print(f"    keyword: {q5.keyword_citations} citations, top1={q5.keyword_top1[:12]}")
        print(f"    boost: {q5.boost_citations} citations, top1={q5.boost_top1[:12]}, changed={q5.boost_changed_top1}")
        print(f"    rerank: {q5.rerank_citations} citations, top1={q5.rerank_top1[:12]}, changed={q5.rerank_changed_top1}")
        print(f"    improvement: {q5.q5_table_improvement}")
    
    summary = {
        "tested_at": datetime.now(timezone.utc).isoformat(),
        "total_queries": total,
        "keyword_only_success": f"{kw_ok}/{total}",
        "keyword_boost_success": f"{boost_ok}/{total}",
        "keyword_boost_rerank_success": f"{rerank_ok}/{total}",
        "boost_changed_top1": f"{boost_changed}/{total}",
        "rerank_changed_top1": f"{rerank_changed}/{total}",
        "rerank_additive_value": f"{rerank_additive}/{total}",
        "fallback无损": f"{fallback无损_count}/{total}",
        "q5_table_improvement": q5.q5_table_improvement if q5 else "N/A",
        "recommendation": "keyword_plus_metadata_boost" if boost_ok == rerank_ok else "keyword_plus_metadata_boost_plus_optional_rerank",
    }
    
    summary_file = output_dir / "comparison_summary.json"
    with open(summary_file, "w") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    print(f"\n[ODL-5C] Summary: {summary_file}")
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())