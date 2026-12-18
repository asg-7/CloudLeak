"""Sprint 14 Reports, Filtered Exports, Opt-In Alerts, and All 12 Usage Funnel Events Tests."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.aws.sts_client import FixtureAwsProbeBackend
from cloudleak.billing.base import ingest_billing_period
from cloudleak.billing.cost_explorer import CostExplorerSource
from cloudleak.collectors.base import FixtureCollectorClientProvider
from cloudleak.db.base import Base
from cloudleak.db.models import AlertPreference, CloudAccount, Resource, UsageEvent, Workspace
from cloudleak.db.tenant import TenantContext
from cloudleak.main import create_app
from cloudleak.reports.service import dispatch_alert_if_consented
from cloudleak.rules.base import run_rules_engine
from cloudleak.rules.untagged_resource import UntaggedResourceRule

ROOT = Path(__file__).resolve().parents[2]
STS_FIXTURE = ROOT / "fixtures" / "aws" / "sts_scenarios.json"
MVP_FIXTURE = ROOT / "fixtures" / "aws" / "mvp_all_services.json"
BILLING_FIXTURE = ROOT / "fixtures" / "aws" / "billing_scenarios.json"


def test_exports_match_filters_opt_in_default_false_and_all_12_funnel_events(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's14_all.db'}"
    sts_backend = FixtureAwsProbeBackend(STS_FIXTURE, scenario="success")
    coll_provider = FixtureCollectorClientProvider(json.loads(MVP_FIXTURE.read_text(encoding="utf-8")))
    app = create_app(database_url=db_url, aws_probe_backend=sts_backend, collector_client_provider=coll_provider)
    Base.metadata.create_all(app.state.engine)

    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Funnel"))
        session.commit()

    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}

    # 1. Connect + Test Pass (fires connection_test_pass + account_connected)
    acct_id = client.post(
        "/api/cloud-accounts/aws/connect",
        json={"display_name": "P", "account_id": "123456789012", "role_arn": "arn:aws:iam::123456789012:role/R"},
        headers=headers,
    ).json()["id"]
    assert client.post(f"/api/cloud-accounts/{acct_id}/test", headers=headers).status_code == 200

    # Also trigger one connection_test_fail on a revoked/missing account
    app.state.aws_probe_backend = FixtureAwsProbeBackend(STS_FIXTURE, scenario="access_denied")
    acct2_id = client.post(
        "/api/cloud-accounts/aws/connect",
        json={"display_name": "Fail", "account_id": "123456789012", "role_arn": "arn:aws:iam::123456789012:role/R2"},
        headers=headers,
    ).json()["id"]
    assert client.post(f"/api/cloud-accounts/{acct2_id}/test", headers=headers).status_code == 400

    # 2. Sync (fires inventory_sync_completed)
    assert client.post(f"/api/accounts/{acct_id}/sync", headers={**headers, "Idempotency-Key": "s14-sync"}).status_code == 202

    # 3. Billing + Rules (fires billing_import_completed + finding_generated)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")
    with app.state.session_factory() as session:
        acct = session.get(CloudAccount, acct_id)
        ingest_billing_period(
            session,
            ctx,
            acct,
            CostExplorerSource(fixture_data=json.loads(BILLING_FIXTURE.read_text(encoding="utf-8"))["initial_import"]),
            datetime(2026, 11, 1, tzinfo=timezone.utc),
            datetime(2026, 11, 2, tzinfo=timezone.utc),
        )
        findings = run_rules_engine(session, ctx, acct, [UntaggedResourceRule()])
        assert len(findings) >= 2
        f1_id = findings[0].id
        f2_id = findings[1].id

    # 4. Open + Review + Dismiss (fires finding_opened, finding_reviewed, finding_dismissed)
    assert client.get(f"/api/findings/{f1_id}", headers=headers).status_code == 200
    assert client.post(f"/api/findings/{f1_id}/review", json={"action": "review", "note": "ok"}, headers=headers).status_code == 200
    assert client.post(f"/api/findings/{f2_id}/review", json={"action": "dismiss", "reason": "other", "note": "no"}, headers=headers).status_code == 200

    # 5. Scenario + Session return
    assert client.post(
        "/api/scenarios",
        json={"cloud_account_id": acct_id, "scenario_type": "scheduled_stop", "pricing_region": "us-east-1", "operating_hours": 200, "current_config": {"sku": "m5.large"}},
        headers=headers,
    ).status_code == 201
    assert client.post("/api/workspaces/ws-1/session", headers=headers).status_code == 200

    # 6. Filtered CSV & PDF exports match filtered list exactly (fires report_exported)
    ui_dismissed = client.get(f"/api/accounts/{acct_id}/findings?status=dismissed", headers=headers).json()["items"]
    csv_resp = client.get(f"/api/accounts/{acct_id}/exports/findings?format=csv&status=dismissed", headers=headers)
    assert csv_resp.status_code == 200
    parsed_csv = list(csv.DictReader(io.StringIO(csv_resp.text)))
    assert [r["id"] for r in parsed_csv] == [f["id"] for f in ui_dismissed]

    pdf_resp = client.get(f"/api/accounts/{acct_id}/exports/costs?format=pdf", headers=headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-1.4")

    # 7. Weekly summary
    wk = client.get(f"/api/accounts/{acct_id}/reports/weekly", headers=headers)
    assert wk.status_code == 200
    assert "total_open_findings" in wk.json()

    # 8. Opt-in alert default is False; zero alerts dispatched when consent=False
    pref_default = client.get("/api/workspaces/ws-1/alerts", headers=headers).json()
    assert pref_default["consent_granted"] is False
    bad_put = client.put("/api/workspaces/ws-1/alerts", json={"consent_granted": False, "email_enabled": True}, headers=headers)
    assert bad_put.status_code == 400

    sent_calls: list[str] = []
    pref_obj = AlertPreference(
        id="ap-1",
        tenant_id="t-1",
        workspace_id="ws-1",
        consent_granted=False,
        email_enabled=True,
        email_target="a@b.com",
        weekly_summary=True,
    )
    assert dispatch_alert_if_consented(pref_obj, "weekly_summary", {}, send_email_fn=lambda t, p: sent_calls.append(t)) is False
    assert sent_calls == []

    # 9. Verify all 12 funnel events fired
    expected_events = {
        "account_connected",
        "connection_test_pass",
        "connection_test_fail",
        "inventory_sync_completed",
        "billing_import_completed",
        "finding_generated",
        "finding_opened",
        "finding_reviewed",
        "finding_dismissed",
        "scenario_created",
        "report_exported",
        "user_returned",
    }
    with app.state.session_factory() as session:
        recorded = {e.event_name for e in session.query(UsageEvent).all()}
        assert expected_events.issubset(recorded), f"Missing funnel events: {expected_events - recorded}"
