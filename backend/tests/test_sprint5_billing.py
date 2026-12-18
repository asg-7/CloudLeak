"""Sprint 5 Billing Ingestion, Reconciliation, Late-Correction Supersede, and Unallocated Spend Tests."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cloudleak.billing.base import ingest_billing_period
from cloudleak.billing.cost_explorer import CostExplorerSource
from cloudleak.db.base import Base
from cloudleak.db.models import CloudAccount, CostRecord, Workspace
from cloudleak.main import create_app
from cloudleak.db.tenant import TenantContext

ROOT = Path(__file__).resolve().parents[2]
BILLING_FIXTURE = ROOT / "fixtures" / "aws" / "billing_scenarios.json"


def _setup_app(tmp_path: Path):
    db_url = f"sqlite+pysqlite:///{tmp_path / 's5_billing.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Billing WS"))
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
    return app, TenantContext(tenant_id="t-1", workspace_id="ws-1")


def test_billing_reconciliation_3x_reimport_late_correction_and_unallocated(tmp_path: Path) -> None:
    app, ctx = _setup_app(tmp_path)
    fixtures = json.loads(BILLING_FIXTURE.read_text(encoding="utf-8"))
    p_start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    p_end = datetime(2026, 11, 2, tzinfo=timezone.utc)

    with app.state.session_factory() as session:
        acct = session.get(CloudAccount, "acc-1")
        src_init = CostExplorerSource(fixture_data=fixtures["initial_import"])
        ingest_billing_period(session, ctx, acct, src_init, p_start, p_end)
        # Re-import 2nd and 3rd time identically -> zero double-counting
        ingest_billing_period(session, ctx, acct, src_init, p_start, p_end)
        ingest_billing_period(session, ctx, acct, src_init, p_start, p_end)

        active_rows = session.query(CostRecord).filter(CostRecord.superseded_by.is_(None)).all()
        assert len(active_rows) == 2

    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}
    r1 = client.get("/api/accounts/acc-1/costs", headers=headers)
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["total"] == pytest.approx(30.0)
    assert b1["unallocated_amount"] == pytest.approx(5.5)
    assert b1["cost_basis"] == "unblended"
    assert b1["last_successful_billing_sync"] is not None
    assert b1["month_over_month"]["status"] == "insufficient_history"

    # Late correction changes EC2 24.50 -> 26.00; old row superseded, history preserved
    with app.state.session_factory() as session:
        acct = session.get(CloudAccount, "acc-1")
        src_corr = CostExplorerSource(fixture_data=fixtures["late_correction"])
        ingest_billing_period(session, ctx, acct, src_corr, p_start, p_end)

        all_rows = session.query(CostRecord).all()
        superseded = [r for r in all_rows if r.superseded_by is not None]
        active = [r for r in all_rows if r.superseded_by is None]
        assert len(superseded) == 1
        assert superseded[0].amount == pytest.approx(24.50)
        assert len(active) == 2

    r2 = client.get("/api/accounts/acc-1/costs", headers=headers)
    b2 = r2.json()
    assert b2["total"] == pytest.approx(31.5)
    assert b2["unallocated_amount"] == pytest.approx(5.5)


def test_mixed_currency_rejected(tmp_path: Path) -> None:
    app, ctx = _setup_app(tmp_path)
    bad_fixture = {
        "ResultsByTime": [
            {
                "TimePeriod": {"Start": "2026-11-01", "End": "2026-11-02"},
                "Groups": [
                    {"Keys": ["S1", "us-east-1"], "Meta": {}, "Metrics": {"UnblendedCost": {"Amount": "10", "Unit": "USD"}}},
                    {"Keys": ["S2", "eu-west-1"], "Meta": {}, "Metrics": {"UnblendedCost": {"Amount": "10", "Unit": "EUR"}}},
                ],
            }
        ]
    }
    with app.state.session_factory() as session:
        acct = session.get(CloudAccount, "acc-1")
        with pytest.raises(ValueError, match="Mixed currencies"):
            ingest_billing_period(
                session,
                ctx,
                acct,
                CostExplorerSource(fixture_data=bad_fixture),
                datetime(2026, 11, 1, tzinfo=timezone.utc),
                datetime(2026, 11, 2, tzinfo=timezone.utc),
            )
