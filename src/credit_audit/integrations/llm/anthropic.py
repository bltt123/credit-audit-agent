"""Anthropic Messages API adapter.

Kept as a second adapter on purpose: the eval judge is expected to run on a
different model family than the audit path (see evals/verifiers/llm_judge.py).
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.domain.llm import FieldRequest, LLMResponse, TextRequest, Usage

_FENCE = re.compile(r"^```(?:json)?|```$", re.MULTILINE)

_JSON_INSTRUCTION = (
    "Return only a JSON object: "
    '{"fields": {"<field_name>": {"value": <string|number|null>, "quote": "<verbatim>", "confidence": <0..1>}}}.'
)


class AnthropicLLM:
    name = "anthropic"

    def __init__(self, *, model: str, api_key: str, base_url: str, timeout: float = 60.0) -> None:
        self._model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def _post(self, system: str, user: str, max_tokens: int, temperature: float) -> tuple[str, Usage, float]:
        if not self._api_key:
            raise AppError(
                ErrorCode.LLM_UNAVAILABLE,
                "missing CA_JUDGE_API_KEY / CA_LLM_API_KEY for the anthropic provider",
            )
        started = time.perf_counter()
        try:
            response = httpx.post(
                f"{self._base_url}/v1/messages",
                headers={
                    "x-api-key": self._api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": self._model,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "system": system,
                    "messages": [{"role": "user", "content": user}],
                },
                timeout=self._timeout,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AppError(
                ErrorCode.LLM_TIMEOUT, "anthropic timed out", details={"model": self._model}
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise AppError(
                ErrorCode.LLM_UNAVAILABLE,
                "anthropic returned an error",
                details={"status": exc.response.status_code, "body": exc.response.text[:400]},
            ) from exc

        body: dict[str, Any] = response.json()
        usage_raw = body.get("usage") or {}
        usage = Usage(
            input_tokens=int(usage_raw.get("input_tokens") or 0),
            output_tokens=int(usage_raw.get("output_tokens") or 0),
            model=self._model,
        )
        try:
            text = body["content"][0]["text"]
        except (KeyError, IndexError) as exc:
            raise AppError(ErrorCode.LLM_BAD_OUTPUT, "anthropic response missing content") from exc
        return text, usage, (time.perf_counter() - started) * 1000

    def structured(self, request: FieldRequest) -> LLMResponse:
        user = (
            f"document_type: {request.doc_type}\n"
            f"fields: {', '.join(request.field_names)}\n"
            f"anchors: {json.dumps(request.hints, ensure_ascii=False)}\n\n"
            f"{request.context}"
        )
        text, usage, latency = self._post(
            f"{request.instructions}\n\n{_JSON_INSTRUCTION}", user, max_tokens=1200, temperature=0.0
        )
        try:
            payload = json.loads(_FENCE.sub("", text).strip())
        except json.JSONDecodeError as exc:
            raise AppError(
                ErrorCode.LLM_BAD_OUTPUT, "judge/model returned non-JSON", details={"error": str(exc)}
            ) from exc
        return LLMResponse(payload=payload, usage=usage, latency_ms=latency)

    def text(self, request: TextRequest) -> LLMResponse:
        text, usage, latency = self._post(
            request.system, request.user, request.max_tokens, request.temperature
        )
        return LLMResponse(text=text, usage=usage, latency_ms=latency)
