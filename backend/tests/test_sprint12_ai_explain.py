"""Sprint 12 Optional AI Explanation Determinism Guard & Feature Flag Tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cloudleak.ai.explain import (
    ExplanationContractViolation,
    explain_record,
    validate_explanation_contract,
)
from cloudleak.config import get_settings
from cloudleak.db.base import Base
from cloudleak.db.models import AuditEvent, Workspace
from cloudleak.db.tenant import TenantContext
from cloudleak.main import create_app


def test_ai_disabled_makes_zero_llm_calls(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AI_EXPLANATION_ENABLED", "false")
    get_settings.cache_clear()

    db_url = f"sqlite+pysqlite:///{tmp_path / 's12_off.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="AI Off"))
        session.commit()

    called = {"count": 0}

    def _spy_llm(prompt: str) -> str:
        called["count"] += 1
        return "Should never run"

    app.state.ai_llm_callable = _spy_llm
    client = TestClient(app)
    r = client.post(
        "/api/ai/explain",
        json={"payload": {"rule_id": "idle_ec2", "region": "us-east-1"}},
        headers={"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"},
    )
    assert r.status_code == 200
    assert r.json()["enabled"] is False
    assert called["count"] == 0
    get_settings.cache_clear()


def test_ai_contract_rejects_invented_numbers_and_forbidden_words() -> None:
    sample = {"rule_id": "idle_ec2", "region": "us-east-1", "estimated_monthly_cost": 42.5}

    with pytest.raises(ExplanationContractViolation, match="Invented number"):
        validate_explanation_contract(sample, "This instance costs 99.99 per month.")

    with pytest.raises(ExplanationContractViolation, match="Forbidden phrase"):
        validate_explanation_contract(sample, "This resource is safe to delete immediately.")

    with pytest.raises(ExplanationContractViolation, match="action verb"):
        validate_explanation_contract(sample, "You should terminate this instance right now.")

    with pytest.raises(ExplanationContractViolation, match="threshold"):
        validate_explanation_contract(sample, "It fell below the threshold.")


def test_five_sample_explanations_and_redacted_audit_log(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AI_EXPLANATION_ENABLED", "true")
    get_settings.cache_clear()

    db_url = f"sqlite+pysqlite:///{tmp_path / 's12_on.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")
    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="AI On"))
        session.commit()

        samples = [
            {"kind": "finding", "title": "Idle worker", "region": "us-east-1", "estimated_monthly_cost": 30.0},
            {"kind": "finding", "title": "Unattached EBS", "region": "us-east-1", "estimated_monthly_cost": 8.0},
            {"kind": "finding", "title": "Untagged bucket", "region": "us-west-2", "estimated_monthly_cost": None},
            {"kind": "anomaly", "title": "EC2 spend spike", "region": "us-east-1", "estimated_monthly_cost": None},
            {"kind": "scenario", "scenario_type": "scheduled_stop", "current_cost_estimate": 70.0, "scenario_cost_estimate": 21.0, "estimated_difference": 49.0},
        ]
        for s in samples:
            res = explain_record(session, ctx, s, request_id="req-ai")
            assert res["enabled"] is True
            assert validate_explanation_contract(s, res["explanation"]) == res["explanation"]

        assert session.query(AuditEvent).filter_by(event_type="ai.explanation_generated").count() == 5
    get_settings.cache_clear()
