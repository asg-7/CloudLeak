"""Sprint 16 Performance (2000-resource p95), Over-Budget, Retention, and Non-Blocking Sync Tests."""

from __future__ import annotations

import math
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.collectors.base import FixtureCollectorClientProvider
from cloudleak.collectors.ec2 import EC2Collector
from cloudleak.collectors.runner import run_sync
from cloudleak.db.base import Base
from cloudleak.db.models import (
    BillingImport,
    CloudAccount,
    CostRecord,
    MetricSample,
    Resource,
    ResourceObservation,
    Workspace,
)
from cloudleak.db.tenant import TenantContext
from cloudleak.main import create_app
from cloudleak.maintenance.retention import enforce_retention_policies


def _p95(samples_ms: list[float]) -> float:
    ordered = sorted(samples_ms)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def test_over_budget_collector_pauses_with_budget_exceeded(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's16_budget.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")

    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Budget"))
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
        session.commit()

        # Budget=1 across 2 regions -> 2nd region triggers budget_exceeded
        client = FixtureCollectorClientProvider(
            {"ec2:DescribeInstances": {"us-east-1": {"Reservations": []}, "us-west-2": {"Reservations": []}}}
        )
        jobs = run_sync(
            session,
            ctx,
            acct,
            [EC2Collector()],
            client,
            ["us-east-1", "us-west-2"],
            "budget-key-1",
            api_budget=1,
        )
        assert jobs[0].status == "budget_exceeded"


def test_retention_policy_deletes_only_expired_rows(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's16_ret.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    now = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)

    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Retention"))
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
            Resource(
                id="res-1",
                tenant_id="t-1",
                workspace_id="ws-1",
                cloud_account_id="acc-1",
                provider="aws",
                account_id="123456789012",
                region="us-east-1",
                resource_type="ec2_instance",
                native_id="i-1",
                state="running",
                tags={},
                native_payload={},
                first_observed_at=now,
                last_observed_at=now,
                collected_at=now,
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
                billing_period_start=now,
                billing_period_end=now,
                source="ce",
                raw_reference="ref",
                status="completed",
                imported_at=now,
                collected_at=now,
            )
        )
        session.add_all(
            [
                MetricSample(
                    id="m-old",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    resource_id="res-1",
                    region="us-east-1",
                    metric_name="CPUUtilization",
                    stat_type="p95",
                    value=1.0,
                    unit="Percent",
                    window_start=now - timedelta(days=46),
                    window_end=now - timedelta(days=45),
                    memory_available=False,
                    collected_at=now - timedelta(days=45),
                    source="cw",
                ),
                MetricSample(
                    id="m-new",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    resource_id="res-1",
                    region="us-east-1",
                    metric_name="CPUUtilization",
                    stat_type="p95",
                    value=2.0,
                    unit="Percent",
                    window_start=now - timedelta(days=2),
                    window_end=now - timedelta(days=1),
                    memory_available=False,
                    collected_at=now - timedelta(days=1),
                    source="cw",
                ),
                ResourceObservation(
                    id="o-old",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    resource_id="res-1",
                    region="us-east-1",
                    state="running",
                    attributes={},
                    collected_at=now - timedelta(days=120),
                    source="ec2",
                ),
                CostRecord(
                    id="c-old-sup",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    billing_import_id="imp-1",
                    billing_period_start=now - timedelta(days=400),
                    billing_period_end=now - timedelta(days=399),
                    service="EC2",
                    region="us-east-1",
                    amount=10.0,
                    currency="USD",
                    cost_basis="unblended",
                    tags={},
                    allocation_quality="attributed",
                    superseded_by="c-active",
                    collected_at=now - timedelta(days=400),
                    source="ce",
                ),
                CostRecord(
                    id="c-active",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    billing_import_id="imp-1",
                    billing_period_start=now - timedelta(days=400),
                    billing_period_end=now - timedelta(days=399),
                    service="EC2",
                    region="us-east-1",
                    amount=11.0,
                    currency="USD",
                    cost_basis="unblended",
                    tags={},
                    allocation_quality="attributed",
                    superseded_by=None,
                    collected_at=now - timedelta(days=400),
                    source="ce",
                ),
            ]
        )
        session.commit()

        deleted = enforce_retention_policies(session, now=now)
        assert deleted["deleted_metric_samples"] == 1
        assert deleted["deleted_resource_observations"] == 1
        assert deleted["deleted_superseded_cost_records"] == 1
        assert session.get(MetricSample, "m-new") is not None
        assert session.get(CostRecord, "c-active") is not None


def test_2000_resource_p95_under_2s_and_observability_endpoint(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's16_2000.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    now = datetime.now(timezone.utc)

    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-2k", tenant_id="t-2k", name="Scale 2000"))
        session.add(
            CloudAccount(
                id="acc-2k",
                tenant_id="t-2k",
                workspace_id="ws-2k",
                provider="aws",
                account_id="123456789012",
                display_name="Scale 2K",
                status="connected",
                source="fixture",
            )
        )
        session.add_all(
            [
                Resource(
                    id=f"r2k-{i}",
                    tenant_id="t-2k",
                    workspace_id="ws-2k",
                    cloud_account_id="acc-2k",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ec2_instance",
                    native_id=f"i-{i:08x}",
                    name=f"n-{i}",
                    state="running",
                    tags={"owner": "team"},
                    native_payload={},
                    first_observed_at=now,
                    last_observed_at=now,
                    collected_at=now,
                    source="ec2:DescribeInstances",
                )
                for i in range(2000)
            ]
        )
        session.commit()

    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-2k", "X-Workspace-Id": "ws-2k"}
    lat: list[float] = []
    for _ in range(20):
        t0 = time.perf_counter()
        r = client.get("/api/accounts/acc-2k/resources?limit=50", headers=headers)
        assert r.status_code == 200
        assert r.json()["total"] == 2000
        lat.append((time.perf_counter() - t0) * 1000)
    assert _p95(lat) < 2000.0

    obs = client.get("/api/accounts/acc-2k/metrics/sync", headers=headers)
    assert obs.status_code == 200
    assert obs.headers.get("X-Request-Id")
