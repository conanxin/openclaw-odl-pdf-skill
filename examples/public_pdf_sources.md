# Public PDF Sources

This file lists publicly available PDFs that can be used for testing the odl-pdf skill.

> **Disclaimer:** The URLs below point to external resources. You must verify that you have the right to use each paper before downloading or processing it. These are listed as test candidates only.

## Recommended Test Papers

### Attention Is All You Need (Transformer)

- **URL:** https://arxiv.org/pdf/1706.03762
- **Title:** Attention Is All You Need
- **Authors:** Ashish Vaswani et al. (Google Brain/Research)
- **Published:** 2017
- **Notes:** Foundational NLP paper; good for testing chunking, citation tracking, and table/figure extraction.

### BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding

- **URL:** https://arxiv.org/pdf/1810.04805
- **Title:** BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding
- **Authors:** Jacob Devlin et al. (Google AI)
- **Published:** 2018
- **Notes:** Good for testing multi-section retrieval, pre-training task queries, and citation grounding.

### ARC Prize 2024 Technical Report

- **URL:** https://webfiles.core-internal.com/arc-prize-2024/technical-report/arc-prize-2024-technical-report.pdf
- **Title:** ARC Prize 2024 Technical Report
- **Published:** 2024
- **Notes:** Recent benchmark paper; good for testing current-state knowledge extraction.

### GPT-3: Language Models are Few-Shot Learners

- **URL:** https://arxiv.org/pdf/2005.14165
- **Title:** Language Models are Few-Shot Learners
- **Authors:** Tom B. Brown et al. (OpenAI)
- **Published:** 2020
- **Notes:** Large-scale model paper; good for testing long-context chunking.

### Llama 2: Open Foundation and Fine-Tuned Chat Models

- **URL:** https://arxiv.org/pdf/2307.09288
- **Title:** Llama 2: Open Foundation and Fine-Tuned Chat Models
- **Authors:** Hugo Touvron et al. (Meta)
- **Published:** 2023
- **Notes:** Open-source model paper; good for testing technical retrieval.

### Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks

- **URL:** https://arxiv.org/pdf/2005.11401
- **Title:** Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks
- **Authors:** Patrick Lewis et al. (Facebook AI)
- **Published:** 2020
- **Notes:** RAG paper; directly relevant to the skill's retrieval architecture.

## How to Use These PDFs

```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf
OUTPUT_DIR=./outputs

# Download a paper (example only — verify rights first)
curl -L https://arxiv.org/pdf/1706.03762 -o ./input/attention_is_all_you_need.pdf

# Parse it
python3 "$SKILL_DIR/scripts/parse_pdf.py" \
  --input ./input/attention_is_all_you_need.pdf \
  --output ./outputs/attention_is_all_you_need.json

# Build chunks and citations
python3 "$SKILL_DIR/scripts/chunk_odl_json.py" \
  --input ./outputs/attention_is_all_you_need.json \
  --output ./outputs/chunks/

python3 "$SKILL_DIR/scripts/build_citations.py" \
  --chunks ./outputs/chunks/chunks.json \
  --output ./outputs/chunks/citations.json

# Build retrieval store
python3 "$SKILL_DIR/scripts/build_retrieval_store.py" \
  --chunks ./outputs/chunks/chunks.json \
  --citations ./outputs/chunks/citations.json \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --doc-id "attention-is-all-you-need"
```

## General Guidelines

1. **Verify usage rights** before downloading any PDF
2. **Do not commit PDFs to the repo** — use URLs only
3. **Do not include PDFs in answer packages** — process and discard
4. For private PDFs, follow your organization's data handling policies
