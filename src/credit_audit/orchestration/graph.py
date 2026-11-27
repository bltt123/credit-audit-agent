"""LangGraph wiring (the production control flow).

Two fan-outs, and the reason there are two is the interesting part: document
extraction is genuinely independent (ADR-001 uses `Send` here), while rules and
policy retrieval both depend on *merged* values. Forcing all three into one
parallel wave would only add a synchronisation point that buys nothing.

    START -> plan -> [Send x N: financial_extract] -> merge
          -> (risk_rules || policy_rag) -> gate
          -> (human_review ->)? report -> END
"""

from __future__ import annotations

from functools import partial
from typing import Any

from credit_audit.orchestration import constants as C
from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.nodes.financial_extract import financial_extract
from credit_audit.orchestration.nodes.gate import gate
from credit_audit.orchestration.nodes.human_review import human_review
from credit_audit.orchestration.nodes.merge import merge
from credit_audit.orchestration.nodes.plan import plan
from credit_audit.orchestration.nodes.policy_rag import policy_rag
from credit_audit.orchestration.nodes.report import report
from credit_audit.orchestration.nodes.risk_rules import risk_rules
from credit_audit.orchestration.state import AuditState


def _fan_out_documents(state: AuditState) -> Any:
    from langgraph.types import Send

    doc_ids = list((state.get("irs") or {}).keys())
    if not doc_ids:
        return C.MERGE
    shared = {
        "run_id": state.get("run_id"),
        "trace_id": state.get("trace_id"),
        "application_id": state.get("application_id"),
        "irs": state.get("irs") or {},
    }
    return [Send(C.FINANCIAL_EXTRACT, {**shared, "doc_id": doc_id}) for doc_id in doc_ids]


def _after_gate(state: AuditState) -> str:
    return C.HUMAN_REVIEW if state.get("decision") == "human_review" else C.REPORT


def build_graph(ctx: RunContext, checkpointer: object | None = None) -> Any:
    from langgraph.graph import END, START, StateGraph

    graph = StateGraph(AuditState)
    graph.add_node(C.PLAN, partial(plan, ctx))
    graph.add_node(C.FINANCIAL_EXTRACT, partial(financial_extract, ctx))
    graph.add_node(C.MERGE, partial(merge, ctx))
    graph.add_node(C.RISK_RULES, partial(risk_rules, ctx))
    graph.add_node(C.POLICY_RAG, partial(policy_rag, ctx))
    graph.add_node(C.GATE, partial(gate, ctx))
    graph.add_node(C.HUMAN_REVIEW, partial(human_review, ctx))
    graph.add_node(C.REPORT, partial(report, ctx))

    graph.add_edge(START, C.PLAN)
    graph.add_conditional_edges(C.PLAN, _fan_out_documents, [C.FINANCIAL_EXTRACT, C.MERGE])
    graph.add_edge(C.FINANCIAL_EXTRACT, C.MERGE)

    # Static parallel edges: both dependencies of `gate` start after merge and
    # LangGraph waits for both before running it.
    graph.add_edge(C.MERGE, C.RISK_RULES)
    graph.add_edge(C.MERGE, C.POLICY_RAG)
    graph.add_edge(C.RISK_RULES, C.GATE)
    graph.add_edge(C.POLICY_RAG, C.GATE)

    graph.add_conditional_edges(C.GATE, _after_gate, [C.HUMAN_REVIEW, C.REPORT])
    graph.add_edge(C.HUMAN_REVIEW, C.REPORT)
    graph.add_edge(C.REPORT, END)

    return graph.compile(checkpointer=checkpointer)


def run_graph(
    ctx: RunContext, state: AuditState, checkpointer: object | None = None
) -> tuple[AuditState, bool]:
    """Invoke the graph. Returns (state, interrupted)."""
    compiled = build_graph(ctx, checkpointer)
    config = {"configurable": {"thread_id": state["run_id"]}, "recursion_limit": 40}
    result = compiled.invoke(state, config=config)
    interrupted = any(key == "__interrupt__" for key in result)
    if interrupted:
        result = {**result, "decision": "human_review"}
    return result, interrupted


def resume_graph(
    ctx: RunContext, run_id: str, review: dict[str, Any], checkpointer: object | None = None
) -> tuple[AuditState, bool]:
    from langgraph.types import Command

    compiled = build_graph(ctx, checkpointer)
    config = {"configurable": {"thread_id": run_id}, "recursion_limit": 40}
    result = compiled.invoke(Command(resume=review), config=config)
    interrupted = any(key == "__interrupt__" for key in result)
    return result, interrupted
