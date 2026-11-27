"""Runtime configuration. Single source of truth for every switch in the system.

Adding a behaviour flag here (instead of threading booleans through call sites)
is what makes ablation runs cheap: `CA_...=0/1` is enough to disable a feature.
"""

from __future__ import annotations

import importlib.util
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

EngineName = Literal["auto", "langgraph", "minimal"]
ProviderName = Literal["mock", "openai", "anthropic"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CA_", env_file=".env", extra="ignore")

    env: str = "local"
    engine: EngineName = "auto"
    database_url: str = "sqlite+pysqlite:///./artifacts/credit_audit.db"

    llm_provider: ProviderName = "mock"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"

    judge_provider: ProviderName = "mock"
    judge_model: str = "claude-sonnet-4-5"
    judge_api_key: str = ""
    judge_base_url: str = "https://api.anthropic.com"

    confidence_threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    max_llm_retries: int = Field(default=2, ge=0, le=5)
    request_timeout_s: float = 60.0

    artifacts_dir: Path = Path("artifacts")

    # Feature switches kept first-class so a single run can be ablated.
    enable_policy_rag: bool = True
    enable_conflict_check: bool = True
    enable_evidence_veto: bool = True

    # Policy retrieval embeddings. Off by default: the lexical index is
    # deterministic and offline. Opt in ("hashing" = offline placeholder,
    # "openai" = any OpenAI-compatible /embeddings endpoint) for semantic recall.
    embedding_provider: Literal["off", "hashing", "openai"] = "off"
    embedding_model: str = "text-embedding-3-small"
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_dim: int = Field(default=256, ge=8, le=4096)
    embedding_alpha: float = Field(default=0.5, ge=0.0, le=1.0)

    # Optional VLM-as-IR upstream for scans/screenshots. ADR-004: emit text+bbox,
    # never "image -> JSON" directly. Off by default; the image path stays OCR.
    vlm_provider: Literal["off", "sidecar", "openai"] = "off"
    vlm_model: str = "gpt-4o-mini"
    vlm_api_key: str = ""
    vlm_base_url: str = "https://api.openai.com/v1"

    def resolve_engine(self) -> Literal["langgraph", "minimal"]:
        if self.engine != "auto":
            return self.engine
        return "langgraph" if has_langgraph() else "minimal"

    def ensure_dirs(self) -> None:
        (self.artifacts_dir / "traces").mkdir(parents=True, exist_ok=True)


def has_langgraph() -> bool:
    return importlib.util.find_spec("langgraph.graph") is not None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
