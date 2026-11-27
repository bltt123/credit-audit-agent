"""Gate node: turn facts into one of four decisions, with reasons attached.

Order matters and is deliberate - completeness first, hard rules second, soft
signals third. A rejected application does not need to know it also had a missing
pay stub; the first blocking reason is the one that gets fixed.
"""

from __future__ import annotations

from typing import Any

from credit_audit.domain.decision import Decision, Reason, ReasonCode, RuleResult
from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.state import AuditState


def _dump(reasons: list[Reason]) -> list[dict[str, Any]]:
    return [reason.model_dump(mode="json") for reason in reasons]


def gate(ctx: RunContext, state: AuditState) -> dict[str, Any]:
    with ctx.tracer.span("node.gate") as span:
        rules = [RuleResult.model_validate(raw) for raw in state.get("rules") or []]
        reasons: list[Reason] = []
        decision: Decision

        if not state.get("irs"):
            reasons.append(
                Reason(code=ReasonCode.NO_DOCUMENTS, message="没有可解析的申请材料", severity="block")
            )
            decision = Decision.REQUEST_MORE_INFO
        elif state.get("missing_documents"):
            missing = ", ".join(state["missing_documents"])
            reasons.append(
                Reason(
                    code=ReasonCode.MISSING_DOCUMENT,
                    message=f"缺少必备材料：{missing}",
                    severity="block",
                    fields=list(state["missing_documents"]),
                )
            )
            decision = Decision.REQUEST_MORE_INFO
        elif any(not rule.passed and rule.severity == "block" for rule in rules):
            for rule in rules:
                if not rule.passed and rule.severity == "block":
                    reasons.append(
                        Reason(
                            code=ReasonCode.RULE_HARD_FAIL,
                            message=f"{rule.rule_id}: {rule.message}",
                            severity="block",
                        )
                    )
            decision = Decision.REJECT
        elif state.get("missing_fields"):
            reasons.append(
                Reason(
                    code=ReasonCode.MISSING_FIELD,
                    message=f"关键字段缺失：{', '.join(state['missing_fields'])}",
                    severity="block",
                    fields=list(state["missing_fields"]),
                )
            )
            decision = Decision.REQUEST_MORE_INFO
        else:
            soft = False
            for conflict in state.get("conflicts") or []:
                soft = True
                reasons.append(
                    Reason(
                        code=ReasonCode.FIELD_CONFLICT,
                        message=f"{conflict['field_name']} 在不同材料中不一致",
                        severity="warn",
                        fields=[conflict["field_name"]],
                    )
                )
            for name in state.get("low_confidence_fields") or []:
                soft = True
                reasons.append(
                    Reason(
                        code=ReasonCode.LOW_CONFIDENCE,
                        message=f"{name} 置信度低于阈值",
                        severity="warn",
                        fields=[name],
                    )
                )
            for rule in rules:
                if not rule.passed and rule.severity == "warn":
                    soft = True
                    reasons.append(
                        Reason(
                            code=ReasonCode.RULE_WARN,
                            message=f"{rule.rule_id}: {rule.message}",
                            severity="warn",
                        )
                    )
            decision = Decision.HUMAN_REVIEW if soft else Decision.AUTO_APPROVE
            if decision is Decision.AUTO_APPROVE:
                reasons.append(
                    Reason(
                        code=ReasonCode.ALL_CHECKS_PASSED, message="全部硬性与软性检查通过", severity="info"
                    )
                )

        span.attributes.update({"decision": decision.value, "reasons": len(reasons)})
        return {"decision": decision.value, "reasons": _dump(reasons), "review": None}
