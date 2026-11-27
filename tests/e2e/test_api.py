from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from credit_audit.api import deps
from credit_audit.api.app import create_app
from credit_audit.core.config import get_settings
from credit_audit.testing.synth import build_case


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("CA_DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'api.db'}")
    monkeypatch.setenv("CA_ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    monkeypatch.setenv("CA_ENGINE", "minimal")
    monkeypatch.setenv("CA_LLM_PROVIDER", "mock")
    get_settings.cache_clear()
    deps.reset_services()
    return TestClient(create_app())


def test_health(client: TestClient) -> None:
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["engine"] in {"minimal", "langgraph"}


def test_audit_run_returns_evidence(client: TestClient, tmp_path: Path) -> None:
    case = build_case(case_id="API-0001", variant="clean", seed=7, out_dir=tmp_path / "corpus")
    response = client.post(
        "/v1/audit/run",
        json={
            "application_id": case.case_id,
            "documents": case.documents,
            "loan_amount": case.loan_amount,
            "tenor_months": case.tenor_months,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["report"]["decision"] == "auto_approve"
    field = body["report"]["fields"]["monthly_income"]
    assert field["evidence"], "API must expose evidence for every accepted field"


def test_unsupported_document_maps_to_415(client: TestClient) -> None:
    response = client.post("/v1/audit/run", json={"application_id": "API-0002", "documents": ["nope.docx"]})
    assert response.status_code == 422
    assert response.json()["code"] == "parse_failed"


def test_policy_search(client: TestClient) -> None:
    response = client.get("/v1/policies/search", params={"q": "PLS 等级", "k": 2})
    assert response.status_code == 200
    assert response.json()["hits"][0]["clause_id"] == "P-002"
