"""Seed synthetic demo workspace from /fixtures/demo/ without any AWS calls."""

from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from cloudleak.db.base import Base, make_engine, make_session_factory
from cloudleak.db.models import (
    BillingImport,
    CloudAccount,
    CostRecord,
    MetricSample,
    Resource,
    ResourceRelationship,
    SyncJob,
    Workspace,
)

ROOT = Path(__file__).resolve().parents[3]
BASIC_DEMO_FIXTURE = ROOT / "fixtures" / "demo" / "basic_demo.json"


def seed_demo_workspace(
    session: Session,
    workspace_id: str = "demo",
    fixture_path: Path | None = None,
    now: datetime | None = None,
) -> dict[str, int]:
    """Idempotently load synthetic demo workspace data into the DB."""
    path = fixture_path or BASIC_DEMO_FIXTURE
    data = json.loads(path.read_text(encoding="utf-8"))
    ts = now or datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)

    ws_cfg = data["workspace"]
    tenant_id = workspace_id
    ws = session.get(Workspace, workspace_id)
    if ws is None:
        ws = Workspace(
            id=workspace_id,
            tenant_id=tenant_id,
            name=ws_cfg["name"],
            is_demo=True,
            created_at=ts,
        )
        session.add(ws)
        session.flush()

    acct_cfg = data["account"]
    acct = session.get(CloudAccount, acct_cfg["id"])
    if acct is None:
        acct = CloudAccount(
            id=acct_cfg["id"],
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            provider=acct_cfg["provider"],
            account_id=acct_cfg["account_id"],
            display_name=acct_cfg["display_name"],
            status=acct_cfg["status"],
            is_demo=True,
            region="global",
            collected_at=ts,
            source="fixture:demo",
            created_at=ts,
        )
        session.add(acct)
        session.flush()

    # Sync jobs
    if session.query(SyncJob).filter_by(workspace_id=workspace_id).count() == 0:
        for sj in data.get("sync_jobs", []):
            session.add(
                SyncJob(
                    id=str(uuid.uuid4()),
                    tenant_id=tenant_id,
                    workspace_id=workspace_id,
                    cloud_account_id=acct.id,
                    idempotency_key="demo-seed",
                    collector_name=sj["collector_name"],
                    region="global",
                    status=sj["status"],
                    api_calls_used=sj.get("api_calls_used", 1),
                    error_message=sj.get("error_message"),
                    started_at=ts,
                    finished_at=ts,
                    collected_at=ts,
                    source="fixture:demo",
                )
            )

    # Resources
    inserted_res = 0
    for r in data["resources"]:
        if session.get(Resource, r["id"]) is None:
            session.add(
                Resource(
                    id=r["id"],
                    tenant_id=tenant_id,
                    workspace_id=workspace_id,
                    cloud_account_id=acct.id,
                    provider="aws",
                    account_id=acct_cfg["account_id"],
                    region=r["region"],
                    resource_type=r["resource_type"],
                    native_id=r["native_id"],
                    arn=r.get("arn"),
                    name=r.get("name"),
                    state=r["state"],
                    tags=r.get("tags", {}),
                    native_payload=r.get("native_payload", {}),
                    missed_observations=0,
                    is_deleted=False,
                    first_observed_at=ts - timedelta(days=30),
                    last_observed_at=ts,
                    collected_at=ts,
                    source=r["source"],
                )
            )
            inserted_res += 1
    session.flush()

    # Relationships
    if session.query(ResourceRelationship).filter_by(workspace_id=workspace_id).count() == 0:
        for rel in data.get("relationships", []):
            session.add(
                ResourceRelationship(
                    id=str(uuid.uuid4()),
                    tenant_id=tenant_id,
                    workspace_id=workspace_id,
                    cloud_account_id=acct.id,
                    source_resource_id=rel["source"],
                    target_resource_id=rel["target"],
                    edge_type=rel["edge_type"],
                    source_api=rel["source_api"],
                    region=rel["region"],
                    collected_at=ts,
                    source=rel["source_api"],
                )
            )

    # Metrics
    if session.query(MetricSample).filter_by(workspace_id=workspace_id).count() == 0:
        for m in data.get("metrics", []):
            session.add(
                MetricSample(
                    id=str(uuid.uuid4()),
                    tenant_id=tenant_id,
                    workspace_id=workspace_id,
                    cloud_account_id=acct.id,
                    resource_id=m["resource_id"],
                    region=m["region"],
                    metric_name=m["metric_name"],
                    stat_type=m["stat_type"],
                    value=m["value"],
                    unit=m["unit"],
                    window_start=ts - timedelta(days=14),
                    window_end=ts,
                    memory_available=m.get("memory_available", False),
                    collected_at=ts,
                    source="cloudwatch:GetMetricData",
                )
            )

    # 7-day cost records
    if session.query(CostRecord).filter_by(workspace_id=workspace_id).count() == 0:
        imp = BillingImport(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            cloud_account_id=acct.id,
            region="global",
            billing_period_start=ts - timedelta(days=7),
            billing_period_end=ts,
            source="ce:GetCostAndUsage",
            raw_reference="fixture://demo/basic_demo.json",
            status="completed",
            imported_at=ts,
            collected_at=ts,
        )
        session.add(imp)
        session.flush()
        for c in data.get("daily_costs_7d", []):
            day_start = (ts + timedelta(days=c["day_offset"])).replace(hour=0, minute=0, second=0, microsecond=0)
            session.add(
                CostRecord(
                    id=str(uuid.uuid4()),
                    tenant_id=tenant_id,
                    workspace_id=workspace_id,
                    cloud_account_id=acct.id,
                    billing_import_id=imp.id,
                    billing_period_start=day_start,
                    billing_period_end=day_start + timedelta(days=1),
                    service=c["service"],
                    region=c["region"],
                    usage_type="DemoUsage" if c["allocation_quality"] == "attributed" else "",
                    linked_account=acct_cfg["account_id"] if c["allocation_quality"] == "attributed" else "",
                    amount=c["amount"],
                    currency="USD",
                    cost_basis="unblended",
                    tags=c.get("tags", {}),
                    allocation_quality=c["allocation_quality"],
                    superseded_by=None,
                    imported_at=ts,
                    collected_at=ts,
                    source="ce:GetCostAndUsage",
                )
            )

    session.commit()
    return {"resources_inserted": inserted_res, "workspace_id": 1}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed synthetic CloudLeak demo workspace.")
    parser.add_argument("--workspace", default="demo")
    parser.add_argument("--database-url", default=None)
    args = parser.parse_args(argv)

    engine = make_engine(args.database_url)
    Base.metadata.create_all(engine)
    SessionLocal = make_session_factory(args.database_url)
    with SessionLocal() as session:
        result = seed_demo_workspace(session, workspace_id=args.workspace)
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
