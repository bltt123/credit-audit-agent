from __future__ import annotations

from pathlib import Path

import pytest

from credit_audit.core.config import Settings
from credit_audit.core.lifecycle import Runtime, build_runtime
from credit_audit.testing.synth import Case, build_case


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        env="test",
        engine="minimal",
        llm_provider="mock",
        judge_provider="mock",
        database_url=f"sqlite+pysqlite:///{tmp_path / 'test.db'}",
        artifacts_dir=tmp_path / "artifacts",
    )


@pytest.fixture
def runtime(settings: Settings) -> Runtime:
    return build_runtime(settings)


@pytest.fixture
def clean_case(tmp_path: Path) -> Case:
    return build_case(case_id="TEST-CLEAN", variant="clean", seed=7, out_dir=tmp_path / "corpus")


@pytest.fixture
def conflict_case(tmp_path: Path) -> Case:
    return build_case(case_id="TEST-CONFLICT", variant="income_conflict", seed=7, out_dir=tmp_path / "corpus")
