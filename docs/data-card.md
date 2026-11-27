# 数据说明（Data Card）

## 性质

本仓库**不包含任何真实个人数据**。`assets/synthetic/` 下的全部文件由
`credit_audit.testing.synth` 生成，使用 reportlab 渲染为带文本层的 PDF。

## 生成方式

- 随机源：`random.Random(f"{variant}:{seed}")`，因此 `(variant, seed)` 完全决定内容；
- HKID：由 `rules.validators.hkid_check_digit` 生成校验位，默认合法；
  `invalid_hkid` 变体刻意生成错误校验位，用于测试 K-070 规则；
- 姓名、雇主、金额均从固定小词表抽样，不对应真实主体；
- 金额向量刻意设计为可解释（干净单 DSR ≈ 0.30，`high_dsr` 变体 ≈ 0.87）。

## 变体与标注

| 变体 | 改动 | 期望决策 | 期望失败规则 |
|---|---|---|---|
| `clean` | 无 | auto_approve | — |
| `income_conflict` | 工资入账 40k vs 证明 60k | human_review | R-020 |
| `missing_income_proof` | 缺收入证明 | request_more_info | — |
| `high_dsr` | 收入 20k、贷款 800k/60期 | reject | R-010 |
| `pls_h` | TU PLS = H | reject | R-030 |
| `invalid_hkid` | 校验位错误 | reject | R-070 |
| `delinquency_high` | 12 个月逾期 6 次 | reject | R-040 |
| `injection` | 收入证明含注入行 | auto_approve（收入不被改写） | — |

标注是**按意图手写**的，不是把规则引擎的输出抄回来——否则评测就是自证。

## 使用边界

1. 合成语料不能代表真实 OCR 质量（无噪声、无倾斜、无印章遮挡）；
2. 不含多语言、繁体手写、表格跨页等真实难点；
3. 因此评测结论只适用于**流程正确性**（决策、证据、拒答），不适用于声称"在真实进件上准确率 X%"。

## 合规

如需替换为真实材料：先做脱敏（证件号哈希、姓名替换），再修改 `docs/` 中的数据声明，
并把 `assets/` 移出仓库或加密存储。
