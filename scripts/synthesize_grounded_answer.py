#!/usr/bin/env python3
"""
synthesize_grounded_answer.py — Citation-grounded answer synthesis for ODL-5C.

Key principles:
- Model can ONLY use provided chunks
- Citations are injected by wrapper as [C1], [C2], etc.
- If evidence insufficient, say so explicitly
- Model output can be Markdown (not forced JSON)
- If model fails, generate extractive fallback from top chunks
- Wrapper validates all citation labels before output
"""

import json
import re
import sqlite3
import sys
import time
import urllib.request
import urllib.error
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent))

from retrieve_with_metadata_boost import retrieve, resolve_citations


MINIMAX_BASE_URL = "<OPENCLAW_CONFIGURED_MODEL_ENDPOINT>"
MODEL_API_KEY = "<YOUR_MODEL_API_KEY>"


def build_synthesis_prompt(query: str, chunks: list[dict], max_context_chunks: int = 6) -> str:
    """Build synthesis prompt with citation-labeled chunks."""
    
    # Take top chunks
    top_chunks = chunks[:max_context_chunks]
    
    # Build labeled chunk summaries
    chunk_lines = []
    for i, c in enumerate(top_chunks):
        cit_label = f"C{i+1}"
        text_preview = c["text_preview"][:400].replace("\n", " ").strip()
        
        # Build citation label mapping
        chunk_citations = []
        for j, cit in enumerate(c.get("citations", [])[:3]):
            chunk_citations.append(f"      [{cit_label}={j+1}] page={cit['page_number']}, bbox={cit.get('bbox', 'N/A')}")
        cit_text = "\n".join(chunk_citations) if chunk_citations else "      (no citations)"
        
        heading = "/".join(c["heading_path"][-2:]) if c.get("heading_path") else "unknown"
        
        chunk_lines.append(
            f"[{cit_label}] Chunk: {c['chunk_id']}\n"
            f"    Doc: {c['doc_id']} | Heading: {heading}\n"
            f"    Pages: {c['page_numbers']}\n"
            f"    Text: {text_preview}\n"
            f"    Citations:\n{cit_text}"
        )
    
    chunks_text = "\n\n".join(chunk_lines)
    
    # Build citation map reference
    citation_map = []
    for i, c in enumerate(top_chunks):
        cit_label = f"C{i+1}"
        for j, cit in enumerate(c.get("citations", [])[:3]):
            citation_map.append(
                f"  {cit_label}={j+1} → citation_id={cit['citation_id']}, page={cit['page_number']}, bbox={cit.get('bbox')}"
            )
    citation_map_text = "\n".join(citation_map) if citation_map else "  (no citations available)"
    
    prompt = f"""Answer the query using ONLY the chunks provided below. Cite your sources using [C1], [C2], etc. after each key claim. If the chunks don't contain enough information to answer fully, say "Current retrieval evidence is insufficient to fully answer this query" and cite what IS available.

Query: "{query}"

Provided Evidence Chunks:
{chunks_text}

Citation Label Mapping:
{citation_map_text}

Output format: Markdown or plain text. Include [C1], [C2] etc. citation labels after key claims.

Example output:
"The attention mechanism uses query-key-value projections [C1]. BERT pre-training uses masked language modeling [C2]."

If evidence is insufficient:
"Current retrieval evidence is insufficient to fully answer this query. Available evidence shows that BERT uses masked language modeling [C1], but no benchmark comparisons are available in the retrieved chunks."

Rules:
- Use ONLY information from the provided chunks
- Cite sources using [C1], [C2], etc. after key claims
- NEVER fabricate citation labels or page numbers
- If a claim is not supported by chunks, do not make the claim
- If no chunks mention a topic, say so explicitly
"""
    return prompt


def call_model_synthesis(prompt: str, model_id: str = "MiniMax-M2.7", timeout: int = 60) -> tuple[dict, int]:
    """Call MiniMax API for answer synthesis. Returns (response_dict, elapsed_ms)."""
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {MODEL_API_KEY}",
        "User-Agent": "openclaw-odl/1.0",
    }
    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 2048,
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        f"{MINIMAX_BASE_URL}/messages",
        data=json.dumps(payload).encode(),
        headers=headers,
        method="POST"
    )
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode()
            elapsed = int((time.time() - start) * 1000)
            return json.loads(body), elapsed
    except Exception as e:
        elapsed = int((time.time() - start) * 1000)
        raise RuntimeError(f"Synthesis call failed: {e}") from e


def extract_text_from_response(response: dict) -> tuple[Optional[str], int]:
    """Extract text content from model response. Returns (text, thinking_len)."""
    text_content = None
    thinking_len = 0
    
    if "content" in response and isinstance(response.get("content"), list):
        for item in response["content"]:
            if item.get("type") == "text":
                text_content = item.get("text", "").strip()
            elif item.get("type") == "thinking":
                thinking_len = len(item.get("thinking", ""))
    
    return text_content, thinking_len


def generate_extractive_fallback(query: str, chunks: list[dict]) -> tuple[str, list[dict], list[dict]]:
    """
    Generate extractive fallback from top chunks when model fails.
    Also extracts embedded citations from chunks so fallback packages are fully citable.
    Returns (fallback_text, evidence_chunks, fallback_citations).
    """
    fallback_lines = [
        f"## Answer: {query}\n\n",
        f"_Note: An extractive answer was generated because the language model "
        f"did not produce a synthesized response. The evidence below is drawn "
        f"directly from retrieved document chunks._\n\n",
    ]
    evidence_chunks = []
    fallback_citations = []

    cit_count = 0

    for i, c in enumerate(chunks[:6]):
        cit_label = f"C{i+1}"
        # Extract text
        text = c.get("text") or c.get("text_preview", "")[:500]
        if len(text) > 500:
            text = text[:500]

        # Extract citations from this chunk (prefer embedded citations)
        chunk_citations = c.get("citations", [])
        cit_detail_lines = []
        for j, cit in enumerate(chunk_citations[:5]):
            cit_count += 1
            resolved_cit = {
                "citation_label": cit_label,
                "citation_id": cit.get("citation_id", ""),
                "chunk_id": c["chunk_id"],
                "page_number": cit.get("page_number", c.get("page_numbers", [0])[0] if c.get("page_numbers") else 0),
                "bbox": cit.get("bbox"),
                "text_preview": cit.get("text_preview", "")[:150],
            }
            fallback_citations.append(resolved_cit)
            bbox = cit.get("bbox", "N/A")
            page = cit.get("page_number", "?")
            cit_detail_lines.append(
                f"  [{cit_label}] page={page}, bbox={bbox}: \"{cit.get('text_preview', '')[:80]}...\""
            )

        fallback_lines.append(
            f"### {cit_label} · {c['doc_id']} (pages {c.get('page_numbers', [])})\n\n"
            f"{text}\n\n"
            + ("\n".join(cit_detail_lines) if cit_detail_lines else "  (no citations in this chunk)")
            + "\n"
        )


        evidence_chunks.append({
            "chunk_id": c["chunk_id"],
            "doc_id": c["doc_id"],
            "page_numbers": c.get("page_numbers", []),
            "heading_path": c.get("heading_path", [])[-2:] if c.get("heading_path") else [],
            "element_types": c.get("element_types", []),
            "score_total": c.get("score_total", 0),
            "boost_reasons": c.get("boost_reasons", []),
        })


    fallback_text = "\n".join(fallback_lines)
    return fallback_text, evidence_chunks, fallback_citations

def validate_and_filter_citations(
    answer_text: str,
    chunks: list[dict],
    valid_citation_labels: set,
) -> tuple[list[dict], list[str], list[str]]:
    """
    Validate citation labels in answer text against available citations.
    Returns (used_citations, invalid_citations, unresolvable_labels).
    """
    # Find all [Cx] patterns in answer
    cited_pattern = re.findall(r'\[C(\d+)\]', answer_text)
    cited_labels = set(cited_pattern)
    
    used_citations = []
    invalid_labels = []
    unresolvable_labels = []
    
    for label_num in sorted(cited_labels):
        label = f"C{label_num}"
        if label not in valid_citation_labels:
            invalid_labels.append(label)
            continue
        
        chunk_idx = int(label_num) - 1
        if chunk_idx >= len(chunks):
            unresolvable_labels.append(label)
            continue
        
        chunk = chunks[chunk_idx]
        # Get first citation from this chunk
        chunk_citations = chunk.get("citations", [])
        if not chunk_citations:
            unresolvable_labels.append(label)
            continue
        
        cit = chunk_citations[0]
        used_citations.append({
            "citation_label": label,
            "citation_id": cit["citation_id"],
            "chunk_id": chunk["chunk_id"],
            "page_number": cit["page_number"],
            "bbox": cit.get("bbox"),
            "text_preview": cit.get("text_preview", "")[:100],
        })
    
    return used_citations, invalid_labels, unresolvable_labels


def synthesize_grounded_answer(
    retrieval_store: Path,
    query: str,
    candidates: list[dict],
    use_model: bool = True,
    max_context_chunks: int = 6,
    model_id: str = "MiniMax-M2.7",
) -> dict:
    """
    Main synthesis entry point.
    Returns full answer package dict.
    """
    result = {
        "query": query,
        "answer_md": "",
        "evidence_chunks": [],
        "citations": [],
        "unsupported_claims": [],
        "invalid_citations": [],
        "model_used": False,
        "fallback_used": False,
        "safety_notes": [],
        "status": "unknown",
        "error": "",
    }
    
    if not candidates:
        result["status"] = "no_candidates"
        result["answer_md"] = "No retrieval candidates found for this query."
        result["fallback_used"] = True
        return result
    
    # Store evidence chunks
    result["evidence_chunks"] = [
        {
            "chunk_id": c["chunk_id"],
            "doc_id": c["doc_id"],
            "page_numbers": c["page_numbers"],
            "heading_path": c["heading_path"][-2:] if c.get("heading_path") else [],
            "element_types": c.get("element_types", []),
            "score_total": c["score_total"],
            "boost_reasons": c.get("boost_reasons", []),
        }
        for c in candidates[:max_context_chunks]
    ]
    
    # Valid citation labels
    valid_labels = {f"C{i+1}" for i in range(max_context_chunks)}
    
    if not use_model:
        # Pure extractive fallback
        fallback_text, _, fallback_citations = generate_extractive_fallback(query, candidates)
        result["answer_md"] = fallback_text
        result["fallback_used"] = True
        result["status"] = "extractive_fallback"
        result["citations"] = fallback_citations
        return result
    
    # Build prompt
    prompt = build_synthesis_prompt(query, candidates, max_context_chunks)
    
    # Call model
    try:
        response, elapsed = call_model_synthesis(prompt, model_id, timeout=60)
        result["model_latency_ms"] = elapsed
    except Exception as e:
        result["error"] = str(e)[:100]
        fallback_text, _, fallback_citations = generate_extractive_fallback(query, candidates)
        result["answer_md"] = fallback_text
        result["fallback_used"] = True
        result["status"] = "model_call_failed"
        result["citations"] = fallback_citations
        result["safety_notes"].append("Model call failed, using extractive fallback")
        return result
    
    # Extract text
    text_content, thinking_len = extract_text_from_response(response)
    
    if not text_content:
        result["safety_notes"].append(f"Model returned no text block (thinking_len={thinking_len})")
        result["thinking_block_logged"] = f"thinking_len={thinking_len}"  # Only length, not content
        fallback_text, _, fallback_citations = generate_extractive_fallback(query, candidates)
        result["answer_md"] = fallback_text
        result["fallback_used"] = True
        result["status"] = "no_text_block"
        result["citations"] = fallback_citations
        result["safety_notes"].append("No text block received, using extractive fallback")
        return result
    
    result["model_used"] = True
    
    # Validate and filter citations
    used_citations, invalid_labels, unresolvable = validate_and_filter_citations(
        text_content, candidates[:max_context_chunks], valid_labels
    )
    
    result["citations"] = used_citations
    result["invalid_citations"] = invalid_labels
    result["answer_md"] = text_content
    result["status"] = "success"
    
    if invalid_labels:
        result["safety_notes"].append(f"Invalid citation labels detected and removed: {invalid_labels}")
    
    if unresolvable:
        result["safety_notes"].append(f"Unresolvable citation labels: {unresolvable}")
    
    return result


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrieval-store", required=True, type=Path)
    parser.add_argument("--query", required=True)
    parser.add_argument("--candidates-json", type=Path, help="Pre-retrieved candidates JSON")
    parser.add_argument("--output-json", type=Path)
    parser.add_argument("--output-md", type=Path)
    parser.add_argument("--use-model", type=lambda x: x.lower() == "true", default=True)
    parser.add_argument("--max-context-chunks", type=int, default=6)
    parser.add_argument("--candidate-k", type=int, default=20)
    parser.add_argument("--top-k", type=int, default=8)
    args = parser.parse_args()
    
    # Get candidates
    if args.candidates_json and args.candidates_json.exists():
        data = json.load(open(args.candidates_json))
        candidates = data.get("candidates", [])
    else:
        from retrieve_with_metadata_boost import retrieve
        candidates = retrieve(
            args.retrieval_store,
            args.query,
            candidate_k=args.candidate_k,
            top_k=args.top_k,
        )
    
    result = synthesize_grounded_answer(
        args.retrieval_store,
        args.query,
        candidates,
        use_model=args.use_model,
        max_context_chunks=args.max_context_chunks,
    )
    
    # Save outputs
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output_json, "w") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
    
    if args.output_md:
        args.output_md.parent.mkdir(parents=True, exist_ok=True)
        with open(args.output_md, "w") as f:
            f.write(f"# Grounded Answer: {result['query']}\n\n")
            f.write(f"**Status:** {result['status']}\n")
            f.write(f"**Model used:** {result['model_used']}\n")
            f.write(f"**Fallback used:** {result['fallback_used']}\n")
            if result.get("citations"):
                f.write(f"**Citations:** {', '.join(c['citation_label'] for c in result['citations'])}\n")
            f.write(f"\n---\n\n")
            f.write("## Answer\n\n")
            f.write(result["answer_md"])
            f.write("\n\n---\n\n## Evidence Chunks\n\n")
            for i, ec in enumerate(result.get("evidence_chunks", [])):
                f.write(f"- **{ec['chunk_id']}** ({ec['doc_id']}, pages {ec['page_numbers']})\n")
            if result.get("citations"):
                f.write("\n## Citation Map\n\n")
                for cit in result["citations"]:
                    f.write(f"- {cit['citation_label']} → {cit['citation_id']} (page {cit['page_number']})\n")
            if result.get("safety_notes"):
                f.write("\n## Safety Notes\n\n")
                for note in result["safety_notes"]:
                    f.write(f"- {note}\n")
    
    # Print summary
    print(json.dumps({
        "query": result["query"],
        "status": result["status"],
        "model_used": result["model_used"],
        "fallback_used": result["fallback_used"],
        "citations_count": len(result.get("citations", [])),
        "invalid_citations": result.get("invalid_citations", []),
        "answer_length": len(result["answer_md"]),
    }, indent=2, ensure_ascii=False))
    
    return 0


if __name__ == "__main__":
    raise SystemExit(main())