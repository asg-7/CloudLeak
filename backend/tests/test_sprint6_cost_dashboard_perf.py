"""Sprint 6 Cost Dashboard API Performance (Demo + 500-resource / 90-day fixture) & MoM Tests."""

from __future__ import annotations

import math
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.db.base import Base
from cloudleak.db.models import BillingImport, CloudAccount, CostRecord, Resource, Workspace
from cloudleak.main import create_app


def _p95(samples_ms: list[float]) -> float:
    ordered = sorted(samples_ms)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def test_costs_dashboard_performance_500_resources_90_days_and_mom(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's6_perf.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)

    base_dt = datetime(2026, 9, 1, tzinfo=timezone.utc)
    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-perf", tenant_id="t-perf", name="Perf 500"))
        session.add(
            CloudAccount(
                id="acc-perf",
                tenant_id="t-perf",
                workspace_id="ws-perf",
                provider="aws",
                account_id="999988887777",
                display_name="Scale",
                status="connected",
                source="fixture:perf",
            )
        )
        imp = BillingImport(
            id="imp-perf",
            tenant_id="t-perf",
            workspace_id="ws-perf",
            cloud_account_id="acc-perf",
            region="global",
            billing_period_start=base_dt,
            billing_period_end=base_dt + timedelta(days=90),
            source="ce:GetCostAndUsage",
            raw_reference="fixture://perf",
            status="completed",
            imported_at=base_dt + timedelta(days=90),
            collected_at=base_dt + timedelta(days=90),
        )
        session.add(imp)

        # 500 synthetic resources
        resources = [
            Resource(
                id=f"r-{i}",
                tenant_id="t-perf",
                workspace_id="ws-perf",
                cloud_account_id="acc-perf",
                provider="aws",
                account_id="999988887777",
                region="us-east-1" if i % 2 == 0 else "us-west-2",
                resource_type="ec2_instance",
                native_id=f"i-{i:08x}",
                name=f"node-{i}",
                state="running",
                tags={"owner": "team-a"},
                native_payload={},
                source="ec2:DescribeInstances",
                first_observed_at=base_dt,
                last_observed_at=base_dt,
                collected_at=base_dt,
            )
            for i in range(500)
        ]
        session.add_all(resources)

        # 90 days x 4 service/region rows = 360 cost records
        cost_rows = []
        for day in range(90):
            d_start = base_dt + timedelta(days=day)
            for svc, reg, amt, qual in [
                ("Amazon Elastic Compute Cloud - Compute", "us-east-1", 120.0, "attributed"),
                ("Amazon Relational Database Service", "us-east-1", 45.0, "attributed"),
                ("Amazon Simple Storage Service", "us-west-2", 12.0, "partial"),
                ("AWS Support (Developer)", "global", 5.0, "unattributed"),
            ]:
                cost_rows.append(
                    CostRecord(
                        id=str(uuid.uuid4()),
                        tenant_id="t-perf",
                        workspace_id="ws-perf",
                        cloud_account_id="acc-perf",
                        billing_import_id="imp-perf",
                        billing_period_start=d_start,
                        billing_period_end=d_start + timedelta(days=1),
                        service=svc,
                        region=reg,
                        usage_type="ScaleUsage" if qual != "unattributed" else "",
                        linked_account="999988887777" if qual != "unattributed" else "",
                        amount=amt,
                        currency="USD",
                        cost_basis="unblended",
                        tags={"env": "prod"} if qual == "attributed" else {},
                        allocation_quality=qual,
                        superseded_by=None,
                        imported_at=base_dt + timedelta(days=90),
                        collected_at=base_dt + timedelta(days=90),
                        source="ce:GetCostAndUsage",
                    )
                )
        session.add_all(cost_rows)
        session.commit()

    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-perf", "X-Workspace-Id": "ws-perf"}

    # Verify >= 60 days enables MoM comparison
    r = client.get("/api/accounts/acc-perf/costs", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["month_over_month"]["status"] == "available"
    assert body["unallocated_amount"] == 450.0  # 90 * $5

    # Measure p95 over 25 calls
    lat: list[float] = []
    for _ in range(25):
        t0 = time.perf_counter()
        resp = client.get("/api/accounts/acc-perf/costs", headers=headers)
        assert resp.status_code == 200
        lat.append((time.perf_counter() - t0) * 1000)

    p95 = _p95(lat)
    assert p95 < 2000.0, f"Cost dashboard p95 too high: {p95:.2f} ms"
