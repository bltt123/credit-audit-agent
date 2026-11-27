# 架构决策记录（ADR）

| 编号 | 决策 | 状态 |
|---|---|---|
| [ADR-001](ADR-001-langgraph-vs-handwritten.md) | 用 LangGraph 做生产控制流，手写实现只作对照 | 已采纳 |
| [ADR-002](ADR-002-rules-vs-model.md) | 规则与模型的边界：算数/阈值不进模型 | 已采纳 |
| [ADR-003](ADR-003-checkpointer.md) | 人工审批用持久化 checkpoint，Postgres 为生产目标 | 已采纳 |
| [ADR-004](ADR-004-no-vlm-fallback.md) | 不做 VLM 兜底，低置信度转人工 | 已采纳 |
| [ADR-005](ADR-005-evidence-veto.md) | 证据不可定位的字段直接作废（一票否决） | 已采纳 |
| [ADR-006](ADR-006-no-mq-no-microservices.md) | 不引入 MQ / K8s / 微服务，用任务表 | 已采纳（"部署"一行由 ADR-007 修订） |
| [ADR-007](ADR-007-deployment-helm.md) | 引入可选 Helm 部署层，修订 ADR-006 的部署取舍 | 已采纳 |

格式：背景 → 决策 → 备选 → 后果 → 失效条件。每条都要有"什么情况下我会改变决定"，
否则 ADR 只是自我表扬。
