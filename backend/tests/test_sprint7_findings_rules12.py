"""Sprint 7 CloudWatch Metrics Collector, Findings Framework, and Rules 1-2 Tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from cloudleak.collectors.base import FixtureCollectorClientProvider
from cloudleak.collectors.metrics import collect_ec2_metrics
from cloudleak.db.base import Base, make_engine, make_session_factory
from cloudleak.db.models import (
    CloudAccount,
    FindingEvidence,
    MetricSample,
    PricingCatalog,
    Resource,
    Workspace,
)
from cloudleak.db.tenant import TenantContext
from cloudleak.rules.base import run_rules_engine
from cloudleak.rules.idle_ec2 import IdleEC2Rule
from cloudleak.rules.unattached_ebs import UnattachedEBSRule


def _seed(tmp_path: Path, name: str):
    db_url = f"sqlite+pysqlite:///{tmp_path / f'{name}.db'}"
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    SessionLocal = make_session_factory(db_url)
    now = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")

    with SessionLocal() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Rules WS"))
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
                    id="ec2-idle",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ec2_instance",
                    native_id="i-idle001",
                    name="idle-worker",
                    state="running",
                    tags={"environment": "staging"},
                    native_payload={"instance_type": "t3.medium"},
                    first_observed_at=now - timedelta(days=30),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeInstances",
                ),
                Resource(
                    id="ec2-standby",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ec2_instance",
                    native_id="i-standby002",
                    name="dr-standby",
                    state="running",
                    tags={"standby": "true"},
                    native_payload={"instance_type": "t3.medium"},
                    first_observed_at=now - timedelta(days=30),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeInstances",
                ),
                Resource(
                    id="ec2-active",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ec2_instance",
                    native_id="i-active003",
                    name="api-prod",
                    state="running",
                    tags={"owner": "core"},
                    native_payload={"instance_type": "t3.medium"},
                    first_observed_at=now - timedelta(days=30),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeInstances",
                ),
                Resource(
                    id="ec2-missing",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ec2_instance",
                    native_id="i-missing004",
                    name="no-metrics",
                    state="running",
                    tags={},
                    native_payload={"instance_type": "t3.medium"},
                    first_observed_at=now - timedelta(days=30),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeInstances",
                ),
                Resource(
                    id="ebs-unattached",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ebs_volume",
                    native_id="vol-orphan1",
                    name="old-orphan",
                    state="available",
                    tags={},
                    native_payload={
                        "size_gb": 100,
                        "volume_type": "gp3",
                        "create_time": (now - timedelta(days=30)).isoformat(),
                    },
                    first_observed_at=now - timedelta(days=30),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeVolumes",
                ),
                Resource(
                    id="ebs-protected-by-snap",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ebs_volume",
                    native_id="vol-retained2",
                    name="retained-disk",
                    state="available",
                    tags={},
                    native_payload={
                        "size_gb": 100,
                        "volume_type": "gp3",
                        "create_time": (now - timedelta(days=30)).isoformat(),
                    },
                    first_observed_at=now - timedelta(days=30),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeVolumes",
                ),
                Resource(
                    id="snap-recent",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ebs_snapshot",
                    native_id="snap-rec1",
                    name="recent-backup",
                    state="completed",
                    tags={},
                    native_payload={
                        "volume_id": "vol-retained2",
                        "start_time": (now - timedelta(days=2)).isoformat(),
                    },
                    first_observed_at=now - timedelta(days=2),
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeSnapshots",
                ),
            ]
        )
        session.commit()
    return SessionLocal, ctx, now


def test_metrics_collector_and_rules_1_and_2(tmp_path: Path) -> None:
    SessionLocal, ctx, now = _seed(tmp_path, "s7_rules")
    cw_fixtures = {
        "cloudwatch:GetMetricData": {
            "us-east-1": {
                "error": "Throttling",
                "succeed_on_attempt": 2,
                "i-idle001": {
                    "MetricDataResults": [
                        {"MetricName": "CPUUtilization", "Stat": "p95", "Value": 1.8, "Unit": "Percent"},
                        {"MetricName": "NetworkIn", "Stat": "Sum", "Value": 100000.0, "Unit": "Bytes"},
                        {"MetricName": "NetworkOut", "Stat": "Sum", "Value": 50000.0, "Unit": "Bytes"},
                    ]
                },
                "i-standby002": {
                    "MetricDataResults": [
                        {"MetricName": "CPUUtilization", "Stat": "p95", "Value": 0.5, "Unit": "Percent"},
                        {"MetricName": "NetworkIn", "Stat": "Sum", "Value": 1000.0, "Unit": "Bytes"},
                        {"MetricName": "NetworkOut", "Stat": "Sum", "Value": 1000.0, "Unit": "Bytes"},
                    ]
                },
                "i-active003": {
                    "MetricDataResults": [
                        {"MetricName": "CPUUtilization", "Stat": "p95", "Value": 65.0, "Unit": "Percent"},
                        {"MetricName": "NetworkIn", "Stat": "Sum", "Value": 90000000.0, "Unit": "Bytes"},
                        {"MetricName": "NetworkOut", "Stat": "Sum", "Value": 80000000.0, "Unit": "Bytes"},
                    ]
                },
                "i-missing004": {"MetricDataResults": []},
            }
        },
        "cloudwatch:ListMetrics": {"us-east-1": {"Metrics": []}},
    }

    with SessionLocal() as session:
        acct = session.get(CloudAccount, "acc-1")
        samples = collect_ec2_metrics(session, ctx, acct, FixtureCollectorClientProvider(cw_fixtures), collected_at=now)
        assert len(samples) >= 9
        assert all(s.memory_available is False for s in samples)

        # Add a single traceable pricing_catalog row for ebs:gp3 ONLY (not t3.medium)
        session.add(
            PricingCatalog(
                id="price-gp3",
                tenant_id="t-1",
                workspace_id="ws-1",
                cloud_account_id="acc-1",
                sku="ebs:gp3",
                provider="aws",
                region="us-east-1",
                resource_class="gp3",
                billing_period="monthly",
                unit_price=0.08,
                currency="USD",
                effective_date=now,
                version="2026.12",
                source="aws:PriceList",
                source_timestamp=now,
                collected_at=now,
            )
        )
        session.commit()

        emitted = run_rules_engine(session, ctx, acct, [IdleEC2Rule(), UnattachedEBSRule()], now=now)
        by_res = {f.resource_id: f for f in emitted}

        # Active & standby EC2 must NOT emit findings; recent-snapshot EBS must NOT emit
        assert "ec2-active" not in by_res
        assert "ec2-standby" not in by_res
        assert "ebs-protected-by-snap" not in by_res

        # Idle EC2 emits review candidate with "not available" cost (no t3.medium catalog entry)
        idle_f = by_res["ec2-idle"]
        assert "review candidate" in idle_f.title.lower()
        assert idle_f.estimated_monthly_cost is None
        assert idle_f.cost_basis_note == "not available"
        assert session.query(FindingEvidence).filter_by(finding_id=idle_f.id).count() >= 2

        # Missing-metric EC2 emits insufficient evidence naming missing metric
        miss_f = by_res["ec2-missing"]
        assert "insufficient evidence" in miss_f.title.lower()
        assert "CPUUtilization" in miss_f.explanation

        # Unattached EBS emits finding with traceable cost from pricing_catalog (100 GB * $0.08 = $8.00)
        ebs_f = by_res["ebs-unattached"]
        assert ebs_f.estimated_monthly_cost == 8.0
        assert "pricing_catalog v2026.12" in ebs_f.cost_basis_note
