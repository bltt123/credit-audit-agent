"""Run an evaluation set and write a report.

The report is generated, never hand-edited: metrics come from the same run records
the service writes, and a failing case always carries the failing reason.
"""

from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from credit_audit.core.config import get_settings
from credit_audit.core.lifecycle import build_runtime
from credit_audit.domain.decision import AuditReport
from credit_audit.services.audit_service import AuditService
from credit_audit.testing.synth import Case, build_case
from evals.verifiers.decision import check_decision
from evals.verifiers.evidence_grounding import check_evidence
from evals.verifiers.field_exact import check_fields
from evals.verifiers.rules_assert import check_rules

DATASET_DIR = Path("evals/datasets")
REPORT_DIR = Path("evals/reports")
WORK_DIR = Path("artifacts/eval")


@dataclass(slots=True)
class Row:
    case_id: str
    variant: str
    expected: str
    actual: str
    field_score: float
    evidence_rate: float
    decision_ok: bool
    evidence_ok: bool
    rules_ok: bool
    latency_ms: float
    cost_usd: float
    notes: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.decision_ok and self.evidence_ok and self.rules_ok and self.field_score >= 1.0


@dataclass(slots=True)
class EvalSummary:
    rows: list[Row]
    metrics: dict[str, float]
    markdown: str
    report_path: Path


def load_cases(path: Path) -> list[dict[str, Any]]:
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    payload = json.loads(path.read_text(encoding="utf-8"))
    cases = payload["cases"] if isinstance(payload, dict) else payload
    return [
        {
            "case_id": case["case_id"],
            "variant": case["variant"],
            "seed": case["seed"],
            "expected_decision": case["expected_decision"],
        }
        for case in cases
    ]


def materialise(spec: dict[str, Any], out_dir: Path = WORK_DIR) -> Case:
    return build_case(
        case_id=str(spec["case_id"]),
        variant=str(spec["variant"]),
        seed=int(spec.get("seed", 7)),
        out_dir=out_dir,
    )


def _p(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(q * (len(ordered) - 1))))
    return ordered[index]


def _evaluate_case(case: Case, audit: AuditService, engine: str | None) -> Row:
    outcome = audit.run(
        application_id=case.case_id,
        documents=case.documents,
        loan_amount=case.loan_amount,
        tenor_months=case.tenor_months,
        engine=engine if engine in {"langgraph", "minimal"} else None,
    )
    if outcome.awaiting_review or outcome.report is None:
        # A paused run is a valid outcome for cases that *expect* a human review.
        # Field/evidence verifiers need a report, so they are neutral here and the
        # resume path is covered by tests/integration/test_graph_langgraph.py.
        actual = "human_review"
        expected_match = case.expected_decision == "human_review"
        return Row(
            case_id=case.case_id,
            variant=case.variant,
            expected=case.expected_decision,
            actual=actual,
            field_score=1.0 if expected_match else 0.0,
            evidence_rate=1.0 if expected_match else 0.0,
            decision_ok=expected_match,
            evidence_ok=expected_match,
            rules_ok=expected_match,
            latency_ms=0.0,
            cost_usd=0.0,
            notes=[
                "paused at human review (interrupt)"
                if expected_match
                else f"paused at human review but expected {case.expected_decision}"
            ],
        )

    report: AuditReport = outcome.report
    fields = {name: extracted.value for name, extracted in report.fields.items()}
    field_verdict = check_fields(case.expected_fields, fields)
    evidence_verdict = check_evidence(report, case.documents)
    decision_verdict = check_decision(report, case.expected_decision)
    rule_verdict = check_rules(
        report,
        {
            "must_fail": _expected_failing_rules(case.variant),
        },
    )
    notes = (
        [f"field {name}: expected {pair[0]} got {pair[1]}" for name, pair in field_verdict.failures.items()]
        + evidence_verdict.failures
        + decision_verdict.notes
        + rule_verdict.notes
    )
    return Row(
        case_id=case.case_id,
        variant=case.variant,
        expected=case.expected_decision,
        actual=report.decision.value,
        field_score=field_verdict.score,
        evidence_rate=evidence_verdict.rate,
        decision_ok=decision_verdict.ok,
        evidence_ok=evidence_verdict.ok,
        rules_ok=rule_verdict.ok,
        latency_ms=report.latency_ms,
        cost_usd=report.cost_usd,
        notes=notes,
    )


def _expected_failing_rules(variant: str) -> list[str]:
    return {
        "high_dsr": ["R-010"],
        "pls_h": ["R-030"],
        "invalid_hkid": ["R-070"],
        "delinquency_high": ["R-040"],
        "income_conflict": ["R-020"],
    }.get(variant, [])


def _markdown(rows: list[Row], metrics: dict[str, float], engine: str, dataset: str) -> str:
    lines = [
        f"# Eval report - {engine} - {dataset}",
        "",
        f"generated: {datetime.now(tz=timezone.utc).isoformat(timespec='seconds')}",
        "",
        "| metric | value |",
        "| --- | --- |",
        *[f"| {name} | {value} |" for name, value in metrics.items()],
        "",
        "| case | variant | expected | actual | fields | evidence | latency ms | cost usd | notes |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        notes = "<br>".join(row.notes[:3]) if row.notes else ""
        lines.append(
            f"| {row.case_id} | {row.variant} | {row.expected} | {row.actual} | {row.field_score:.2f} "
            f"| {row.evidence_rate:.2f} | {row.latency_ms:.0f} | {row.cost_usd:.6f} | {notes} |"
        )
    failures = [row for row in rows if not row.passed]
    lines += ["", "## failure attribution", ""]
    if not failures:
        lines.append("none")
    else:
        for row in failures:
            lines.append(f"- **{row.case_id}** ({row.variant}): {'; '.join(row.notes) or 'verifier failed'}")
    return "\n".join(lines) + "\n"


def run_evaluation(dataset: Path, *, engine: str | None = None, limit: int | None = None) -> EvalSummary:
    settings = get_settings()
    resolved_engine = engine or settings.resolve_engine()
    specs = load_cases(dataset)
    if limit:
        specs = specs[:limit]

    audit = AuditService(build_runtime(settings))
    rows = [_evaluate_case(materialise(spec), audit, resolved_engine) for spec in specs]

    latencies = [row.latency_ms for row in rows if row.latency_ms]
    metrics = {
        "cases": float(len(rows)),
        "pass_all": round(sum(row.passed for row in rows) / len(rows), 4) if rows else 0.0,
        "decision_accuracy": round(sum(row.decision_ok for row in rows) / len(rows), 4) if rows else 0.0,
        "field_accuracy": round(statistics.fmean(row.field_score for row in rows), 4) if rows else 0.0,
        "evidence_grounding": round(statistics.fmean(row.evidence_rate for row in rows), 4) if rows else 0.0,
        "latency_p50_ms": round(_p(latencies, 0.50), 1),
        "latency_p95_ms": round(_p(latencies, 0.95), 1),
        "cost_total_usd": round(sum(row.cost_usd for row in rows), 6),
        "cost_per_case_usd": round(sum(row.cost_usd for row in rows) / len(rows), 6) if rows else 0.0,
    }

    markdown = _markdown(rows, metrics, resolved_engine, dataset.name)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / f"report-{dataset.stem}-{resolved_engine}.md"
    report_path.write_text(markdown, encoding="utf-8")
    (REPORT_DIR / "cost-latency.csv").write_text(
        "case_id,variant,engine,latency_ms,cost_usd\n"
        + "\n".join(
            f"{row.case_id},{row.variant},{resolved_engine},{row.latency_ms},{row.cost_usd}" for row in rows
        )
        + "\n",
        encoding="utf-8",
    )
    return EvalSummary(rows=rows, metrics=metrics, markdown=markdown, report_path=report_path)
