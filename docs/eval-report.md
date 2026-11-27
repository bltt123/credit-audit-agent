# 评测报告

> 本文件是**方法与模板**。数字由 `python -m credit_audit.cli eval` 生成到
> `evals/reports/`，避免手抄导致报告与代码不一致。下面的表格在每次实质变更后重跑并更新。

## 1. 指标定义

| 指标 | 定义 | 为什么重要 |
|---|---|---|
| `pass_all` | 决策 + 证据 + 规则 + 字段全部通过的比例 | 唯一"整体没坏"的指标 |
| `decision_accuracy` | 决策标签与手写期望一致的比例 | 业务可解释 |
| `field_accuracy` | 每单期望字段的匹配率（金额容差 1e-6 相对） | 抽取质量 |
| `evidence_grounding` | 报告中每个非空字段的引文能在**重新解析**的原文中定位的比例 | 幻觉的直接度量 |
| `latency_p50/p95` | 端到端耗时 | 单文档成本与体验 |
| `cost_per_case_usd` | 按 provider 价表的 token 成本 | 可优化的前提 |

规则断言（`evals/verifiers/rules_assert.py`）保证"标签对但理由错"也算失败。

## 2. 数据集

| 文件 | 规模 | 内容 |
|---|---|---|
| `smoke.jsonl` | 10 | 8 个变体全覆盖，CI 用 |
| `gold.jsonl` | 60 | 易 20 / 中 20 / 对抗 10 / 边界 10 |
| `prefix_regression.jsonl` | 15 | 只验证"该拒答时拒答、该转人工时转人工" |

样本量说明：60 条在 p≈0.9 时 95% 置信区间约 ±7.6pp，只够**诊断失败模式**，
不足以宣称小幅提升。报告里不写"提升 X%"，只写"哪一类失败被修掉了"。

## 3. 当前结果

运行：

```bash
python -m credit_audit.cli eval --dataset evals/datasets/smoke.jsonl     # 离线，MockLLM
python -m credit_audit.cli eval --dataset evals/datasets/gold.jsonl      # 需要真实 Key
```

结果表由 CLI 打印并写入 `evals/reports/report-<dataset>-<engine>.md`。
在这里粘贴最近一次运行的关键行（保持与仓库代码同一 commit）：

| 日期 | 数据集 | 引擎 | provider | pass_all | decision_acc | field_acc | evidence | p95 ms | $/case |
|---|---|---|---|---|---|---|---|---|---|
| 待填 | smoke | langgraph | mock | | | | | | |

## 4. 失败归因

每次评测后按"首个失败环节"归类，只记前三类：

| 类别 | 例子 | 典型修法 |
|---|---|---|
| 解析 | 文本层缺失、块切分把两个字段并成一行 | 改 router / 调整块粒度 |
| 抽取 | 锚点变化导致 value 为空 | 改 hint 或 prompt |
| 归并 | 多来源数值差异被误判为冲突 | 调容差与来源优先级 |
| 决策 | 软性告警被当成硬性拒绝 | 改 gate 的顺序与映射 |

## 5. 已知局限

1. MockLLM 是确定性的，**不代表真实模型**的抽取波动；切真实 provider 后必须重跑；
2. 合成语料无 OCR 噪声，`evidence_grounding` 在真实扫描件上会下降；
3. 对抗样本只有注入一类，缺跨页表格、错页、重复页；
4. 延迟数字包含 PDF 解析，不能直接对比纯 LLM 调用；
5. 未做 Pass^k（同一 case 多次运行）的稳定性统计，`gold.jsonl` 的 seed 维度可扩展。
