"""LLM adapters. Each one implements the `domain.llm.LLMClient` protocol."""

from credit_audit.integrations.llm.factory import build_judge, build_llm

__all__ = ["build_judge", "build_llm"]
