"""Sprint 8 Rules 3-5, Findings Review Workflow, Wording Guard, and Threshold Immutability Tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.db.base import Base
from cloudleak.db.models import (
    CloudAccount,
    Finding,
    MetricSample,
    PricingCatalog,
    Resource,
    Workspace,
)
from cloudleak.db.tenant import TenantContext
from cloudleak.main import create_app
from cloudleak.rules.base import FORBIDDEN_PHRASES, run_rules_engine
from cloudleak.rules.idle_ec2 import IdleEC2Rule
from cloudleak.rules.old_snapshot import OldSnapshotRule
from cloudleak.rules.oversized_compute import OversizedComputeRule
from cloudleak.rules.unattached_ebs import UnattachedEBSRule
from cloudleak.rules.untagged_resource import UntaggedResourceRule


def _setup_s8(tmp_path: Path):
    db_url = f"sqlite+pysqlite:///{tmp_path / 's8_rules.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    now = datetime.now(timezone.utc) - timedelta(minutes=5)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")

    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="WS 8"))
        acct = CloudAccount(
            id="acc-1",
            tenant_id="t-1",
            workspace_id="ws-1",
            provider="aws",
            account_id="123456789012",
            display_name="Prod",
            status="connected",
            source="test",
        )
        session.add(acct)
        session.add_all(
            [
                Resource(
                    id="snap-old",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ebs_snapshot",
                    native_id="snap-999",
                    name="old-snap",
                    state="completed",
                    tags={"owner": "ops", "environment": "prod", "cost_center": "cc1"},
                    native_payload={"volume_id": "vol-1", "volume_size_gb": 100, "start_time": (now - timedelta(days=120)).isoformat()},
                    first_observed_at=now - timedelta(days=120),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeSnapshots",
                ),
                Resource(
                    id="s3-untagged",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="s3_bucket",
                    native_id="mystery-bucket",
                    name="mystery-bucket",
                    state="active",
                    tags={},
                    native_payload={"metadata_only": True},
                    first_observed_at=now - timedelta(days=10),
                    last_observed_at=now,
                    collected_at=now,
                    source="s3:ListAllMyBuckets",
                ),
                Resource(
                    id="ec2-nomem",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ec2_instance",
                    native_id="i-nomem",
                    name="nomem-box",
                    state="running",
                    tags={"owner": "ops", "environment": "prod", "cost_center": "cc1"},
                    native_payload={"instance_type": "m5.large"},
                    first_observed_at=now - timedelta(days=20),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeInstances",
                ),
                Resource(
                    id="ec2-withmem",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ec2_instance",
                    native_id="i-withmem",
                    name="withmem-box",
                    state="running",
                    tags={"owner": "ops", "environment": "prod", "cost_center": "cc1"},
                    native_payload={"instance_type": "m5.large"},
                    first_observed_at=now - timedelta(days=20),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeInstances",
                ),
            ]
        )
        session.add_all(
            [
                MetricSample(
                    id="m1",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    resource_id="ec2-nomem",
                    region="us-east-1",
                    metric_name="CPUUtilization",
                    stat_type="p95",
                    value=12.0,
                    unit="Percent",
                    window_start=now - timedelta(days=14),
                    window_end=now,
                    memory_available=False,
                    collected_at=now,
                    source="cloudwatch:GetMetricData",
                ),
                MetricSample(
                    id="m2",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    resource_id="ec2-withmem",
                    region="us-east-1",
                    metric_name="CPUUtilization",
                    stat_type="p95",
                    value=11.0,
                    unit="Percent",
                    window_start=now - timedelta(days=14),
                    window_end=now,
                    memory_available=True,
                    collected_at=now,
                    source="cloudwatch:GetMetricData",
                ),
                MetricSample(
                    id="m3",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    resource_id="ec2-withmem",
                    region="us-east-1",
                    metric_name="mem_used_percent",
                    stat_type="p95",
                    value=18.0,
                    unit="Percent",
                    window_start=now - timedelta(days=14),
                    window_end=now,
                    memory_available=True,
                    collected_at=now,
                    source="CWAgent:mem_used_percent",
                ),
                PricingCatalog(
                    id="p-m5",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    sku="m5.large",
                    provider="aws",
                    region="us-east-1",
                    resource_class="m5.large",
                    billing_period="hourly",
                    unit_price=0.096,
                    currency="USD",
                    effective_date=now,
                    version="2026.12",
                    source="aws:PriceList",
                    source_timestamp=now,
                    collected_at=now,
                ),
                PricingCatalog(
                    id="p-t3",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    sku="t3.medium",
                    provider="aws",
                    region="us-east-1",
                    resource_class="t3.medium",
                    billing_period="hourly",
                    unit_price=0.0416,
                    currency="USD",
                    effective_date=now,
                    version="2026.12",
                    source="aws:PriceList",
                    source_timestamp=now,
                    collected_at=now,
                ),
            ]
        )
        session.commit()
    return app, ctx, now


def test_all_5_rules_review_workflow_and_wording_guard(tmp_path: Path) -> None:
    app, ctx, now = _setup_s8(tmp_path)
    rules = [IdleEC2Rule(), UnattachedEBSRule(), OldSnapshotRule(), UntaggedResourceRule(), OversizedComputeRule()]

    with app.state.session_factory() as session:
        acct = session.get(CloudAccount, "acc-1")
        emitted = run_rules_engine(session, ctx, acct, rules, now=now)
        assert len(emitted) >= 4

        # Wording guard across all finding explanations/titles
        for f in emitted:
            text = f"{f.title} {f.explanation} {f.recommended_investigation}".lower()
            for bad in FORBIDDEN_PHRASES:
                assert bad not in text

        # Verify untagged resource is ownership hygiene with no savings claim
        untagged = next(f for f in emitted if f.rule_id == "untagged_resource")
        assert untagged.estimated_monthly_cost is None
        assert "ownership hygiene" in untagged.cost_basis_note.lower()

        # Verify oversized compute without memory does NOT suggest family change
        oversized_findings = [f for f in emitted if f.rule_id == "oversized_compute"]
        nomem_f = next(f for f in oversized_findings if f.resource_id == "ec2-nomem")
        withmem_f = next(f for f in oversized_findings if f.resource_id == "ec2-withmem")
        assert "memory metrics are unavailable" in nomem_f.explanation.lower()
        assert nomem_f.estimated_monthly_cost is None
        assert "t3.medium" in withmem_f.explanation
        assert withmem_f.estimated_monthly_cost is not None

        target_id = untagged.id

    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}

    # Review -> Dismiss -> Reopen produces 4 status history rows (init open + 3 transitions)
    r1 = client.post(f"/api/findings/{target_id}/review", json={"action": "review", "note": "Checking owner"}, headers=headers)
    assert r1.status_code == 200
    r2 = client.post(
        f"/api/findings/{target_id}/review",
        json={"action": "dismiss", "reason": "false_positive", "note": "Tagged via CFN later"},
        headers=headers,
    )
    assert r2.status_code == 200
    r3 = client.post(f"/api/findings/{target_id}/review", json={"action": "reopen", "note": "Tag still missing"}, headers=headers)
    assert r3.status_code == 200

    history = r3.json()["status_history"]
    assert [h["to_status"] for h in history] == ["open", "reviewed", "dismissed", "reopened"]

    # Threshold immutability: dismissal must NOT mutate rule thresholds
    rule_after = OversizedComputeRule()
    assert rule_after.cpu_threshold_pct == 20.0
    assert rule_after.mem_threshold_pct == 35.0
