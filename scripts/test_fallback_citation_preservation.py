#!/usr/bin/env python3
"""
ODL-5D.1 Fallback Citation Preservation Test
Verifies that no_text_block / model_call_failed fallback paths preserve citations.
"""
import sys, json
from pathlib import Path

RETRIEVAL_STORE = Path.home() / ".openclaw/workspace/outputs/odl-pdf/odl5a-retrieval-store/odl5a_public_pdf_store.sqlite"
sys.path.insert(0, str(Path(__file__).parent))

def check_fallback_package(pkg_dir: Path) -> dict:
    """Validate a single fallback package."""
    results = {}
    
    # 1. answer.json exists and has fallback_used=true
    aj = pkg_dir / "answer.json"
    if not aj.exists():
        results["answer_json_exists"] = False
        return results
    results["answer_json_exists"] = True
    data = json.loads(aj.read_text())
    results["fallback_used"] = data.get("fallback_used", False)
    results["status"] = data.get("status", "?")
    results["model_used"] = data.get("model_used", False)
    results["citations_count"] = len(data.get("citations", []))
    
    # 2. answer.md non-empty
    am = pkg_dir / "answer.md"
    results["answer_md_exists"] = am.exists()
    results["answer_md_len"] = len(am.read_text()) if am.exists() else 0
    
    # 3. citations.json
    cj = pkg_dir / "citations.json"
    results["citations_json_exists"] = cj.exists()
    cit_data = json.loads(cj.read_text()) if cj.exists() else []
    results["citations_json_count"] = len(cit_data)
    
    # 4. each citation has page_number and bbox
    missing_page = [c["citation_label"] for c in cit_data if not c.get("page_number")]
    missing_bbox = [c["citation_label"] for c in cit_data if not c.get("bbox")]
    results["missing_page"] = missing_page
    results["missing_bbox"] = missing_bbox
    
    # 5. evidence_chunks.json
    ej = pkg_dir / "evidence_chunks.json"
    ec_data = json.loads(ej.read_text()) if ej.exists() else []
    results["evidence_chunks_count"] = len(ec_data)
    
    # 6. check fake citation/chunk IDs against store
    if RETRIEVAL_STORE.exists():
        import sqlite3
        conn = sqlite3.connect(str(RETRIEVAL_STORE))
        valid_cit_ids = {r[0] for r in conn.execute("SELECT citation_id FROM citations").fetchall()}
        valid_chunk_ids = {r[0] for r in conn.execute("SELECT chunk_id FROM chunks").fetchall()}
        conn.close()
        
        fake_citations = [c["citation_id"] for c in cit_data if c.get("citation_id") not in valid_cit_ids]
        fake_chunks = [ec["chunk_id"] for ec in ec_data if ec.get("chunk_id") not in valid_chunk_ids]
        results["fake_citations"] = fake_citations
        results["fake_chunks"] = fake_chunks
    else:
        results["fake_citations"] = []
        results["fake_chunks"] = []
    
    return results


def main():
    import sqlite3
    
    print("=" * 60)
    print("ODL-5D.1 FALLBACK CITATION PRESERVATION TEST")
    print("=" * 60)
    
    # Test the BERT fallback directly via synthesize_grounded_answer
    print("\n[STEP 1] Running BERT no_text_block fallback directly...")
    from retrieve_with_metadata_boost import retrieve
    from synthesize_grounded_answer import synthesize_grounded_answer
    
    candidates = retrieve(
        str(RETRIEVAL_STORE),
        "How does BERT pre-training work?",
        candidate_k=6, top_k=6
    )
    
    result = synthesize_grounded_answer(
        retrieval_store=None,
        query="How does BERT pre-training work?",
        candidates=candidates,
        use_model=True,  # will trigger no_text_block
        max_context_chunks=6,
    )
    
    print(f"  status: {result['status']}")
    print(f"  fallback_used: {result['fallback_used']}")
    print(f"  citations count: {len(result['citations'])}")
    print(f"  answer_md length: {len(result['answer_md'])} chars")
    
    # Check citation quality
    missing_page = sum(1 for c in result['citations'] if not c.get('page_number'))
    missing_bbox = sum(1 for c in result['citations'] if not c.get('bbox'))
    print(f"  missing_page: {missing_page}, missing_bbox: {missing_bbox}")
    
    # Verify against store
    if RETRIEVAL_STORE.exists():
        conn = sqlite3.connect(str(RETRIEVAL_STORE))
        valid_cit_ids = {r[0] for r in conn.execute("SELECT citation_id FROM citations").fetchall()}
        valid_chunk_ids = {r[0] for r in conn.execute("SELECT chunk_id FROM chunks").fetchall()}
        conn.close()
        
        fake_cit = [c['citation_id'] for c in result['citations'] if c.get('citation_id') not in valid_cit_ids]
        fake_chunk = [ec['chunk_id'] for ec in result.get('evidence_chunks', []) if ec.get('chunk_id') not in valid_chunk_ids]
        print(f"  fake_citations: {len(fake_cit)}, fake_chunks: {len(fake_chunk)}")
    
    # Check answer.md has citation labels
    cited_in_md = set()
    import re
    for m in re.findall(r'\[C(\d+)\]', result['answer_md']):
        cited_in_md.add(f"C{m}")
    citation_labels_used = set(c['citation_label'] for c in result['citations'])
    print(f"  citation labels in answer.md: {sorted(cited_in_md)[:10]}")
    print(f"  citation labels in citations list: {sorted(set(c['citation_label'] for c in result['citations']))[:10]}")
    
    print("\n[STEP 2] Checking exported test2 package...")
    test2_pkgs = sorted(Path.home() / ".openclaw/workspace/outputs/odl-pdf/odl5d-answer-package-export/test2".glob("*/"))
    if test2_pkgs:
        pkg = test2_pkgs[-1]
        print(f"  Package: {pkg.name}")
        check = check_fallback_package(pkg)
        print(f"  fallback_used: {check['fallback_used']}")
        print(f"  status: {check['status']}")
        print(f"  citations count: {check['citations_count']}")
        print(f"  citations_json count: {check['citations_json_count']}")
        print(f"  evidence_chunks count: {check['evidence_chunks_count']}")
        print(f"  answer_md length: {check['answer_md_len']}")
        print(f"  missing_page: {check['missing_page']}")
        print(f"  missing_bbox: {check['missing_bbox']}")
        print(f"  fake_citations: {check.get('fake_citations', 'N/A')}")
        print(f"  fake_chunks: {check.get('fake_chunks', 'N/A')}")
        
        # All checks
        all_pass = (
            check['fallback_used'] == True and
            check['status'] == 'no_text_block' and
            check['citations_json_count'] > 0 and
            len(check['missing_page']) == 0 and
            len(check['missing_bbox']) == 0 and
            len(check.get('fake_citations', [])) == 0 and
            len(check.get('fake_chunks', [])) == 0 and
            check['answer_md_len'] >= 20
        )
        print(f"\n  OVERALL: {'✅ PASS' if all_pass else '❌ FAIL'}")
    else:
        print("  No test2 packages found!")
    
    print("\n[STEP 3] Summary")
    print(f"  Fallback citations preserved: {len(result['citations'])}")
    print(f"  Missing page numbers: {missing_page}")
    print(f"  Missing bboxes: {missing_bbox}")
    print(f"  Fake citations: {len(fake_cit) if RETRIEVAL_STORE.exists() else 'N/A'}")
    print(f"  Fake chunks: {len(fake_chunk) if RETRIEVAL_STORE.exists() else 'N/A'}")
    
    # Return exit code
    direct_pass = (
        result['fallback_used'] == True and
        len(result['citations']) > 0 and
        missing_page == 0 and
        missing_bbox == 0 and
        len(fake_cit if RETRIEVAL_STORE.exists() else []) == 0
    )
    export_pass = all_pass if test2_pkgs else False
    
    print(f"\n  Direct synthesis: {'✅ PASS' if direct_pass else '❌ FAIL'}")
    print(f"  Package export: {'✅ PASS' if export_pass else '❌ FAIL'}")
    
    return 0 if (direct_pass and export_pass) else 1


if __name__ == "__main__":
    raise SystemExit(main())