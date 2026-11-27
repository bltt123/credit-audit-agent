# ADR-003：人工审批用持久化 checkpoint

**状态**：已采纳

## 背景

"转人工复核"不是同步等待：审核人可能在几小时后处理。进程重启、部署、
扩容都不能让待审的申请消失。

## 决策

- 图的 `interrupt` 点由 LangGraph checkpointer 持久化；
- 生产目标是 Postgres（`langgraph-checkpoint-postgres`），本地回落到 SQLite，再回落到内存；
- 回落时**显式打 WARNING**（`integrations/db/checkpointer.py`），避免把内存版当成持久化；
- 恢复通过 `Command(resume={...})` + 同一个 `thread_id=run_id`。

## 备选

| 方案 | 问题 |
|---|---|
| 进程内字典 | 重启即丢，多副本不一致 |
| 自己存"待审批任务表"再重放整个图 | 重放要重新解析/抽取，成本与副作用不可控 |
| Celery 长任务挂起 | worker 不能跨几小时挂住；超时与重投会把状态搞乱 |

## 后果

- 待审批状态随图一起保存，恢复无需重跑前序节点；
- 审计事件里记录 `human_reviewed`（操作人、时间、结论），可追溯；
- `minimal.py` 无法做到这一点，这正是它的边界案例（ADR-001）。

## 什么情况下会改变

若审批链路出现"多级会签、超时自动升级"，需要在 checkpoint 之外引入审批工作流表，
但图状态仍应作为执行事实保留。
