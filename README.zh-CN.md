# openclaw-odl-pdf-skill 中文说明

[English README](./README.md)

---

## 1. 这是什么

`openclaw-odl-pdf-skill` 是一个面向 **OpenClaw agent** 的本地 PDF 处理 skill。它基于 `opendataloader-pdf` 工具链，将 PDF 转换为 Markdown、JSON、HTML，并在此基础上构建：

- **Chunk** — 语义切片
- **Citation metadata** — 引用元数据（页码 + 包围框）
- **Retrieval store** — SQLite 检索库
- **Answer package** — 带引用回链的答案包
- **Session workflow** — 多轮会话管理

所有处理在本地完成，无需 vector DB，无需 embedding 模型，无需将 PDF 上传到第三方服务。

---

## 2. 它解决什么问题

| 问题 | 本 skill 的解法 |
|------|---------------|
| 普通 PDF 文本抽取没有页码和坐标 | 每个 chunk 都附带 `page_number` 和 `bbox [x0, y0, x1, y1]` |
| LLM 阅读 PDF 后无法验证答案来源 | 所有答案附带 `[c_XXX]` 引用标记，可对应到原文 |
| 多文档问答需要可审计的证据 | `citations.json` 包含 citation_id → page/bbox/text 的完整映射 |
| 私人 PDF 不应默认上传到云端 | 纯本地处理，显式 `--input` 路径要求，不会自动读取私人文件 |
| 希望答案回链到源 PDF 的具体位置 | 答案包的 `ANSWER_REPORT.md` 内嵌引用，行行可溯源 |

---

## 3. 适合谁

- 使用 **OpenClaw** 进行个人知识管理的用户
- 需要消化论文 / 技术报告 / 白皮书的研究者
- 想构建**本地 PDF 资料库**、不依赖云端服务的人
- 需要 **citation-grounded answer** 的 agent workflow（答案可溯源）
- 想把 PDF 转成可检索的结构化数据的人

---

## 4. 核心能力

| 能力 | 说明 |
|------|------|
| PDF → Markdown / JSON / HTML | 支持多种输出格式 |
| Batch parsing | 从 manifest 批量处理多个 PDF |
| Chunk generation | 语义切片，支持 header 层级追踪 |
| Citation metadata | page number + bbox + label → citation_id |
| Page number + bounding box 回链 | 每个答案 chunk 都附带来源页码和坐标 |
| SQLite retrieval store | FTS5 全文搜索 + Python 关键词 fallback |
| Metadata-aware retrieval | 表格等特殊元素类型加权提升 |
| Citation-grounded answer package | 答案 + 引用表 + 证据块 + 验证报告 |
| Persistent session | 多轮问答，会话历史持久化 |
| Multi-session management | 全局会话索引，支持 tag/ status / date 过滤 |
| Session export / archive | 导出为 `.tar.gz`，SHA256 校验 |
| Release hardening | 完整回归测试矩阵（ODL-5G） |
| Safety boundaries | 敏感路径拒绝、私人 PDF 需要显式授权、会话关闭只改 metadata |

---

## 5. 安装要求

| 依赖 | 说明 |
|------|------|
| Python | 3.10+ |
| Java | 11+（opendataloader-pdf JAR 需要） |
| OpenClaw | 用于 answer synthesis（模型网关） |
| opendataloader-pdf | PDF 解析引擎（附于 skill 的 venv 中） |

**不需要：**
- 本地 embedding 模型（使用关键词搜索 fallback）
- Vector database（使用 SQLite FTS5）
- OCR / hybrid server（快速 / 本地模式）

---

## 6. 快速开始

### 解析单个 PDF

```bash
SKILL_DIR=~/.openclaw/skills/odl-pdf
INPUT_PDF=/path/to/input.pdf
OUTPUT_DIR=./outputs

python3 "$SKILL_DIR/scripts/parse_pdf.py" \
  --input "$INPUT_PDF" \
  --output "$OUTPUT_DIR/parsed.json"
```

### 生成 chunks 和 citations

```bash
python3 "$SKILL_DIR/scripts/chunk_odl_json.py" \
  --input "$OUTPUT_DIR/parsed.json" \
  --output "$OUTPUT_DIR/chunks.json"

python3 "$SKILL_DIR/scripts/build_citations.py" \
  --chunks "$OUTPUT_DIR/chunks.json" \
  --output "$OUTPUT_DIR/citations.json"
```

### 构建检索库

```bash
python3 "$SKILL_DIR/scripts/build_retrieval_store.py" \
  --chunks "$OUTPUT_DIR/chunks.json" \
  --citations "$OUTPUT_DIR/citations.json" \
  --retrieval-store "$OUTPUT_DIR/retrieval_store.sqlite" \
  --doc-id my-document
```

### 创建会话并提问

```bash
python3 "$SKILL_DIR/scripts/session_store.py" create \
  --session-id reading-session-001

python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id reading-session-001 \
  --query "这篇论文的主要贡献是什么？" \
  --retrieval-store "$OUTPUT_DIR/retrieval_store.sqlite" \
  --output "$OUTPUT_DIR/answer-packages/"
```

每个答案包含：
- `answer.json` — 结构化答案
- `answer.md` — Markdown 格式答案
- `citations.json` — 引用表（citation_id → page, bbox, text）
- `ANSWER_REPORT.md` — 人类可读的完整报告
- `validation_report.json` — 完整性验证结果

---

## 7. 批量解析 PDF

### 准备 manifest

```json
{
  "batch_id": "example-batch",
  "documents": [
    {
      "doc_id": "paper_001",
      "input_pdf": "/path/to/paper1.pdf",
      "metadata": { "title": "论文1", "source": "arxiv" }
    },
    {
      "doc_id": "paper_002",
      "input_pdf": "/path/to/paper2.pdf",
      "metadata": { "title": "论文2", "source": "web" }
    }
  ]
}
```

### 执行批量处理

```bash
python3 "$SKILL_DIR/scripts/batch_parse.py" \
  --manifest ./examples/sample_batch_manifest.json \
  --retrieval-store "$OUTPUT_DIR/retrieval_store.sqlite"
```

---

## 8. 生成 Chunks 和 Citations

### Chunks

```bash
python3 "$SKILL_DIR/scripts/chunk_odl_json.py" \
  --input ./outputs/parsed.json \
  --output ./outputs/chunks.json \
  --max-chars 1500
```

`chunks.json` 结构：
```json
{
  "chunks": [
    {
      "chunk_id": "chunk_001",
      "doc_id": "my-document",
      "text": "...",
      "page_number": 3,
      "element_type": "paragraph",
      "chunk_index": 0
    }
  ]
}
```

### Citations

```bash
python3 "$SKILL_DIR/scripts/build_citations.py" \
  --chunks ./outputs/chunks.json \
  --output ./outputs/citations.json
```

`citations.json` 结构：
```json
{
  "citations": [
    {
      "citation_id": "c_001",
      "page_number": 3,
      "bbox": [38.5, 410.2, 554.7, 450.0],
      "label": "Paragraph 1",
      "text": "...",
      "doc_id": "my-document",
      "chunk_id": "chunk_001"
    }
  ]
}
```

---

## 9. 构建 Retrieval Store

```bash
python3 "$SKILL_DIR/scripts/build_retrieval_store.py" \
  --chunks ./outputs/chunks.json \
  --citations ./outputs/citations.json \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --doc-id my-document
```

`retrieval_store.sqlite` 使用 **SQLite FTS5** 全文搜索。当 FTS5 不可用时，自动回退到 Python 关键词评分，无需外部依赖。

### 查询检索库

```bash
python3 "$SKILL_DIR/scripts/session_search.py" \
  --query "methodology" \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --top-k 10
```

---

## 10. 对 PDF 提问

### 会话式问答（推荐）

```bash
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id reading-session-001 \
  --query "这篇论文用什么方法？" \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --output ./outputs/answer-packages/
```

### 单次查询

```bash
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id new-session \
  --query "What is masked language modeling?" \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --output ./outputs/answer-packages/
```

### 输出说明

每个答案包包含：

| 文件 | 说明 |
|------|------|
| `answer.json` | 结构化答案，含 model_used、num_citations、citation_ids |
| `answer.md` | Markdown 答案，内联 `[c_XXX]` 引用标记 |
| `ANSWER_REPORT.md` | 完整报告，含引用表格和证据摘要 |
| `citations.json` | 引用表（citation_id → page、bbox、text） |
| `evidence_chunks.json` | 证据块列表 |
| `validation_report.json` | 完整性检查结果（PASS/FAIL per check） |

---

## 11. 多轮 Session

### 创建会话

```bash
python3 "$SKILL_DIR/scripts/session_store.py" create \
  --session-id reading-session-001
```

### 多轮问答

```bash
# 第一轮
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id reading-session-001 \
  --query "What is BERT's pre-training task?" \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --output ./outputs/answer-packages/

# 第二轮（自动注入前一轮上下文）
python3 "$SKILL_DIR/scripts/session_query.py" \
  --session-id reading-session-001 \
  --query "How does it compare to GPT?" \
  --retrieval-store ./outputs/retrieval_store.sqlite \
  --output ./outputs/answer-packages/
```

### 会话管理

```bash
# 列出所有会话
python3 "$SKILL_DIR/scripts/session_index.py" list

# 按 tag 过滤
python3 "$SKILL_DIR/scripts/session_index.py" list --tag research --status active

# 添加 tag
python3 "$SKILL_DIR/scripts/session_tags.py" add \
  --session-id reading-session-001 --tag research --tag benchmark

# 关闭会话
python3 "$SKILL_DIR/scripts/session_close.py" close --session-id reading-session-001

# 导出会话
python3 "$SKILL_DIR/scripts/session_export.py" export \
  --session-id reading-session-001 --output-dir ./exports/
```

---

## 12. 安全边界

| 边界 | 规则 |
|------|------|
| **不自动读取私人 PDF** | 需要用户显式提供 `--input` 路径，不会自动扫描目录 |
| **敏感路径拒绝** | 拒绝包含 `/.ssh/`、`/.gnupg/`、`/Browser/`、`/Token/`、`/Credentials/` 的路径 |
| **关闭/归档只改 metadata** | `session_archive.py` 和 `session_close.py` 不删除文件 |
| **清理默认为 dry-run** | `cleanup_dry_run.py` 总是 `no_delete_performed=true`，需要 `--execute` 才真实删除 |
| **Prior turns 不是证据** | 前轮对话仅作为 prompt 上下文注入，每个 turn 的证据只来自 retrieval store |
| **不修改 OpenClaw 配置** | 从不修改 `openclaw.json` 或网关配置 |
| **不接入 vector DB** | 仅使用 SQLite FTS5 |

---

## 13. 已知限制

| 限制 | 说明 |
|------|------|
| 不支持 OCR | 流式提取，纯文本 PDF；扫描版 PDF 需先做 OCR 预处理 |
| 不支持 hybrid / OCR / server 模式 | 仅快速 / 本地模式 |
| FTS5 不可用时 | Python 关键词评分自动回退 |
| Session export 不包含 retrieval_store.sqlite | 文件过大，默认排除在 `.tar.gz` 之外 |
| 清理仅为 dry-run | 真实删除需要手动 `--execute` |
| Answer synthesis 需要 OpenClaw 模型配置 | `synthesize_grounded_answer.py` 需要可用的模型网关 |

---

## 14. 常见问题

**Q: PDF 解析结果为空？**
```bash
# 尝试显式 strategy
python3 scripts/parse_pdf.py --input /path/to/file.pdf \
  --output output.json --strategy native
# 如果仍为空，说明 PDF 是扫描版（图片），需要先做 OCR
```

**Q: 检索返回零结果？**
```bash
# 检查 retrieval store 是否已有数据
sqlite3 ./outputs/retrieval_store.sqlite "SELECT COUNT(*) FROM chunks;"
# 调整 top-k
python3 scripts/session_query.py ... --top-k 30
```

**Q: 会话不存在？**
```bash
# 创建新会话
python3 scripts/session_store.py create --session-id my-session
# 或重建索引
python3 scripts/session_index.py rebuild
```

**Q: 如何归档一个会话？**
```bash
python3 scripts/session_archive.py archive --session-id my-session
# 元数据-only 操作，不删除任何文件
```

---

## 文档链接

| 文档 | 说明 |
|------|------|
| [README.md](./README.md) | 英文原版 README |
| [docs/QUICKSTART.md](./docs/QUICKSTART.md) | 英文快速开始 |
| [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) | 系统架构 |
| [docs/CLI_REFERENCE.md](./docs/CLI_REFERENCE.md) | 所有脚本命令参考 |
| [docs/SESSION_WORKFLOW.md](./docs/SESSION_WORKFLOW.md) | 会话生命周期 |
| [docs/SAFETY_BOUNDARIES.md](./docs/SAFETY_BOUNDARIES.md) | 安全边界（英文） |

---

## 开源信息

- **许可证:** MIT License（见 [LICENSE](./LICENSE)）
- **版本:** v0.5.0（稳定观察期 / 仅修复 bug）
- **仓库:** https://github.com/conanxin/openclaw-odl-pdf-skill
- **注意:** 本项目是 OpenClaw skill wrapper，不是 OpenDataLoader 官方项目
