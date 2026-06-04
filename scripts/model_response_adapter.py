#!/usr/bin/env python3
"""
model_response_adapter.py — Robust Anthropic-style response parser.
Handles text block, thinking block, redacted_thinking, tool_use blocks.
Extracts JSON from text block only. Does NOT read thinking block as final answer.
"""

import json
import sys
from dataclasses import dataclass
from typing import Optional


@dataclass
class RerankParseResult:
    """Result of parsing a model rerank response."""
    success: bool
    json_data: Optional[dict] = None
    failure_reason: Optional[str] = None
    text_block_found: bool = False
    thinking_block_found: bool = False
    redacted_thinking_found: bool = False
    tool_use_found: bool = False
    text_block_len: int = 0
    thinking_block_len: int = 0
    raw_text_preview: str = ""
    debug_info: dict = None

    def __post_init__(self):
        if self.debug_info is None:
            self.debug_info = {}


def parse_anthropic_response(raw_response: dict) -> RerankParseResult:
    """
    Parse Anthropic-style messages response.
    
    Args:
        raw_response: decoded JSON from API /messages endpoint
        
    Returns:
        RerankParseResult with success/failure info
        
    Rules:
    - Only extract JSON from text block
    - thinking/redacted_thinking blocks are logged (type + length only) but NOT used
    - tool_use blocks are logged but NOT used
    - If no text block exists, return failure with appropriate reason
    """
    
    result = RerankParseResult(success=False)
    
    if "content" not in raw_response or not isinstance(raw_response["content"], list):
        result.failure_reason = "invalid_response_format"
        result.debug_info["error"] = "No content list in response"
        return result
    
    content_blocks = raw_response["content"]
    text_content = None
    
    for idx, block in enumerate(content_blocks):
        block_type = block.get("type", "")
        
        if block_type == "text":
            result.text_block_found = True
            text_content = block.get("text", "")
            result.text_block_len = len(text_content) if text_content else 0
            result.raw_text_preview = text_content[:200] if text_content else ""
        
        elif block_type == "thinking":
            result.thinking_block_found = True
            thinking_text = block.get("thinking", "")
            result.thinking_block_len = len(thinking_text) if thinking_text else 0
        
        elif block_type == "redacted_thinking":
            result.redacted_thinking_found = True
            redacted_text = block.get("redacted_content", "")
            result.thinking_block_len = len(redacted_text) if redacted_text else 0
        
        elif block_type == "tool_use":
            result.tool_use_found = True
        
        else:
            pass
    
    # CRITICAL: Require text block for JSON extraction
    if not result.text_block_found or not text_content:
        if result.thinking_block_found:
            result.failure_reason = "thinking_only_response"
        else:
            result.failure_reason = "no_text_block"
        return result
    
    # Extract JSON from text block
    json_result, parse_error = _extract_json_from_text(text_content)
    
    if json_result is None:
        result.failure_reason = parse_error or "invalid_json"
        return result
    
    # Validate ranked_results schema
    if "ranked_results" not in json_result:
        result.failure_reason = "schema_mismatch"
        result.debug_info["parsed_keys"] = list(json_result.keys())
        return result
    
    result.success = True
    result.json_data = json_result
    return result


def _extract_json_from_text(text: str) -> tuple[Optional[dict], Optional[str]]:
    """
    Extract JSON object from text block content.
    
    Returns:
        (json_data, error_reason) — json_data is None if extraction failed, error_reason explains why
    """
    
    if not text or not text.strip():
        return None, "empty_text"
    
    text = text.strip()
    
    # Strategy 1: Direct JSON parse (already valid JSON)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed, None
    except json.JSONDecodeError:
        pass
    
    # Strategy 2: Strip markdown code fences
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1])
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed, None
            except json.JSONDecodeError:
                pass
    
    # Strategy 3: Find first { and last }
    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        try:
            parsed = json.loads(text[start:end])
            if isinstance(parsed, dict):
                return parsed, None
        except json.JSONDecodeError:
            pass
    
    return None, "no_json_object_found"


def validate_chunk_ids(json_data: dict, valid_chunk_ids: set) -> tuple[bool, list[str]]:
    """
    Validate that all chunk_ids in ranked_results exist in candidate set.
    
    Returns:
        (all_valid, invalid_ids)
    """
    invalid_ids = []
    for item in json_data.get("ranked_results", []):
        chunk_id = item.get("chunk_id")
        if chunk_id and chunk_id not in valid_chunk_ids:
            invalid_ids.append(chunk_id)
    return (len(invalid_ids) == 0, invalid_ids)


def validate_citation_ids(json_data: dict, valid_citation_ids: set) -> tuple[bool, list[str]]:
    """
    Validate that no new/fake citation_ids are generated.
    Note: model should not generate citation_ids in rerank output — only chunk_ids.
    This is a safety check in case model invents them.
    
    Returns:
        (all_valid, invalid_ids)
    """
    invalid_ids = []
    # Rerank JSON should not contain citation_ids at all — but check just in case
    for item in json_data.get("ranked_results", []):
        for cid in item.get("citation_ids", []):
            if cid not in valid_citation_ids:
                invalid_ids.append(cid)
    return (len(invalid_ids) == 0, invalid_ids)


# ---- Unit tests ----

def run_unit_tests():
    """Run embedded unit tests."""
    
    print("Running model_response_adapter unit tests...")
    
    # Test 1: Valid JSON in text block
    resp1 = {
        "content": [
            {"type": "thinking", "thinking": "Let me analyze..."},
            {"type": "text", "text": '{"query": "test", "ranked_results": []}'}
        ]
    }
    r1 = parse_anthropic_response(resp1)
    assert r1.success, f"Test 1 failed: {r1.failure_reason}"
    assert r1.text_block_found, "Test 1: text block not detected"
    assert r1.thinking_block_found, "Test 1: thinking block not detected"
    print("  Test 1 PASS: Valid JSON in text block")
    
    # Test 2: Thinking only (no text) — should fail gracefully
    resp2 = {
        "content": [
            {"type": "thinking", "thinking": "Let me analyze..."}
        ]
    }
    r2 = parse_anthropic_response(resp2)
    assert not r2.success, "Test 2 should have failed"
    assert r2.failure_reason == "thinking_only_response", f"Test 2 wrong reason: {r2.failure_reason}"
    print("  Test 2 PASS: Thinking only correctly identified")
    
    # Test 3: Markdown fenced JSON
    resp3 = {
        "content": [
            {"type": "text", "text": '```json\n{"query": "test", "ranked_results": []}\n```'}
        ]
    }
    r3 = parse_anthropic_response(resp3)
    assert r3.success, f"Test 3 failed: {r3.failure_reason}"
    print("  Test 3 PASS: Markdown fence JSON parsed")
    
    # Test 4: JSON with prefix text
    resp4 = {
        "content": [
            {"type": "text", "text": 'Here is the ranking:\n{"query": "test", "ranked_results": []}'}
        ]
    }
    r4 = parse_anthropic_response(resp4)
    assert r4.success, f"Test 4 failed: {r4.failure_reason}"
    print("  Test 4 PASS: JSON with prefix parsed")
    
    # Test 5: Invalid JSON (no ranked_results)
    resp5 = {
        "content": [
            {"type": "text", "text": '{"query": "test", "other": []}'}
        ]
    }
    r5 = parse_anthropic_response(resp5)
    assert not r5.success, "Test 5 should have failed (no ranked_results)"
    assert r5.failure_reason == "schema_mismatch", f"Test 5 wrong reason: {r5.failure_reason}"
    print("  Test 5 PASS: Schema mismatch detected")
    
    # Test 6: Empty content
    resp6 = {"content": []}
    r6 = parse_anthropic_response(resp6)
    assert not r6.success, "Test 6 should have failed"
    assert r6.failure_reason == "no_text_block", f"Test 6 wrong reason: {r6.failure_reason}"
    print("  Test 6 PASS: Empty content handled")
    
    # Test 7: redacted_thinking block
    resp7 = {
        "content": [
            {"type": "redacted_thinking", "redacted_content": "..."},
            {"type": "text", "text": '{"query": "test", "ranked_results": []}'}
        ]
    }
    r7 = parse_anthropic_response(resp7)
    assert r7.success, f"Test 7 failed: {r7.failure_reason}"
    assert r7.redacted_thinking_found, "Test 7: redacted_thinking not detected"
    print("  Test 7 PASS: redacted_thinking block handled")
    
    # Test 8: tool_use block
    resp8 = {
        "content": [
            {"type": "tool_use", "id": "tool-1", "name": "get_weather"},
            {"type": "text", "text": '{"query": "test", "ranked_results": []}'}
        ]
    }
    r8 = parse_anthropic_response(resp8)
    assert r8.success, f"Test 8 failed: {r8.failure_reason}"
    assert r8.tool_use_found, "Test 8: tool_use not detected"
    print("  Test 8 PASS: tool_use block handled")
    
    # Test 9: chunk_id validation
    valid_ids = {"chunk-a", "chunk-b", "chunk-c"}
    good_data = {"ranked_results": [{"chunk_id": "chunk-a"}, {"chunk_id": "chunk-b"}]}
    bad_data = {"ranked_results": [{"chunk_id": "chunk-a"}, {"chunk_id": "chunk-fake"}]}
    ok, invalid = validate_chunk_ids(good_data, valid_ids)
    assert ok, "Test 9a should pass"
    ok, invalid = validate_chunk_ids(bad_data, valid_ids)
    assert not ok, "Test 9b should fail"
    assert "chunk-fake" in invalid, "Test 9b: fake ID not detected"
    print("  Test 9 PASS: chunk_id validation works")
    
    print("\nAll unit tests PASSED.")
    return True


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        run_unit_tests()
    else:
        print("model_response_adapter.py — Run with --test to execute unit tests.")
        print(f"Usage: python {sys.argv[0]} --test")