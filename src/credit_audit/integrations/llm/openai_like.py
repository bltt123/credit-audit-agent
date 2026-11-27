"""OpenAI-compatible chat completions adapter (OpenAI, DeepSeek, Qwen, GLM...)."""

from __future__ import annotations

import json
import time
from typing import Any

import httpx

from credit_audit.core.errors import AppError, ErrorCode
from credit_audit.core.logging import get_logger
from credit_audit.domain.llm import FieldRequest, LLMResponse, TextRequest, Usage

log = get_logger(__name__)

_JSON_INSTRUCTION = (
    "Reply with a single JSON object and nothing else. Shape: "
    '{"fields": {"<field_name>": {"value": <string|number|null>, "quote": "<verbatim text from the document>", '
    '"confidence": <0..1>}}}. The quote must be copied verbatim from the document blocks.'
)


class OpenAICompatibleLLM:
    name = "openai"

    def __init__(self, *, model: str, api_key: str, base_url: str, timeout: float = 60.0) -> None:
        self._model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def _post(self, payload: dict[str, Any]) -> tuple[dict[str, Any], float]:
        if not self._api_key:
            raise AppError(ErrorCode.LLM_UNAVAILABLE, "missing CA_LLM_API_KEY for the openai provider")
        started = time.perf_counter()
        try:
            response = httpx.post(
                f"{self._base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json=payload,
                timeout=self._timeout,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise AppError(
                ErrorCode.LLM_TIMEOUT, "provider timed out", details={"model": self._model}
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise AppError(
                ErrorCode.LLM_UNAVAILABLE,
                "provider returned an error",
                details={"status": exc.response.status_code, "body": exc.response.text[:400]},
            ) from exc
        return response.json(), (time.perf_counter() - started) * 1000

    @staticmethod
    def _usage(body: dict[str, Any], model: str) -> Usage:
        usage = body.get("usage") or {}
        return Usage(
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
            model=model,
        )

    def structured(self, request: FieldRequest) -> LLMResponse:
        user = (
            f"document_type: {request.doc_type}\n"
            f"fields: {', '.join(request.field_names)}\n"
            f"anchors: {json.dumps(request.hints, ensure_ascii=False)}\n\n"
            f"{request.context}"
        )
        body, latency = self._post(
            {
                "model": self._model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": f"{request.instructions}\n\n{_JSON_INSTRUCTION}"},
                    {"role": "user", "content": user},
                ],
            }
        )
        try:
            content = body["choices"][0]["message"]["content"]
            payload = json.loads(content)
        except (KeyError, IndexError, json.JSONDecodeError) as exc:
            raise AppError(
                ErrorCode.LLM_BAD_OUTPUT,
                "provider did not return parseable JSON",
                details={"error": str(exc)},
            ) from exc
        return LLMResponse(payload=payload, usage=self._usage(body, self._model), latency_ms=latency)

    def text(self, request: TextRequest) -> LLMResponse:
        body, latency = self._post(
            {
                "model": self._model,
                "temperature": request.temperature,
                "max_tokens": request.max_tokens,
                "messages": [
                    {"role": "system", "content": request.system},
                    {"role": "user", "content": request.user},
                ],
            }
        )
        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise AppError(
                ErrorCode.LLM_BAD_OUTPUT, "provider response missing content", details={"error": str(exc)}
            ) from exc
        return LLMResponse(text=content, usage=self._usage(body, self._model), latency_ms=latency)
