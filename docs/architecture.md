# 架构

## 1. 分层与依赖方向

```
api/            HTTP 契约与路由
  └─ services/  用例与事务边界（引擎选择、计时、持久化、审计事件）
       └─ orchestration/   控制流（state / nodes / graph / minimal）
            └─ documents/ extraction/ rules/ retrieval/   能力层
                 └─ domain/   纯模型与协议，零 I/O
integrations/   LLM / DB / MCP 适配器（只被上层调用）
observability/  span、成本计量、运行记录
```

规则：**箭头只能向下**。

- `domain/` 不 import 任何 LLM SDK、数据库驱动或 HTTP 客户端；
- 节点（`orchestration/nodes/`）只依赖 `domain/` 和注入的 `RunContext`，因此可以在单测里用 MockLLM 跑；
- `integrations/` 提供协议实现，不反向依赖 `services/`；
- 新增一个 provider / 存储 / 传输，只改 `integrations/` 下的一处。

## 2. 状态机

```
plan ──Send(N)──> financial_extract × N ──┐
                                          v
                                        merge ──┬─> risk_rules  ──┐
                                                └─> policy_rag  ──┴─> gate
gate ──┬─ auto_approve ─────────────────────────────> report
       ├─ request_more_info ───────────────────────> report
       ├─ reject ──────────────────────────────────> report
       └─ human_review ──interrupt──> (审核人) ──resume──> report
```

**为什么是两波并行而不是一波三路**：文档级抽取彼此独立，可以真并行；`risk_rules` 与 `policy_rag` 依赖**合并后的字段值**。把三者塞进同一波只是多一个同步点，不会更快。这个区分在 `docs/decisions/ADR-001` 里有代码对照。

## 3. 关键数据契约

| 模型 | 位置 | 说明 |
|---|---|---|
| `DocumentIR` | `domain/document.py` | fact: 页面 → 块 → 文本 + bbox；`locate_quote()` 是证据校验的唯一原语 |
| `ExtractedField` | `domain/extraction.py` | value + confidence + `Evidence[]`；`accepted` 等价于"至少一条可定位引文" |
| `AuditReport` | `domain/decision.py` | 决策 + 理由 + 冲突 + 字段 + 规则 + 政策引用 + 成本/延迟 |
| `Job` | `domain/job.py` | 后台任务状态机（queued → running → awaiting_review → succeeded/failed/dead） |
| `AuditEvent` | `domain/audit.py` | 追加式审计事件 |

所有状态都可 JSON 序列化——这是 checkpoint 能恢复的前提。

## 4. 错误模型

`AppError` 携带 `ErrorCode` 与 `retryable`：

- 可重试（超时、坏 JSON、工具临时失败）→ 抽取器按指数退避重试，任务回队列；
- 不可重试（格式不支持、权限）→ 立即失败，API 按语义状态码返回；
- 文档级失败不炸整单：`plan` 记入 `errors`，只要还有可解析材料就继续；**一份都解析不了**才抛错。

## 5. Prompt 与规则即数据

- `prompts/*.md` + `prompts/versions/` 快照：prompt 变更应触发回归，而不是悄悄上线；
- `extraction/schema.py` 的 `FIELD_SPECS`：新增文档类型 = 改表；
- `rules/engine.py` 的 `RULES`：新增规则 = 加一行，谓词是纯函数；
- `retrieval/data/policy_clauses.json`：政策库是数据文件，可版本化、可 diff。

## 6. 可观测性

`RunContext` 持有 `Tracer` 与 `CostMeter`：

- 每个节点一个 span，`audit.run` 为根；
- 每次 LLM 调用按 `stage` 记账，报告里的 `cost_usd` 就是它的汇总；
- 运行结束写 `artifacts/traces/runs.jsonl`，评测报告从中取数，不手抄。
