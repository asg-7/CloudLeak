"""Seed synthetic demo workspace (basic or --full 40+ resource mode) without any AWS calls."""

from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from cloudleak.anomaly.detector import detect_and_store_anomalies
from cloudleak.db.base import Base, make_engine, make_session_factory
from cloudleak.db.models import (
    BillingImport,
    CloudAccount,
    CostRecord,
    Finding,
    MetricSample,
    PricingCatalog,
    Resource,
    ResourceRelationship,
    Scenario,
    ScenarioAssumption,
    SyncJob,
    Workspace,
)
from cloudleak.db.tenant import TenantContext
from cloudleak.pricing.catalog import ingest_pricing_fixture
from cloudleak.rules.base import run_rules_engine
from cloudleak.rules.idle_ec2 import IdleEC2Rule
from cloudleak.rules.old_snapshot import OldSnapshotRule
from cloudleak.rules.oversized_compute import OversizedComputeRule
from cloudleak.rules.unattached_ebs import UnattachedEBSRule
from cloudleak.rules.untagged_resource import UntaggedResourceRule

def _find_fixtures_dir() -> Path:
    here = Path(__file__).resolve()
    for candidate in (here.parents[2] / "fixtures", here.parents[3] / "fixtures", here.parents[1] / "demo_fixtures"):
        if candidate.exists():
            return candidate
    return here.parents[3] / "fixtures"


def _find_repo_root() -> Path:
    return _find_fixtures_dir().parent


FIXTURES_DIR = _find_fixtures_dir()
BASIC_DEMO_FIXTURE = FIXTURES_DIR / "demo" / "basic_demo.json"
PRICING_FIXTURE = FIXTURES_DIR / "pricing" / "aws_reference_v1.json"


def seed_demo_workspace(
    session: Session,
    workspace_id: str = "demo",
    fixture_path: Path | None = None,
    now: datetime | None = None,
    full: bool = False,
) -> dict[str, int]:
    """Idempotently load synthetic demo workspace data into the DB."""
    path = fixture_path or BASIC_DEMO_FIXTURE
    data = json.loads(path.read_text(encoding="utf-8"))
    ts = now or datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)

    ws_cfg = data["workspace"]
    tenant_id = workspace_id
    ctx = TenantContext(tenant_id=tenant_id, workspace_id=workspace_id)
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

    if full:
        inserted_res += _seed_full_extensions(session, ctx, acct, ts)

    session.commit()
    return {"resources_inserted": inserted_res, "workspace_id": 1}


def _seed_full_extensions(session: Session, ctx: TenantContext, prod_acct: CloudAccount, ts: datetime) -> int:
    """Extend demo workspace to 2 accounts, 40+ resources, 30d costs, 5 rules, 2 scenarios, 1 anomaly."""
    if session.query(PricingCatalog).filter_by(workspace_id=ctx.workspace_id).count() == 0:
        ingest_pricing_fixture(session, ctx, PRICING_FIXTURE)

    # 2nd account: dev
    dev_acct = session.get(CloudAccount, "demo-aws-dev")
    if dev_acct is None:
        dev_acct = CloudAccount(
            id="demo-aws-dev",
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            provider="aws",
            account_id="210987654321",
            display_name="Acme Dev (Demo)",
            status="connected",
            is_demo=True,
            region="global",
            collected_at=ts,
            source="fixture:demo_full",
            created_at=ts,
        )
        session.add(dev_acct)
        session.flush()

    added = 0
    # Add 32 additional resources across dev & prod so total >= 44
    for idx in range(1, 33):
        rid = f"res-full-{idx:02d}"
        if session.get(Resource, rid) is not None:
            continue
        target_acct = dev_acct if idx % 2 == 0 else prod_acct
        r_type = ["ec2_instance", "ebs_volume", "s3_bucket", "ebs_snapshot"][idx % 4]
        state = "running" if r_type == "ec2_instance" else ("available" if r_type == "ebs_volume" else "active")
        payload = {"instance_type": "m5.large"} if r_type == "ec2_instance" else {"size_gb": 80, "volume_type": "gp3"}
        session.add(
            Resource(
                id=rid,
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=target_acct.id,
                provider="aws",
                account_id=target_acct.account_id,
                region="us-east-1" if idx % 3 else "us-west-2",
                resource_type=r_type,
                native_id=f"full-{r_type[:3]}-{idx:04d}",
                name=f"demo-{r_type}-{idx:02d}",
                state=state,
                tags={"owner": "platform", "environment": "dev" if idx % 2 == 0 else "prod", "cost_center": "eng"},
                native_payload=payload,
                first_observed_at=ts - timedelta(days=45),
                last_observed_at=ts,
                collected_at=ts,
                source="fixture:demo_full",
            )
        )
        added += 1
    session.flush()

    # Special demo EC2s for oversized + missing-metric findings
    if session.get(Resource, "res-demo-oversized-mem") is None:
        session.add(
            Resource(
                id="res-demo-oversized-mem",
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=prod_acct.id,
                provider="aws",
                account_id=prod_acct.account_id,
                region="us-east-1",
                resource_type="ec2_instance",
                native_id="i-0demo_oversized",
                name="oversized-api-node",
                state="running",
                tags={"owner": "platform", "environment": "prod", "cost_center": "eng"},
                native_payload={"instance_type": "m5.large"},
                first_observed_at=ts - timedelta(days=30),
                last_observed_at=ts,
                collected_at=ts,
                source="ec2:DescribeInstances",
            )
        )
        added += 1
    if session.get(Resource, "res-demo-no-metrics") is None:
        session.add(
            Resource(
                id="res-demo-no-metrics",
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=prod_acct.id,
                provider="aws",
                account_id=prod_acct.account_id,
                region="us-east-1",
                resource_type="ec2_instance",
                native_id="i-0demo_nomem_metrics",
                name="telemetry-missing-node",
                state="running",
                tags={"owner": "platform", "environment": "prod", "cost_center": "eng"},
                native_payload={"instance_type": "t3.medium"},
                first_observed_at=ts - timedelta(days=30),
                last_observed_at=ts,
                collected_at=ts,
                source="ec2:DescribeInstances",
            )
        )
        added += 1
    session.flush()

    # 14 days of metric samples + CWAgent memory for oversized demo node
    if session.query(MetricSample).filter_by(resource_id="res-demo-oversized-mem").count() == 0:
        for d in range(14):
            w_end = ts - timedelta(days=d)
            session.add(
                MetricSample(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=prod_acct.id,
                    resource_id="res-demo-oversized-mem",
                    region="us-east-1",
                    metric_name="CPUUtilization",
                    stat_type="p95",
                    value=12.0,
                    unit="Percent",
                    window_start=w_end - timedelta(days=1),
                    window_end=w_end,
                    memory_available=True,
                    collected_at=ts,
                    source="cloudwatch:GetMetricData",
                )
            )
            session.add(
                MetricSample(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=prod_acct.id,
                    resource_id="res-demo-oversized-mem",
                    region="us-east-1",
                    metric_name="mem_used_percent",
                    stat_type="p95",
                    value=19.0,
                    unit="Percent",
                    window_start=w_end - timedelta(days=1),
                    window_end=w_end,
                    memory_available=True,
                    collected_at=ts,
                    source="CWAgent:mem_used_percent",
                )
            )

    # 30 days of cost records on dev_acct with a 50% spike on day 28 -> triggers 1 cost anomaly
    if session.query(CostRecord).filter_by(cloud_account_id=dev_acct.id).count() == 0:
        imp = BillingImport(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=dev_acct.id,
            region="global",
            billing_period_start=ts - timedelta(days=30),
            billing_period_end=ts,
            source="ce:GetCostAndUsage",
            raw_reference="fixture://demo/full_30d",
            status="completed",
            imported_at=ts,
            collected_at=ts,
        )
        session.add(imp)
        session.flush()
        for day in range(30):
            d_start = (ts - timedelta(days=30 - day)).replace(hour=0, minute=0, second=0, microsecond=0)
            amt = 150.0 if day == 28 else 100.0
            session.add(
                CostRecord(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=dev_acct.id,
                    billing_import_id=imp.id,
                    billing_period_start=d_start,
                    billing_period_end=d_start + timedelta(days=1),
                    service="Amazon Elastic Compute Cloud - Compute",
                    region="us-east-1",
                    usage_type="BoxUsage:m5.large",
                    linked_account=dev_acct.account_id,
                    amount=amt,
                    currency="USD",
                    cost_basis="unblended",
                    tags={"environment": "dev"},
                    allocation_quality="attributed",
                    superseded_by=None,
                    imported_at=ts,
                    collected_at=ts,
                    source="ce:GetCostAndUsage",
                )
            )
        session.flush()

    # Run all 5 rules on prod_acct + anomaly detection on dev_acct (idempotently)
    if session.query(Finding).filter_by(workspace_id=ctx.workspace_id).count() == 0:
        run_rules_engine(
            session,
            ctx,
            prod_acct,
            [IdleEC2Rule(), UnattachedEBSRule(), OldSnapshotRule(), UntaggedResourceRule(), OversizedComputeRule()],
            now=ts,
        )
        detect_and_store_anomalies(session, ctx, dev_acct, accruing_date=(ts - timedelta(days=1)).date(), now=ts)

    # Pre-seed 2 scenarios (one estimated, one "not available")
    if session.query(Scenario).filter_by(workspace_id=ctx.workspace_id).count() == 0:
        s1 = Scenario(
            id="demo-sc-estimated",
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=prod_acct.id,
            resource_id="res-demo-oversized-mem",
            region="us-east-1",
            scenario_type="instance_family_change",
            current_cost_estimate=70.08,
            scenario_cost_estimate=30.368,
            estimated_difference=39.712,
            limitations=["Estimated difference only; excludes data transfer and ancillary costs."],
            collected_at=ts,
            source="fixture:demo_full",
        )
        s2 = Scenario(
            id="demo-sc-unavailable",
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=prod_acct.id,
            resource_id="res-rds-1",
            region="us-east-1",
            scenario_type="instance_family_change",
            current_cost_estimate=None,
            scenario_cost_estimate=None,
            estimated_difference=None,
            limitations=["Pricing entry missing in pricing_catalog; cost estimate is not available."],
            collected_at=ts,
            source="fixture:demo_full",
        )
        session.add_all([s1, s2])
        session.flush()
        session.add_all(
            [
                ScenarioAssumption(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=prod_acct.id,
                    scenario_id=s1.id,
                    region="us-east-1",
                    operating_hours=730,
                    pricing_version="2026.12.01",
                    pricing_source_timestamp=ts,
                    excluded_costs=["data_transfer", "ancillary"],
                    parameters={"current_config": {"sku": "m5.large"}, "proposed_config": {"sku": "t3.medium"}},
                    collected_at=ts,
                    source="fixture:demo_full",
                ),
                ScenarioAssumption(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=prod_acct.id,
                    scenario_id=s2.id,
                    region="us-east-1",
                    operating_hours=730,
                    pricing_version="not available",
                    pricing_source_timestamp=None,
                    excluded_costs=["data_transfer", "ancillary"],
                    parameters={"current_config": {"sku": "db.r6g.large"}, "proposed_config": {"sku": "db.t4g.medium"}},
                    collected_at=ts,
                    source="fixture:demo_full",
                ),
            ]
        )

    return added


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed synthetic CloudLeak demo workspace.")
    parser.add_argument("--workspace", default="demo")
    parser.add_argument("--database-url", default=None)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args(argv)

    engine = make_engine(args.database_url)
    Base.metadata.create_all(engine)
    SessionLocal = make_session_factory(args.database_url, engine=engine)
    with SessionLocal() as session:
        result = seed_demo_workspace(session, workspace_id=args.workspace, full=args.full)
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
