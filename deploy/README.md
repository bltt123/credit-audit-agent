# 部署

本目录提供两种部署方式。本地/CI 用 `docker-compose.yml`（仓库根目录）即可；Kubernetes 用这里的 Helm chart。

> **状态说明**：这些清单**按生产实践编写但未在本机 `helm install` / `kubectl apply` 实测**（受环境限制）。
> 语法与字段按 Chart 规范书写；上集群前请先 `helm lint deploy/helm/credit-audit` 与 `helm template ...` 自检一遍。

## 本地：docker-compose

```bash
docker compose up --build      # api :8080 + worker + postgres
```

- 默认 `CA_LLM_PROVIDER=mock`，无需任何外部 API Key 即可跑通。
- compose 用 Postgres 走 `langgraph` 引擎；SQLite 单机路径见根 `README`。

## Kubernetes：Helm chart

```bash
# 自检（不连集群）
helm lint deploy/helm/credit-audit
helm template crediaudit deploy/helm/credit-audit -n crediaudit > /tmp/rendered.yaml

# 安装
helm upgrade --install crediaudit deploy/helm/credit-audit -n crediaudit --create-namespace \
  --set image.repository=<your-registry>/credit-audit-agent --set image.tag=<tag>
```

### 组成

| 资源 | 说明 |
|---|---|
| `Deployment/api` | FastAPI 服务，`/health` 存活+就绪探针，非 root(uid 10001)，只读根之外仅挂载 artifacts |
| `Deployment/worker` | 后台任务进程 `credit_audit.workers.runner` |
| `Job/migrate` | `alembic upgrade head`，作为 `post-install/post-upgrade` hook，先 `pg_isready` 等库 |
| `ConfigMap` | 非敏感配置（引擎、provider、embedding/vlm 开关等） |
| `Secret` | `CA_DATABASE_URL` 与各 API key（推荐用 `secrets.existingSecret` 外置托管） |
| `Service` / `Ingress`(可选) / `HPA`(可选) / `PVC` | 网络、伸缩、artifacts 持久卷 |
| `StatefulSet/postgres`(可选) | 仅 dev/demo，生产请关闭并接托管库 |

### 关键 k8s 配置

- `config`：透传为 `CA_*` 环境变量；embedding / VLM 默认 `off`，与本地一致。
- `secrets.existingSecret`：生产必填，指向形如含
  `database-url / llm-api-key / judge-api-key / embedding-api-key / vlm-api-key` 的 Secret。
- `persistence`：artifacts（traces、sqlite db、评测产物）挂 `/srv/artifacts`。

### 已知限制（务必读）

1. **worker 单副本**：任务领取 `claim_next()` 未用 `FOR UPDATE SKIP LOCKED`，多 worker 会重复领取——扩容前先改（见 `ADR-006` 的"什么情况下会改变"）。
2. **artifacts 用 RWO**：api 与 worker 同挂一个 `ReadWriteOnce` PVC，跨节点调度会冲突；多节点请换 RWX 或对象存储。
3. **bundled Postgres 仅 demo**：数据与口令在 values 中，生产请用托管库 + `existingSecret`。
4. **迁移与启动顺序**：migration 是 post-install hook，理论上 api 可能先于迁移就绪；生产可用 initContainer 或 `pre-install` + 独立 readiness 门控。

## 镜像

```bash
docker build -t <your-registry>/credit-audit-agent:0.1.0 .
```

镜像内已包含 `alembic.ini` 与 `migrations/`，迁移 Job 直接复用同一镜像。
