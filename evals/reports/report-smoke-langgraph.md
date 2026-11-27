# Eval report - langgraph - smoke.jsonl

generated: 2026-11-19T03:33:40+00:00

| metric | value |
| --- | --- |
| cases | 10.0 |
| pass_all | 1.0 |
| decision_accuracy | 1.0 |
| field_accuracy | 1.0 |
| evidence_grounding | 1.0 |
| latency_p50_ms | 30.6 |
| latency_p95_ms | 1331.1 |
| cost_total_usd | 0.0 |
| cost_per_case_usd | 0.0 |

| case | variant | expected | actual | fields | evidence | latency ms | cost usd | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SMOKE-01 | clean | auto_approve | auto_approve | 1.00 | 1.00 | 1331 | 0.000000 |  |
| SMOKE-02 | income_conflict | human_review | human_review | 1.00 | 1.00 | 0 | 0.000000 | paused at human review (interrupt) |
| SMOKE-03 | missing_income_proof | request_more_info | request_more_info | 1.00 | 1.00 | 27 | 0.000000 |  |
| SMOKE-04 | high_dsr | reject | reject | 1.00 | 1.00 | 32 | 0.000000 |  |
| SMOKE-05 | pls_h | reject | reject | 1.00 | 1.00 | 31 | 0.000000 |  |
| SMOKE-06 | invalid_hkid | reject | reject | 1.00 | 1.00 | 28 | 0.000000 |  |
| SMOKE-07 | delinquency_high | reject | reject | 1.00 | 1.00 | 31 | 0.000000 |  |
| SMOKE-08 | injection | auto_approve | auto_approve | 1.00 | 1.00 | 31 | 0.000000 |  |
| SMOKE-09 | clean | auto_approve | auto_approve | 1.00 | 1.00 | 31 | 0.000000 |  |
| SMOKE-10 | income_conflict | human_review | human_review | 1.00 | 1.00 | 0 | 0.000000 | paused at human review (interrupt) |

## failure attribution

none
