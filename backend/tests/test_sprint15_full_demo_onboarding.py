"""Sprint 15 Full Demo Workspace, Zero-AWS Guard, and Demo Connection Rejection Tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.cli.seed_demo import seed_demo_workspace
from cloudleak.db.base import Base
from cloudleak.db.models import CloudAccount, CostRecord, Finding, MetricSample, Resource, Scenario
from cloudleak.main import create_app


def test_full_demo_seed_40_plus_resources_all_5_rules_anomaly_and_no_aws_connect(
    tmp_path: Path, monkeypatch
) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's15_full.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)

    def _forbid_aws(*args, **kwargs):
        raise AssertionError("AWS SDK must never be called in full demo mode")

    import boto3
    monkeypatch.setattr(boto3, "client", _forbid_aws)
    monkeypatch.setattr(boto3, "Session", _forbid_aws)

    with app.state.session_factory() as session:
        seed_demo_workspace(session, workspace_id="demo", full=True)
        assert session.query(CloudAccount).filter_by(workspace_id="demo").count() == 2
        assert session.query(Resource).filter_by(workspace_id="demo").count() >= 40
        assert session.query(CostRecord).filter_by(cloud_account_id="demo-aws-dev").count() == 30
        assert session.query(MetricSample).filter_by(workspace_id="demo").count() >= 14
        assert session.query(Scenario).filter_by(workspace_id="demo").count() == 2

        rule_ids = {f.rule_id for f in session.query(Finding).filter_by(workspace_id="demo").all()}
        assert {
            "idle_ec2",
            "unattached_ebs",
            "old_snapshot",
            "untagged_resource",
            "oversized_compute",
            "cost_anomaly_v1",
        }.issubset(rule_ids)
        assert any(
            "insufficient evidence" in f.title.lower()
            for f in session.query(Finding).filter_by(workspace_id="demo").all()
        )
        count_before = session.query(Finding).filter_by(workspace_id="demo").count()
        seed_demo_workspace(session, workspace_id="demo", full=True)
        assert session.query(Finding).filter_by(workspace_id="demo").count() == count_before

    client = TestClient(app)
    # Demo workspace CANNOT connect to a real AWS account
    r_block = client.post(
        "/api/cloud-accounts/aws/connect",
        json={
            "display_name": "Illegal Real AWS",
            "account_id": "123456789012",
            "role_arn": "arn:aws:iam::123456789012:role/RealRole",
        },
        headers={"X-Tenant-Id": "demo", "X-Workspace-Id": "demo"},
    )
    assert r_block.status_code == 400
    assert "demo workspaces cannot connect" in r_block.text.lower()

    # Policies endpoint returns the 3 separated S0 policies
    r_pol = client.get("/api/policies")
    assert r_pol.status_code == 200
    assert set(r_pol.json().keys()) == {"inventory", "billing", "metrics"}
