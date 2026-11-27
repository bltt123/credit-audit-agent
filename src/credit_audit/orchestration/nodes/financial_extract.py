"""Per-document extraction branch (fan-out target).

One invocation per document. Scale-out here is real parallelism: documents have no
ordering dependency, so `Send`/threads can run them concurrently. Anything that
needs merged values is deliberately *not* in this branch.
"""

from __future__ import annotations

from typing import Any

from credit_audit.core.errors import AppError
from credit_audit.domain.document import DocumentIR
from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.state import AuditState


def financial_extract(ctx: RunContext, state: AuditState) -> dict[str, Any]:
    doc_id = state.get("doc_id") or ""
    raw_ir = (state.get("irs") or {}).get(doc_id)
    if not doc_id or raw_ir is None:
        return {"errors": [{"code": "invalid_state", "message": f"missing IR for doc {doc_id!r}"}]}

    ir = DocumentIR.model_validate(raw_ir)
    with ctx.tracer.span("node.financial_extract", doc_id=doc_id, doc_type=ir.doc_type.value) as span:
        try:
            result = ctx.extractor.extract(ir)
        except AppError as exc:
            span.error = exc.code.value
            return {"errors": [{**exc.to_payload(), "doc_id": doc_id}]}
        span.attributes.update({"fields": len(result.fields), "warnings": len(result.warnings)})
        return {"extractions": {doc_id: result.model_dump(mode="json")}}
