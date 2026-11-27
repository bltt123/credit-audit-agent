# CrediAudit — 信贷进件材料智能审核 Agent

输入一批贷款申请材料（PDF / 扫描件 / 截图 / 表格），输出 **字段级结构化结果 + 可溯源证据 + 审核结论（放行 / 补件 / 人工复核 / 拒绝）+ 审计日志**。

项目的核心不是"能抽字段"，而是三件事同时成立：

1. **字段有证据** —— 每个字段必须给出 `doc_id + page + block_id + quote`，且该引文能在解析后的文档里被检索到；引不出来，字段直接判为无效（`ADR-005`）。
2. **宁可拒答也不猜** —— 置信度不足时走补件或人工复核，而不是让模型编一个最像的值。
3. **能证明它变好或变坏** —— 分层评测集 + 确定性验证器 + 失败归因 + 成本/延迟表，见 [`docs/eval-report.md`](docs/eval-report.md)。

> 领域数据全部为**合成材料**，不含任何真实个人信息，生成规则见 [`docs/data-card.md`](docs/data-card.md)。

---

## 架构

```
文件入站 (pdf / png / jpg / json)
   │
   ▼  documents/router.py ── 类型识别 → 解析器选择
Document IR  { doc_id, doc_type, pages[ blocks[ text, bbox, kind ] ] }
   │
   ▼  orchestration（LangGraph 主路径 / minimal 对照实现）
   plan ──Send──┬─→ financial_extract   结构化抽取 + 证据定位 + 置信度
                 ├─→ risk_rules          纯代码规则（DSR / HKID 校验位 / 金额区间）
                 └─→ policy_rag          政策条款检索（本地 KB，为结论找依据）
   merge ── 跨来源冲突检测（流水收入 vs 收入证明 vs 申报收入）
     │
   gate ──┬─ auto_approve
          ├─ request_more_info（缺件清单）
          ├─ reject           （命中硬性规则）
          └─ human_review ──interrupt──→ 人工审批 → Command(resume=...) 恢复
     │
   report（审核意见 + 每条结论的证据引用） + audit_events（可回放）
```

设计原则（目录由此反推，见 [`docs/architecture.md`](docs/architecture.md)）：

- **依赖单向**：`api → services → orchestration → {documents, extraction, rules, retrieval} → domain`；`domain/` 不 import 任何 LLM / DB / HTTP。
- **评测与运行时同仓**：`evals/verifiers/` 复用 `domain/` 与 `rules/`，避免线上与评测各写一套。
- **可观测是一等公民**：`observability/` 的 span 与成本计量就是评测报告的原始数据。
- **会变的东西当数据**：prompt、规则表、政策库都在 `prompts/` 与 `retrieval/data/`，改它们不动主流程。

---

## 快速开始（无需 API Key）

```bash
python -m pip install -e ".[dev]"      # 或 make install

python -m credit_audit.cli synth --out assets/synthetic   # 生成合成材料
python -m credit_audit.cli demo                          # 跑通一单，打印决策与证据
python -m pytest                                         # 单测 + 集成 + 端到端
python -m credit_audit.cli eval --dataset evals/datasets/smoke.jsonl   # 冒烟评测
```

默认 `CA_LLM_PROVIDER=mock`，抽取由一个确定性的 Mock 适配器完成（`integrations/llm/mock.py`），因此**整条链路和评测在无 Key、无网络、无外部服务时都能跑**，CI 也用它。

接真实模型只需改 `.env`：

```bash
CA_LLM_PROVIDER=openai
CA_LLM_API_KEY=sk-...
CA_LLM_MODEL=deepseek-chat
CA_LLM_BASE_URL=https://api.deepseek.com/v1
```

启动服务：

```bash
uvicorn credit_audit.api.app:app --port 8080
curl -X POST localhost:8080/v1/audit/run -H 'content-type: application/json' \
  -d '{"application_id":"APP-0001","documents":["assets/synthetic/APP-0001/id_card.pdf"]}'
```

---

## 部署

- **本地 / CI**：`docker compose up --build`（api + worker + postgres，`CA_LLM_PROVIDER=mock` 无需 Key）。
- **Kubernetes**：`deploy/helm/credit-audit/` 可选 Helm chart（Deployment / Service / ConfigMap / Secret / PVC / HPA + 迁移 Job），详见 [`deploy/README.md`](deploy/README.md)。
- 取舍与已知限制见 [`ADR-007`](docs/decisions/ADR-007-deployment-helm.md)。

## 目录

```
src/credit_audit/
├─ api/             HTTP 契约与路由（/v1/audit /v1/jobs /v1/policies）
├─ core/            config, logging, 语义化错误码, 工具权限, 生命周期
├─ domain/          纯模型：Document IR, ExtractedField, Evidence, Decision, Job, AuditEvent
├─ documents/       解析适配：pdf / image(ocr) / vlm(可选上游) / router
├─ extraction/      schema, 上下文装配, 抽取调用, 证据定位, 置信度
├─ rules/           确定性规则引擎（不调模型）
├─ retrieval/       政策条款检索（关键词 + 字符 n-gram，可插 embedding）
├─ orchestration/   state, graph(LangGraph), nodes, tools, minimal(手写对照)
├─ services/        用例与事务边界：audit / review / job
├─ workers/         后台任务进程：长解析、批量 OCR、重试
├─ integrations/    llm 适配（mock / openai-like / anthropic）, db, mcp
├─ observability/   span、成本计量、运行记录落盘
├─ prompts/         版本化提示模板（含 versions/ 快照）
└─ testing/         合成材料生成器与夹具加载
evals/              数据集 / 验证器 / 运行器 / 报告
docs/               架构、威胁模型、数据说明、评测报告、ADR、踩坑记录
deploy/             docker-compose + Helm chart（可选部署层，见 deploy/README.md）
```

## 评测

| 层 | 内容 |
|---|---|
| 数据集 | `smoke.jsonl`（冒烟 10 条）· `gold.jsonl`（60 条分层：易 20 / 中 20 / 对抗 10 / 规则边界 10）· `prefix_regression.jsonl`（轨迹前缀回归） |
| 验证器 | 字段 exact/容差、**证据可溯源**、决策分类、规则断言、跨家族 LLM judge（可选） |
| 指标 | 字段准确率 / 拒答率 / 误拒率 / 证据命中率 / 决策准确率 / Pass^k / 单文档成本 / p50-p95 延迟 |
| 报告 | `docs/eval-report.md`，含失败归因 Top-N 与"已知局限" |

> 60 条样本的标准误约 ±6.5pp（p=0.7 时 95% 区间 ±13pp），因此报告只用于**诊断失败模式**，不用于宣称提升幅度。

## 设计文档

| 文档 | 内容 |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | 分层、依赖方向、状态机、时序 |
| [`docs/threat-model.md`](docs/threat-model.md) | 文档内注入、工具权限、MCP 供应链风险 |
| [`docs/data-card.md`](docs/data-card.md) | 合成数据生成规则与使用边界 |
| [`docs/eval-report.md`](docs/eval-report.md) | 评测结果、失败归因、成本表 |
| [`docs/decisions/`](docs/decisions/) | ADR-001 … ADR-006 |
| [`docs/bugs/`](docs/bugs/) | 实际踩坑记录 |

## 明确不做

- 不做 VLM **兜底**（低置信度直接转人工，理由见 `ADR-004`）；但提供**可选** `VLM-as-IR` 上游（`CA_VLM_PROVIDER`，默认 `off`，只产 text+bbox 的 IR）
- 不做前端（`cli` + FastAPI 足够演示）
- 不接外部舆情 / 工商查询（外部源不稳定，评测不可复现；MCP 仅作为可选工具层示例）
- 不上 MQ / 消息中间件（异步仍用任务表，理由见 `ADR-006`）
- K8s / Helm：提供**可选**部署层 `deploy/helm/`（默认仍单机 / compose，见 `ADR-007`）

## License

MIT
