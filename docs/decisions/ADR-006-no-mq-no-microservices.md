# ADR-006：不引入 MQ / K8s / 微服务

**状态**：已采纳

## 背景

真实金融系统里这些组件都有其位置。但本项目是单机批处理：一次进件 4–5 份文档，
一天几千单是上限量级。

## 决策

| 需要的能力 | 选择 | 不选 | 理由 |
|---|---|---|---|
| 异步任务 | `jobs` 表 + 独立 worker 进程 | Kafka / Pulsar / Celery | 没有跨服务吞吐需求；多一个 broker 就多一类故障与一套运维 |
| 重试与死信 | `attempts` / `max_attempts` / `status=dead` | 独立 DLQ 组件 | 死信就是一行数据，不需要一个中间件 |
| 部署 | Dockerfile + docker-compose | Helm / K8s | 个人项目的 Helm 是照抄公司仓库，被问"为什么"会露馅 |
| 服务拆分 | 单进程模块化（api / workers 可分别启动） | 微服务 | 没有独立伸缩与团队边界，拆分只增加网络调用与一致性问题 |
| 向量库 | 进程内索引 + 字符 n-gram | Milvus / pgvector 起步 | 政策条款 < 100 条，向量库是过度设计；`search()` 已是可替换的缝 |

## 后果与上限

- **单 worker、at-most-once**：`claim_next()` 没有 `SKIP LOCKED`，多 worker 会重复领取；
- 任务与运单强耦合（job payload 里带文档路径），不适合跨机器分发；
- 大文件解析会占满一个 worker 的 CPU/内存。

## 什么情况下会改变

1. 需要多副本 worker → 至少加 `FOR UPDATE SKIP LOCKED` 或换 Postgres 队列（pgmq）；
2. 单日任务量或文档体积跨数量级 → 引入对象存储 + 队列，并把解析拆成独立服务；
3. 多团队各自维护规则/政策 → 规则与政策库拆成独立服务，接口用 `PolicyClause` 契约。
