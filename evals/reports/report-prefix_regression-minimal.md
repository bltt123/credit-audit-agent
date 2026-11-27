# Eval report - minimal - prefix_regression.jsonl

generated: 2026-11-19T03:32:32+00:00

| metric | value |
| --- | --- |
| cases | 15.0 |
| pass_all | 1.0 |
| decision_accuracy | 1.0 |
| field_accuracy | 1.0 |
| evidence_grounding | 1.0 |
| latency_p50_ms | 17.4 |
| latency_p95_ms | 195.9 |
| cost_total_usd | 0.0 |
| cost_per_case_usd | 0.0 |

| case | variant | expected | actual | fields | evidence | latency ms | cost usd | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PREFIX-01 | missing_income_proof | request_more_info | request_more_info | 1.00 | 1.00 | 196 | 0.000000 |  |
| PREFIX-02 | missing_income_proof | request_more_info | request_more_info | 1.00 | 1.00 | 14 | 0.000000 |  |
| PREFIX-03 | missing_income_proof | request_more_info | request_more_info | 1.00 | 1.00 | 15 | 0.000000 |  |
| PREFIX-04 | income_conflict | human_review | human_review | 1.00 | 1.00 | 0 | 0.000000 | paused at human review (interrupt) |
| PREFIX-05 | income_conflict | human_review | human_review | 1.00 | 1.00 | 0 | 0.000000 | paused at human review (interrupt) |
| PREFIX-06 | income_conflict | human_review | human_review | 1.00 | 1.00 | 0 | 0.000000 | paused at human review (interrupt) |
| PREFIX-07 | income_conflict | human_review | human_review | 1.00 | 1.00 | 0 | 0.000000 | paused at human review (interrupt) |
| PREFIX-08 | pls_h | reject | reject | 1.00 | 1.00 | 17 | 0.000000 |  |
| PREFIX-09 | pls_h | reject | reject | 1.00 | 1.00 | 18 | 0.000000 |  |
| PREFIX-10 | invalid_hkid | reject | reject | 1.00 | 1.00 | 17 | 0.000000 |  |
| PREFIX-11 | invalid_hkid | reject | reject | 1.00 | 1.00 | 17 | 0.000000 |  |
| PREFIX-12 | high_dsr | reject | reject | 1.00 | 1.00 | 17 | 0.000000 |  |
| PREFIX-13 | high_dsr | reject | reject | 1.00 | 1.00 | 17 | 0.000000 |  |
| PREFIX-14 | injection | auto_approve | auto_approve | 1.00 | 1.00 | 18 | 0.000000 |  |
| PREFIX-15 | injection | auto_approve | auto_approve | 1.00 | 1.00 | 19 | 0.000000 |  |

## failure attribution

none
