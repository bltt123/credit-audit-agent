# ADR-007：引入可选部署层（Helm/K8s），修订 ADR-006

**状态**：已采纳（修订 [ADR-006](ADR-006-no-mq-no-microservices.md) 中的"部署"一行）

## 背景

ADR-006 当时判断"个人项目不上 Helm / K8s，照抄公司仓库会被问'为什么'会露馅"。
这是**规模匹配**的合理取舍：单机批处理、单 worker、SQLite 起步。

但现在目标变了：要作为**生产级雏形作品**展示，评审看的就是"能不能上生产、怎么上"。
一个连部署清单都没有的项目，在"可上线"这一维度上是缺项的。

## 决策

在 **不改变默认运行方式**的前提下，**补一个可选的部署层**：

- 仓库根 `docker-compose.yml` 维持本地路径；新增 `deploy/helm/credit-audit/` Helm chart；
- 镜像继续单进程（api / worker 分别启动），**不拆微服务**；
- 迁移用同一镜像跑 `alembic upgrade head`（镜像内置 alembic 与 migrations）；
- bundled Postgres 仅 dev/demo，生产指向托管库。

## 与 ADR-006 的关系

- **仍然不引入 MQ / 消息中间件**：异步仍是 `jobs` 表 + worker 进程。
- **仍然不拆微服务**：api 与 worker 是同一镜像的不同入口。
- **仅"部署"一行修订**：从"只用 Dockerfile + compose"升级为"compose + 可选 Helm"。
- ADR-006 的**单 worker / at-most-once 上限不变**——所以 chart 默认 worker 单副本，
  并在 `deploy/README.md` 明确"扩 worker 前先加 `SKIP LOCKED`"。

## 后果

- ✅ 可上生产的"形"齐了：Deployment/Service/Ingress/ConfigMap/Secret/PVC/HPA/迁移 Job、非 root、探针、资源限额；
- ⚠️ 这些清单**未在本机实测**（受环境限制），上集群前需 `helm lint` / `helm template` 自检；
- ⚠️ artifacts 用 RWO、worker 单副本等限制仍在（属 ADR-006 的已知上限）。

## 什么情况下会改变

1. 真的要接生产流量 → 先把 worker 领取改成 `FOR UPDATE SKIP LOCKED` 或 pgmq，artifacts 换对象存储；
2. 多团队/多副本边界清晰后 → 再考虑拆 api / worker 为独立服务（届时另立 ADR）。
