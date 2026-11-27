"""Compare the two control-flow engines on identical cases.

Reported honestly: this is an observational comparison on a small deterministic
subset with a mock model. It measures scheduling overhead and behaviour parity, not
model quality - and the write-up says so (ADR-001).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from credit_audit.core.config import get_settings
from credit_audit.core.lifecycle import build_runtime
from credit_audit.services.audit_service import AuditService
from evals.runners.run_eval import load_cases, materialise


@dataclass(slots=True)
class EngineStat:
    engine: str
    cases: int = 0
    decisions_match: int = 0
    wall_ms: float = 0.0
    cost_usd: float = 0.0


def _run_engine(engine: str, dataset: Path, limit: int) -> EngineStat:
    settings = get_settings()
    audit = AuditService(build_runtime(settings))
    stat = EngineStat(engine=engine)
    for spec in load_cases(dataset)[:limit]:
        case = materialise(spec)
        started = time.perf_counter()
        outcome = audit.run(
            application_id=case.case_id,
            documents=case.documents,
            loan_amount=case.loan_amount,
            tenor_months=case.tenor_months,
            engine=engine,
        )
        stat.wall_ms += (time.perf_counter() - started) * 1000
        stat.cases += 1
        actual = outcome.decision
        stat.decisions_match += int(actual == case.expected_decision)
        if outcome.report is not None:
            stat.cost_usd += outcome.report.cost_usd
    return stat


def _line_count(path: Path) -> int:
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def compare_engines(dataset: Path, *, limit: int = 6) -> str:
    minimal = _run_engine("minimal", dataset, limit)
    try:
        langgraph = _run_engine("langgraph", dataset, limit)
    except Exception as exc:  # noqa: BLE001 - comparison is a diagnostic tool
        return f"langgraph engine unavailable: {type(exc).__name__}: {exc}"

    minimal_lines = _line_count(Path("src/credit_audit/orchestration/minimal.py"))
    graph_lines = _line_count(Path("src/credit_audit/orchestration/graph.py")) + sum(
        _line_count(path) for path in Path("src/credit_audit/orchestration/nodes").glob("*.py")
    )

    lines = [
        f"# engine comparison - {dataset.name} - {limit} cases - provider={get_settings().llm_provider}",
        "",
        "| engine | cases | decision match | wall ms total | wall ms/case | cost usd | orchestration LOC |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        f"| minimal | {minimal.cases} | {minimal.decisions_match}/{minimal.cases} | {minimal.wall_ms:.0f} "
        f"| {minimal.wall_ms / max(minimal.cases, 1):.0f} | {minimal.cost_usd:.6f} | {minimal_lines} |",
        f"| langgraph | {langgraph.cases} | {langgraph.decisions_match}/{langgraph.cases} | {langgraph.wall_ms:.0f} "
        f"| {langgraph.wall_ms / max(langgraph.cases, 1):.0f} | {langgraph.cost_usd:.6f} | {graph_lines} |",
        "",
        "Interpretation: decisions must match (parity); wall time is dominated by parsing and the mock model, "
        "so treat the delta as overhead, not as a quality signal.",
    ]
    return "\n".join(lines)
