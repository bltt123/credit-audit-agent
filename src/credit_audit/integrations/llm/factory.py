"""Provider selection.

One factory, two clients (audit path and judge), so no call site ever branches on
`provider == "..."`. Adding a provider is one branch here and one adapter file.
"""

from __future__ import annotations

from credit_audit.core.config import Settings
from credit_audit.domain.llm import LLMClient
from credit_audit.integrations.llm.anthropic import AnthropicLLM
from credit_audit.integrations.llm.mock import MockLLM
from credit_audit.integrations.llm.openai_like import OpenAICompatibleLLM


def _build(provider: str, *, model: str, api_key: str, base_url: str, timeout: float) -> LLMClient:
    if provider == "mock":
        return MockLLM()
    if provider == "openai":
        return OpenAICompatibleLLM(model=model, api_key=api_key, base_url=base_url, timeout=timeout)
    if provider == "anthropic":
        return AnthropicLLM(model=model, api_key=api_key, base_url=base_url, timeout=timeout)
    raise ValueError(f"unsupported provider: {provider}")


def build_llm(settings: Settings) -> LLMClient:
    return _build(
        settings.llm_provider,
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        timeout=settings.request_timeout_s,
    )


def build_judge(settings: Settings) -> LLMClient:
    return _build(
        settings.judge_provider,
        model=settings.judge_model,
        api_key=settings.judge_api_key,
        base_url=settings.judge_base_url,
        timeout=settings.request_timeout_s,
    )
