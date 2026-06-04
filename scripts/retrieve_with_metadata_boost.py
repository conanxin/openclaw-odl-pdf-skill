#!/usr/bin/env python3
"""
retrieve_with_metadata_boost.py — Keyword retrieval + metadata boost for ODL-5C.

Modes:
  keyword_boost (default): keyword scoring + metadata boost

Metadata boost signals:
  - element_type: table > figure > code > paragraph
  - heading_match: query term in heading path
  - doc_boost: query type matches specific document
"""

import argparse
import json
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent))


MINIMAX_BASE_URL = "<OPENCLAW_CONFIGURED_MODEL_ENDPOINT>"
MODEL_API_KEY = "<YOUR_MODEL_API_KEY>"


ELEMENT_TYPE_BOOST = {
    "table": 2.0,
    "table_row": 1.8,
    "table_cell": 1.8,
    "table_caption": 1.8,
    "figure": 1.3,
    "figure_caption": 1.3,
    "code": 1.2,
    "list_item": 1.1,
    "paragraph": 1.0,
    "section_header": 0.9,
    "title": 0.8,
}

# Query type → doc boost mapping
QUERY_TYPE_DOC_BOOST = {
    "table": ["bert_pre_training", "arc_prize"],
    "benchmark": ["bert_pre_training", "arc_prize"],
    "attention": ["attention_is_all_you_need"],
    "bert": ["bert_pre_training"],
    "arc": ["arc_prize"],
}


def python_keyword_score(text: str, query_words: list[str]) -> float:
    if not text or not query_words:
        return 0.0
    text_lower = text.lower()
    score = 0.0
    for word in query_words:
        count = text_lower.count(word.lower())
        if count > 0:
            score += 1.0 + 0.3 * (count - 1) if count > 1 else 1.0
    return score


def detect_query_type(query: str) -> list[str]:
    query_lower = query.lower()
    types = []
    if any(w in query_lower for w in ["table", "tables", "compare", "comparison"]):
        types.append("table")
    if any(w in query_lower for w in ["benchmark", "benchmarks", "score", "scores", "accuracy", "bleu", "performance", "results"]):
        types.append("benchmark")
    if any(w in query_lower for w in ["attention", "transformer"]):
        types.append("attention")
    if any(w in query_lower for w in ["bert", "masked", "pre-training", "pre training"]):
        types.append("bert")
    if any(w in query_lower for w in ["arc", "prize"]):
        types.append("arc")
    if any(w in query_lower for w in ["architecture", "structure", "layer", "layers"]):
        types.append("architecture")
    return types


def resolve_citations(conn: sqlite3.Connection, citation_ids: list[str]) -> list[dict]:
    """Resolve citation IDs to full citation records with page_number, bbox, text_preview."""
    if not citation_ids:
        return []
    placeholders = ",".join("?" * len(citation_ids))
    rows = conn.execute(f"""
        SELECT citation_id, page_number, bbox_json, element_type, text_preview
        FROM citations WHERE citation_id IN ({placeholders})
    """, citation_ids).fetchall()
    result = []
    for r in rows:
        bbox_raw = r[2]
        try:
            bbox = json.loads(bbox_raw) if bbox_raw else None
        except Exception:
            bbox = bbox_raw
        result.append({
            "citation_id": r[0],
            "page_number": r[1],
            "bbox": bbox,
            "element_type": r[3],
            "text_preview": r[4],
        })
    return result


@dataclass
class CandidateChunk:
    chunk_id: str
    doc_id: str
    score_keyword: float
    score_boost: float
    score_total: float
    boost_reasons: list
    text_preview: str
    page_numbers: list
    citation_ids: list
    citations: list
    heading_path: list
    element_types: list


def retrieve(
    retrieval_store: Path,
    query: str,
    candidate_k: int = 20,
    top_k: int = 8,
    mode: str = "keyword_boost",
) -> list[dict]:
    """
    Main retrieval function.
    Returns top_k candidates with full metadata and resolved citations.
    """
    conn = sqlite3.connect(str(retrieval_store))
    
    query_words = [w.strip() for w in query.split() if w.strip()]
    query_types = detect_query_type(query)
    
    # Fetch all chunks
    rows = conn.execute("""
        SELECT chunk_id, doc_id, text, page_numbers_json, citation_ids_json,
               source_pdf, heading_path_json, element_types_json
        FROM chunks
    """).fetchall()
    
    candidates = []
    for row in rows:
        text = row[2] or ""
        citation_ids = json.loads(row[4]) if row[4] and row[4] not in ("[]", "") else []
        
        # Keyword score
        score_kw = python_keyword_score(text, query_words)
        
        # Metadata boosts
        boost = 1.0
        boost_reasons = []
        
        elem_types = json.loads(row[7]) if row[7] and row[7] not in ("[]", "") else []
        heading_path = json.loads(row[6]) if row[6] and row[6] not in ("[]", "") else []
        
        # Element type boost
        if elem_types:
            primary_type = elem_types[0] if elem_types else "paragraph"
            type_boost = ELEMENT_TYPE_BOOST.get(primary_type, 1.0)
            if type_boost > 1.0:
                boost *= type_boost
                boost_reasons.append(f"elem_type_{primary_type}*{type_boost:.1f}")
        
        # Table query boost
        if "table" in query_types and elem_types:
            if any("table" in et.lower() for et in elem_types):
                boost *= 1.5
                boost_reasons.append("table_query_match*1.5")
        
        # Benchmark query boost
        if "benchmark" in query_types:
            text_lower = text.lower()
            benchmark_keywords = ["score", "accuracy", "bleu", "benchmark", "result", "%", "glue", "squad"]
            benchmark_hits = sum(1 for kw in benchmark_keywords if kw in text_lower)
            if benchmark_hits >= 2:
                boost *= 1.3
                boost_reasons.append(f"benchmark_signal*{1.3}")
        
        # Heading match boost
        if heading_path:
            heading_text = " ".join(heading_path).lower()
            heading_matches = sum(1 for w in query_words if w in heading_text)
            if heading_matches > 0:
                boost *= (1.0 + 0.2 * heading_matches)
                boost_reasons.append(f"heading_match+{heading_matches}")
        
        # Doc boost
        doc_id = row[1]
        for qtype in query_types:
            boosted_docs = QUERY_TYPE_DOC_BOOST.get(qtype, [])
            if any(bd in doc_id for bd in boosted_docs):
                boost *= 1.4
                boost_reasons.append(f"doc_boost_{qtype}*1.4")
                break
        
        # Query word in text boost
        text_lower = text.lower()
        query_hits = sum(1 for w in query_words if w in text_lower)
        if query_hits >= 3:
            boost *= 1.2
            boost_reasons.append(f"query_hits_{query_hits}*1.2")
        
        score_total = score_kw * boost
        
        # Truncate text for preview
        text_preview = text[:300].replace("\n", " ").strip()
        if len(text) > 300:
            text_preview += "..."
        
        # Resolve citations
        citations = resolve_citations(conn, citation_ids)
        
        candidates.append({
            "chunk_id": row[0],
            "doc_id": doc_id,
            "score_keyword": round(score_kw, 4),
            "score_boost": round(boost, 4),
            "score_total": round(score_total, 4),
            "boost_reasons": boost_reasons,
            "text_preview": text_preview,
            "page_numbers": json.loads(row[3]) if row[3] else [],
            "citation_ids": citation_ids,
            "citations": citations,
            "heading_path": heading_path,
            "element_types": elem_types,
        })
    
    # Sort by total score
    candidates.sort(key=lambda x: x["score_total"], reverse=True)
    
    conn.close()
    
    # Return top_k
    return candidates[:top_k]


def safe_model_rerank(query: str, candidates: list[dict], model_id: str = "MiniMax-M2.7") -> dict:
    """
    Attempt model rerank. SAFE — returns (status, result_or_error).
    NEVER reads from thinking block. Only reads text block.
    Falls back immediately on ANY failure.
    """
    import time
    import urllib.request
    import urllib.error
    
    # Use top 8 candidates for rerank
    top_candidates = candidates[:8]
    
    compact = []
    for i, c in enumerate(top_candidates):
        preview = c["text"][:200].replace("\n", " ").strip() if c.get("text") else c.get("text_preview", "")[:200]
        elem_types = list(set(c.get("element_types", [])))[:2]
        heading = "/".join(c.get("heading_path", [])[-2:]) if c.get("heading_path") else ""
        compact.append(
            f"[{i}] chunk_id={c['chunk_id']} doc={c['doc_id']} pages={c['page_numbers']} type={elem_types} heading={heading} preview=\"{preview}\""
        )
    
    candidates_text = "\n".join(compact)
    num = len(top_candidates)
    
    prompt = "\n".join([
        f'Query: "{query}"',
        "",
        "Candidates:",
        candidates_text,
        "",
        'JSON ONLY:',
        '{\'"query\'": ' + f'"{query}"' + ', "ranked_results": [{"chunk_id": "...", "relevance_score": 0-100, "reason": "..."}]}',
        "",
        f"Include all {num} chunks. Use EXACT chunk_ids. Output only the JSON.",
    ])
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {MODEL_API_KEY}",
        "User-Agent": "openclaw-odl/1.0",
    }
    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 2048,
        "temperature": 0.1,
    }
    req = urllib.request.Request(
        f"{MINIMAX_BASE_URL}/messages",
        data=json.dumps(payload).encode(),
        headers=headers,
        method="POST"
    )
    
    try:
        start = time.time()
        with urllib.request.urlopen(req, timeout=45) as resp:
            elapsed = time.time() - start
            result = json.loads(resp.read().decode())
        
        # Parse — ONLY from text block
        text_content = None
        thinking_len = 0
        
        if "content" in result and isinstance(result.get("content"), list):
            for item in result["content"]:
                if item.get("type") == "text":
                    text_content = item.get("text", "").strip()
                elif item.get("type") == "thinking":
                    thinking_len = len(item.get("thinking", ""))
        
        if not text_content:
            return {
                "status": "thinking_only",
                "error": f"Model returned no text block (thinking_len={thinking_len})",
                "elapsed_ms": int(elapsed * 1000),
            }
        
        # Try to parse JSON from text block
        if text_content.startswith("```"):
            lines = text_content.split("\n")
            text_content = "\n".join(lines[1:-1])
        
        try:
            parsed = json.loads(text_content)
            if "ranked_results" not in parsed:
                return {"status": "no_json", "error": "text block JSON has no ranked_results", "elapsed_ms": int(elapsed * 1000)}
            return {"status": "success", "result": parsed, "elapsed_ms": int(elapsed * 1000)}
        except json.JSONDecodeError:
            start_pos = text_content.find("{")
            end_pos = text_content.rfind("}") + 1
            if start_pos >= 0 and end_pos > start_pos:
                try:
                    parsed = json.loads(text_content[start_pos:end_pos])
                    if "ranked_results" in parsed:
                        return {"status": "success", "result": parsed, "elapsed_ms": int(elapsed * 1000)}
                except json.JSONDecodeError:
                    pass
            return {"status": "no_json", "error": f"text block has no parseable JSON (text_len={len(text_content)})", "elapsed_ms": int(elapsed * 1000)}
    
    except urllib.error.HTTPError as e:
        body = e.read().decode() if e.fp else ""
        return {"status": "http_error", "error": f"HTTP {e.code}: {body[:100]}"}
    except TimeoutError:
        return {"status": "timeout", "error": "Request timed out after 45s"}
    except Exception as e:
        return {"status": "error", "error": str(e)[:100]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrieval-store", required=True, type=Path)
    parser.add_argument("--query", required=True)
    parser.add_argument("--candidate-k", type=int, default=20)
    parser.add_argument("--top-k", type=int, default=8)
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--mode", default="keyword_boost")
    args = parser.parse_args()
    
    results = retrieve(
        args.retrieval_store,
        args.query,
        candidate_k=args.candidate_k,
        top_k=args.top_k,
        mode=args.mode,
    )
    
    output = {
        "query": args.query,
        "mode": args.mode,
        "candidate_k": args.candidate_k,
        "top_k": args.top_k,
        "candidates": results,
    }
    
    print(json.dumps(output, indent=2, ensure_ascii=False))
    
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output_json, "w") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())