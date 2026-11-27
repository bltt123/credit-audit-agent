"""Plan node: parse every document and decide what is missing.

Parsing is the only I/O-heavy step, so it happens once here rather than inside the
parallel extraction branches - that keeps the fan-out cheap and deterministic.

Policy: a *bad* document among good ones is a warning (and surfaces as a reason);
if nothing parses at all, the run fails loudly with the original error code.
"""

from __future__ import annotations

from typing import Any

from credit_audit.core.errors import AppError
from credit_audit.documents.router import parse_document
from credit_audit.documents.vlm import build_vlm_reader
from credit_audit.extraction.schema import REQUIRED_DOCUMENTS
from credit_audit.orchestration.context import RunContext
from credit_audit.orchestration.state import AuditState


def plan(ctx: RunContext, state: AuditState) -> dict[str, Any]:
    with ctx.tracer.span("node.plan", documents=len(state.get("documents") or [])) as span:
        vlm_reader = build_vlm_reader(ctx.settings)
        irs: dict[str, Any] = {}
        doc_types: list[str] = []
        errors: list[dict[str, Any]] = []
        first_error: AppError | None = None
        for path in state.get("documents") or []:
            try:
                ir = parse_document(path, vlm_reader=vlm_reader)
            except AppError as exc:
                errors.append({**exc.to_payload(), "path": str(path)})
                first_error = first_error or exc
                continue
            irs[ir.doc_id] = ir.model_dump(mode="json")
            doc_types.append(ir.doc_type.value)

        if not irs and first_error is not None:
            raise first_error

        missing = [doc_type.value for doc_type in REQUIRED_DOCUMENTS if doc_type.value not in doc_types]
        span.attributes.update({"parsed": len(irs), "missing": missing, "errors": len(errors)})
        return {"irs": irs, "doc_types": doc_types, "missing_documents": missing, "errors": errors}
