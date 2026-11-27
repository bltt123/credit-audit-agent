"""Single developer entry point.

python -m credit_audit.cli synth  --out assets/synthetic
python -m credit_audit.cli demo   --variant clean
python -m credit_audit.cli eval   --dataset evals/datasets/smoke.jsonl
python -m credit_audit.cli compare
python -m credit_audit.cli serve  --port 8080
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from credit_audit.core.lifecycle import build_runtime
from credit_audit.core.logging import configure_logging
from credit_audit.domain.decision import AuditReport
from credit_audit.services.audit_service import AuditService
from credit_audit.testing.synth import VARIANTS, build_case, synth_corpus

ASSET_DIR = Path("assets/synthetic")


def _print_report(report: AuditReport) -> None:
    print(f"run:        {report.application_id}")
    print(f"decision:   {report.decision.value}  (engine={report.engine})")
    print(f"summary:    {report.summary}")
    print(f"cost/latency: ${report.cost_usd:.6f} / {report.latency_ms:.1f} ms")
    if report.missing_documents:
        print(f"missing:    {', '.join(report.missing_documents)}")
    print("reasons:")
    for reason in report.reasons:
        print(f"  - [{reason.severity}] {reason.code.value}: {reason.message}")
    if report.conflicts:
        print("conflicts:")
        for conflict in report.conflicts:
            values = ", ".join(f"{source}={value}" for source, value in conflict.values.items())
            print(f"  - {conflict.field_name}: {values}")
    print("fields (value | confidence | evidence):")
    for name, field in sorted(report.fields.items()):
        evidence = field.evidence[0] if field.evidence else None
        where = (
            f'{evidence.doc_id} p{evidence.page}:{evidence.block_id} "{evidence.quote}"' if evidence else "-"
        )
        print(f"  - {name} = {field.value!r} | {field.confidence:.2f} | {where}")
    failed = [rule for rule in report.rules if not rule.passed]
    if failed:
        print("rules failed:")
        for rule in failed:
            print(f"  - {rule.rule_id} [{rule.severity}] {rule.message}")
    if report.policy_hits:
        print("policy:")
        for clause in report.policy_hits:
            print(f"  - {clause.clause_id} {clause.title} (score={clause.score})")


def _cmd_synth(args: argparse.Namespace) -> int:
    cases = synth_corpus(args.out, per_variant=args.per_variant, base_seed=args.seed)
    print(f"generated {len(cases)} cases under {args.out}")
    for case in cases:
        print(f"  {case.case_id}: {case.variant} -> expect {case.expected_decision}")
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    runtime = build_runtime()
    case = build_case(case_id=f"DEMO-{args.variant}", variant=args.variant, seed=args.seed, out_dir=ASSET_DIR)
    service = AuditService(runtime)
    outcome = service.run(
        application_id=case.case_id,
        documents=case.documents,
        loan_amount=case.loan_amount,
        tenor_months=case.tenor_months,
        engine=args.engine,
    )
    if outcome.awaiting_review:
        print(f"[stage 1] {outcome.run_id} awaiting human review (interrupt reached)")
        outcome = service.review(outcome.run_id, outcome="approve", approver="cli-demo")
        print("[stage 2] review applied, resumed from checkpoint")
    assert outcome.report is not None
    _print_report(outcome.report)
    print(f"expected decision for variant '{case.variant}': {case.expected_decision}")
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    try:
        from evals.runners.run_eval import run_evaluation
    except ImportError:
        print("run this from the repository root so the `evals` package is importable", file=sys.stderr)
        return 2
    summary = run_evaluation(dataset=Path(args.dataset), engine=args.engine, limit=args.limit)
    print(summary.markdown)
    print(f"report written to {summary.report_path}")
    if args.fail_under is not None and summary.metrics["pass_all"] < args.fail_under:
        print(f"pass_all {summary.metrics['pass_all']} < {args.fail_under}", file=sys.stderr)
        return 1
    return 0


def _cmd_compare(args: argparse.Namespace) -> int:
    try:
        from evals.runners.compare_impls import compare_engines
    except ImportError:
        print("run this from the repository root so the `evals` package is importable", file=sys.stderr)
        return 2
    table = compare_engines(dataset=Path(args.dataset), limit=args.limit)
    print(table)
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run("credit_audit.api.app:app", host=args.host, port=args.port, reload=args.reload)
    return 0


def _cmd_mcp(_args: argparse.Namespace) -> int:
    from credit_audit.integrations.mcp.client import StdioMcpClient

    client = StdioMcpClient()
    try:
        print("initialize:", client.request("initialize"))
        print("tools/list:", client.request("tools/list"))
        print(
            "lookup:",
            client.request(
                "tools/call", {"name": "company_registry.lookup", "arguments": {"name": "WELAB LIMITED"}}
            ),
        )
    finally:
        client.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="credit-audit", description="CrediAudit developer CLI")
    parser.add_argument("--log-level", default="INFO")
    sub = parser.add_subparsers(dest="command", required=True)

    synth = sub.add_parser("synth", help="generate the synthetic corpus")
    synth.add_argument("--out", default=str(ASSET_DIR))
    synth.add_argument("--per-variant", type=int, default=1)
    synth.add_argument("--seed", type=int, default=7)
    synth.set_defaults(func=_cmd_synth)

    demo = sub.add_parser("demo", help="run one application end to end")
    demo.add_argument("--variant", choices=VARIANTS, default="clean")
    demo.add_argument("--seed", type=int, default=7)
    demo.add_argument("--engine", choices=["langgraph", "minimal"], default=None)
    demo.set_defaults(func=_cmd_demo)

    ev = sub.add_parser("eval", help="run an evaluation set")
    ev.add_argument("--dataset", default="evals/datasets/smoke.jsonl")
    ev.add_argument("--engine", choices=["langgraph", "minimal"], default=None)
    ev.add_argument("--limit", type=int, default=None)
    ev.add_argument("--fail-under", type=float, default=None, help="exit non-zero if pass_all is below this")
    ev.set_defaults(func=_cmd_eval)

    cmp_ = sub.add_parser("compare", help="compare engines on the same cases")
    cmp_.add_argument("--dataset", default="evals/datasets/smoke.jsonl")
    cmp_.add_argument("--limit", type=int, default=6)
    cmp_.set_defaults(func=_cmd_compare)

    serve = sub.add_parser("serve", help="run the HTTP service")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8080)
    serve.add_argument("--reload", action="store_true")
    serve.set_defaults(func=_cmd_serve)

    mcp = sub.add_parser("mcp-demo", help="exercise the stdio MCP server")
    mcp.set_defaults(func=_cmd_mcp)
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    configure_logging(args.log_level)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
