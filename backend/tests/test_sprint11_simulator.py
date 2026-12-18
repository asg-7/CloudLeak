"""Sprint 11 What-If Cost Simulator Tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.db.base import Base
from cloudleak.db.models import CloudAccount, ScenarioAssumption, Workspace
from cloudleak.db.tenant import TenantContext
from cloudleak.main import create_app
from cloudleak.pricing.catalog import ingest_pricing_fixture

ROOT = Path(__file__).resolve().parents[2]
PRICING_FIXTURE = ROOT / "fixtures" / "pricing" / "aws_reference_v1.json"


def test_scenarios_trace_to_pricing_version_handle_missing_and_avoid_savings_claims(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's11_sim.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")

    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Sim WS"))
        session.add(
            CloudAccount(
                id="acc-1",
                tenant_id="t-1",
                workspace_id="ws-1",
                provider="aws",
                account_id="123456789012",
                display_name="Prod",
                status="connected",
                source="test",
            )
        )
        session.commit()
        ingest_pricing_fixture(session, ctx, PRICING_FIXTURE)

    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}

    # 1. Instance family change (m5.large -> t3.medium)
    r_ok = client.post(
        "/api/scenarios",
        json={
            "cloud_account_id": "acc-1",
            "scenario_type": "instance_family_change",
            "pricing_region": "us-east-1",
            "operating_hours": 730,
            "current_config": {"sku": "m5.large"},
            "proposed_config": {"sku": "t3.medium"},
        },
        headers=headers,
    )
    assert r_ok.status_code == 201
    b_ok = r_ok.json()
    assert b_ok["estimate_status"] == "estimated"
    assert b_ok["assumptions"]["pricing_version"] == "2026.12.01"
    assert "data_transfer" in b_ok["assumptions"]["excluded_costs"]
    assert "guaranteed savings" not in r_ok.text.lower()
    assert "savings of" not in r_ok.text.lower()

    # Verify GET /scenarios/{id} and stored scenario_assumptions row
    r_get = client.get(f"/api/scenarios/{b_ok['id']}", headers=headers)
    assert r_get.status_code == 200
    with app.state.session_factory() as session:
        assert session.query(ScenarioAssumption).filter_by(scenario_id=b_ok["id"]).count() == 1

    # 2. Missing pricing entry returns "not available" instead of guessing
    r_miss = client.post(
        "/api/scenarios",
        json={
            "cloud_account_id": "acc-1",
            "scenario_type": "instance_family_change",
            "pricing_region": "us-east-1",
            "operating_hours": 730,
            "current_config": {"sku": "unknown.huge"},
            "proposed_config": {"sku": "t3.medium"},
        },
        headers=headers,
    )
    assert r_miss.status_code == 201
    b_miss = r_miss.json()
    assert b_miss["estimate_status"] == "not available"
    assert b_miss["current_cost_estimate"] is None
    assert "not available" in " ".join(b_miss["limitations"]).lower()

    # 3. Scheduled stop, storage capacity change, retention change, regional comparison
    for sc_payload in [
        {
            "cloud_account_id": "acc-1",
            "scenario_type": "scheduled_stop",
            "pricing_region": "us-east-1",
            "operating_hours": 220,
            "current_config": {"sku": "m5.large", "operating_hours": 730},
            "proposed_config": {},
        },
        {
            "cloud_account_id": "acc-1",
            "scenario_type": "storage_capacity_change",
            "pricing_region": "us-east-1",
            "operating_hours": 730,
            "current_config": {"sku": "ebs:gp2", "size_gb": 500},
            "proposed_config": {"sku": "ebs:gp3", "size_gb": 250},
        },
        {
            "cloud_account_id": "acc-1",
            "scenario_type": "retention_change",
            "pricing_region": "us-east-1",
            "operating_hours": 730,
            "current_config": {"sku": "ebs:snapshot", "retained_gb": 200, "retention_days": 90},
            "proposed_config": {"retention_days": 30},
        },
        {
            "cloud_account_id": "acc-1",
            "scenario_type": "regional_price_comparison",
            "pricing_region": "eu-west-1",
            "operating_hours": 730,
            "current_config": {"sku": "m5.large"},
            "proposed_config": {"region": "us-east-1"},
        },
    ]:
        r = client.post("/api/scenarios", json=sc_payload, headers=headers)
        assert r.status_code == 201
        assert r.json()["estimate_status"] == "estimated"
        assert "guaranteed savings" not in r.text.lower()
