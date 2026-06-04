# Model Rerank Failure Taxonomy

## Categories

### thinking_only_response
**Definition:** Model returned a `thinking` block but no `text` block. JSON cannot be extracted.

**Detection:** `text_block_found = False`, `thinking_block_found = True`

**Root cause:** Model stops after extended thinking without producing final text output.

**Mitigation:** Fallback to keyword-only ranking. Do not attempt to parse thinking content.

---

### no_text_block
**Definition:** Response had content blocks but none were of type `text`.

**Detection:** `text_block_found = False` (may or may not have thinking block)

**Root cause:** Model may produce tool_use blocks, redacted_thinking, or empty content.

**Mitigation:** Same as thinking_only_response — fallback to keyword.

---

### invalid_json
**Definition:** Text block existed but contained no valid JSON object.

**Detection:** `text_block_found = True`, but `_extract_json_from_text()` returns None

**Root cause:** Model ignored JSON format instruction and wrote natural language response.

**Mitigation:** Retry once with stricter prompt. If still invalid, fallback to keyword.

---

### schema_mismatch
**Definition:** Text block contained valid JSON but `ranked_results` key was missing.

**Detection:** JSON parsed but `ranked_results` not in keys

**Root cause:** Model returned wrong JSON structure (e.g., filled in `answer` instead of `ranked_results`)

**Mitigation:** Log as partial failure. The JSON was parseable but schema was wrong.

---

### fake_chunk_id
**Definition:** Model returned a `chunk_id` that does not exist in the candidate set.

**Detection:** `validate_chunk_ids()` returns invalid_ids non-empty

**Root cause:** Model hallucinated a chunk_id rather than using one from the candidate list.

**Mitigation:** This result is discarded. The query is marked as failed (fake_id_failure). No fallback.

**⚠️ Safety:** Fake chunk_ids indicate model is unreliable for this task.

---

### fake_citation_id
**Definition:** Model returned a citation_id not in the citation store.

**Detection:** `validate_citation_ids()` returns invalid_ids non-empty

**Root cause:** Model invented citation references.

**Mitigation:** Same as fake_chunk_id — discard result, mark as failed.

---

### model_call_error
**Definition:** HTTP error, timeout, or network failure when calling model API.

**Detection:** Exception raised during `urllib.request.urlopen()`

**Root cause:** Network issue, invalid API key, rate limit, or server error.

**Mitigation:** Report as model_call_error, do not fallback.

---

### timeout
**Definition:** Model call exceeded the configured timeout threshold.

**Detection:** `socket.timeout` or `urllib.error.HTTPError` 408

**Root cause:** Model took too long to respond.

**Mitigation:** Increment timeout in retry. If persistent, fallback to keyword.

---

### fallback_to_keyword
**Definition:** Model call failed (any reason) and keyword-only ranking was used transparently.

**Detection:** `model_reason = "keyword_only"` in output JSON

**Root cause:** Any failure type that triggers transparent fallback.

**Mitigation:** This is the correct fallback behavior. Results are still valid.

---

## Failure Distribution (ODL-5B baseline)

| Category | Count | Percentage |
|----------|-------|------------|
| thinking_only_response | 4 | 50% |
| invalid_json | 0 | 0% |
| schema_mismatch | 0 | 0% |
| fake_chunk_id | 0 | 0% |
| fake_citation_id | 0 | 0% |
| model_call_error | 0 | 0% |
| fallback_to_keyword | 4 | 50% |

**Key insight:** The dominant failure mode is `thinking_only_response` — model produces thinking block but no text block. This is a model behavior issue, not a parsing issue.

---

## MiniMax-M2.7 Specific Notes

- Model consistently produces `thinking` block (3,000-13,000 chars)
- ~50% of calls produce a `text` block with valid JSON
- ~50% of calls produce no `text` block at all (thinking-only)
- Increasing `max_tokens` from 2048 → 4096 made thinking block longer but did NOT fix text block issue
- Prompt simplification did not help
- The model IS capable of outputting correct JSON (proven by 4/8 successes) — behavior is non-deterministic on this task