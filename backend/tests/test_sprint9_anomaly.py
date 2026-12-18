"""Sprint 9 Statistical Cost Anomaly Detection Tests."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.anomaly.detector import evaluate_series_anomalies
from cloudleak.config import get_settings
from cloudleak.db.base import Base
from cloudleak.db.models import BillingImport, CloudAccount, CostRecord, FindingEvidence, Workspace
from cloudleak.main import create_app


def test_28_day_series_with_40_pct_spike_and_incomplete_suppression() -> None:
    start = date(2026, 11, 1)
    series: dict[date, float] = {}
    for i in range(29):
        series[start + timedelta(days=i)] = 100.0
    # Inject a 40% spike on day 28 (complete day) and a huge spike on accruing day 29
    series[start + timedelta(days=28)] = 140.0
    accruing = start + timedelta(days=29)
    series[accruing] = 250.0

    evals = evaluate_series_anomalies(
        series,
        service="Amazon EC2",
        region="us-east-1",
        accruing_date=accruing,
    )
    anomalies = [e for e in evals if e.is_anomaly]
    partials = [e for e in evals if e.data_completeness == "partial"]
    assert len(anomalies) == 1
    assert anomalies[0].period_start == start + timedelta(days=28)
    assert anomalies[0].deviation_pct == 40.0
    assert len(partials) == 1
    assert partials[0].is_anomaly is False


def test_insufficient_history_emits_marker_and_no_anomaly() -> None:
    start = date(2026, 12, 1)
    series = {start + timedelta(days=i): 100.0 for i in range(15)}
    series[start + timedelta(days=14)] = 300.0
    evals = evaluate_series_anomalies(series, service="Amazon RDS", region="us-east-1")
    assert all(not e.is_anomaly for e in evals)
    assert any(e.data_completeness == "insufficient_history" for e in evals)


def test_env_driven_thresholds_and_api_persists_finding(tmp_path: Path, monkeypatch) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's9_anom.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    base_dt = datetime(2026, 11, 1, tzinfo=timezone.utc)

    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Anom"))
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
        session.add(
            BillingImport(
                id="imp-1",
                tenant_id="t-1",
                workspace_id="ws-1",
                cloud_account_id="acc-1",
                region="global",
                billing_period_start=base_dt,
                billing_period_end=base_dt + timedelta(days=30),
                source="ce:GetCostAndUsage",
                raw_reference="test",
                status="completed",
                imported_at=base_dt + timedelta(days=30),
                collected_at=base_dt + timedelta(days=30),
            )
        )
        for day in range(29):
            amt = 140.0 if day == 28 else 100.0
            d_start = base_dt + timedelta(days=day)
            session.add(
                CostRecord(
                    id=str(uuid.uuid4()),
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    billing_import_id="imp-1",
                    billing_period_start=d_start,
                    billing_period_end=d_start + timedelta(days=1),
                    service="Amazon EC2",
                    region="us-east-1",
                    usage_type="BoxUsage",
                    linked_account="123456789012",
                    amount=amt,
                    currency="USD",
                    cost_basis="unblended",
                    tags={},
                    allocation_quality="attributed",
                    superseded_by=None,
                    imported_at=base_dt,
                    collected_at=base_dt,
                    source="ce:GetCostAndUsage",
                )
            )
        session.commit()

    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}

    # Default threshold 25% -> detects the 40% spike (account + service = 2 findings)
    r1 = client.get("/api/accounts/acc-1/anomalies", headers=headers)
    assert r1.status_code == 200
    assert r1.json()["anomaly_count"] == 2

    with app.state.session_factory() as session:
        assert session.query(FindingEvidence).count() >= 2

    # Raise env threshold to 50% -> 40% spike no longer triggers
    monkeypatch.setenv("ANOMALY_PCT_THRESHOLD", "50.0")
    get_settings.cache_clear()
    r2 = client.get("/api/accounts/acc-1/anomalies", headers=headers)
    assert r2.json()["anomaly_count"] == 0
    get_settings.cache_clear()
