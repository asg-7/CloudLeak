"""Sprint 11 What-If Cost Simulator API Routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from cloudleak.api.deps import get_db, get_request_id, get_tenant_context
from cloudleak.db.models import CloudAccount, Scenario, ScenarioAssumption, UsageEvent
from cloudleak.db.tenant import TenantContext, get_scoped_or_none, scoped_select
from cloudleak.pricing.catalog import get_price

router = APIRouter(prefix="/api/scenarios", tags=["scenarios"])

ScenarioType = Literal[
    "instance_family_change",
    "scheduled_stop",
    "storage_capacity_change",
    "retention_change",
    "regional_price_comparison",
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CreateScenarioRequest(BaseModel):
    cloud_account_id: str
    resource_id: Optional[str] = None
    scenario_type: ScenarioType
    pricing_region: str = "us-east-1"
    operating_hours: int = Field(730, ge=1, le=744)
    current_config: dict[str, Any] = Field(default_factory=dict)
    proposed_config: dict[str, Any] = Field(default_factory=dict)


class ScenarioAssumptionsOut(BaseModel):
    operating_hours: int
    pricing_version: str
    pricing_source_timestamp: Optional[datetime] = None
    excluded_costs: list[str]
    parameters: dict[str, Any]


class ScenarioOut(BaseModel):
    id: str
    cloud_account_id: str
    resource_id: Optional[str] = None
    region: str
    scenario_type: str
    estimate_status: str
    current_cost_estimate: Optional[float] = None
    scenario_cost_estimate: Optional[float] = None
    estimated_difference: Optional[float] = None
    assumptions: ScenarioAssumptionsOut
    limitations: list[str]
    collected_at: datetime
    request_id: str


def _monthly_from_quote(quote, hours: int, units: float = 1.0) -> float:
    if quote.billing_period == "hourly":
        return round(quote.unit_price * hours * units, 4)
    return round(quote.unit_price * units, 4)


@router.post("", response_model=ScenarioOut, status_code=201)
def create_scenario(
    payload: CreateScenarioRequest,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> ScenarioOut:
    acct = get_scoped_or_none(db, CloudAccount, ctx, payload.cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")

    now = _utcnow()
    cur_est: float | None = None
    prop_est: float | None = None
    diff_est: float | None = None
    pricing_version = "not available"
    pricing_ts: datetime | None = None
    limitations = [
        "Estimated difference only; excludes data transfer, cross-AZ traffic, and ancillary charges.",
        "Actual monthly billing depends on reservations, Savings Plans, and sustained usage.",
    ]

    cur = payload.current_config
    prop = payload.proposed_config

    if payload.scenario_type == "instance_family_change":
        q_cur = get_price(db, ctx, str(cur.get("sku", "")), payload.pricing_region)
        q_prop = get_price(db, ctx, str(prop.get("sku", "")), payload.pricing_region)
        if q_cur and q_prop:
            cur_est = _monthly_from_quote(q_cur, 730)
            prop_est = _monthly_from_quote(q_prop, payload.operating_hours)
            diff_est = round(cur_est - prop_est, 4)
            pricing_version = q_prop.version
            pricing_ts = q_prop.source_timestamp
    elif payload.scenario_type == "scheduled_stop":
        q_cur = get_price(db, ctx, str(cur.get("sku", "")), payload.pricing_region)
        if q_cur:
            cur_est = _monthly_from_quote(q_cur, int(cur.get("operating_hours", 730)))
            prop_est = _monthly_from_quote(q_cur, payload.operating_hours)
            diff_est = round(cur_est - prop_est, 4)
            pricing_version = q_cur.version
            pricing_ts = q_cur.source_timestamp
    elif payload.scenario_type == "storage_capacity_change":
        q_cur = get_price(db, ctx, str(cur.get("sku", "ebs:gp3")), payload.pricing_region)
        q_prop = get_price(db, ctx, str(prop.get("sku", cur.get("sku", "ebs:gp3"))), payload.pricing_region)
        if q_cur and q_prop:
            cur_est = _monthly_from_quote(q_cur, 730, float(cur.get("size_gb", 0)))
            prop_est = _monthly_from_quote(q_prop, 730, float(prop.get("size_gb", 0)))
            diff_est = round(cur_est - prop_est, 4)
            pricing_version = q_prop.version
            pricing_ts = q_prop.source_timestamp
    elif payload.scenario_type == "retention_change":
        q_snap = get_price(db, ctx, str(cur.get("sku", "ebs:snapshot")), payload.pricing_region)
        if q_snap:
            cur_gb = float(cur.get("retained_gb", 0))
            cur_days = max(1.0, float(cur.get("retention_days", 90)))
            prop_days = max(1.0, float(prop.get("retention_days", 30)))
            cur_est = _monthly_from_quote(q_snap, 730, cur_gb)
            prop_est = round(cur_est * (prop_days / cur_days), 4)
            diff_est = round(cur_est - prop_est, 4)
            pricing_version = q_snap.version
            pricing_ts = q_snap.source_timestamp
    elif payload.scenario_type == "regional_price_comparison":
        sku = str(cur.get("sku", ""))
        target_region = str(prop.get("region", payload.pricing_region))
        q_cur = get_price(db, ctx, sku, payload.pricing_region)
        q_prop = get_price(db, ctx, sku, target_region)
        if q_cur and q_prop:
            cur_est = _monthly_from_quote(q_cur, payload.operating_hours)
            prop_est = _monthly_from_quote(q_prop, payload.operating_hours)
            diff_est = round(cur_est - prop_est, 4)
            pricing_version = q_prop.version
            pricing_ts = q_prop.source_timestamp

    if cur_est is None or prop_est is None:
        limitations.insert(0, "Pricing entry missing in pricing_catalog; cost estimate is not available.")

    sc = Scenario(
        id=str(uuid.uuid4()),
        tenant_id=ctx.tenant_id,
        workspace_id=ctx.workspace_id,
        cloud_account_id=acct.id,
        resource_id=payload.resource_id,
        region=payload.pricing_region,
        scenario_type=payload.scenario_type,
        current_cost_estimate=cur_est,
        scenario_cost_estimate=prop_est,
        estimated_difference=diff_est,
        limitations=limitations,
        collected_at=now,
        source="cloudleak:simulator",
    )
    db.add(sc)
    db.flush()

    sa = ScenarioAssumption(
        id=str(uuid.uuid4()),
        tenant_id=ctx.tenant_id,
        workspace_id=ctx.workspace_id,
        cloud_account_id=acct.id,
        scenario_id=sc.id,
        region=payload.pricing_region,
        operating_hours=payload.operating_hours,
        pricing_version=pricing_version,
        pricing_source_timestamp=pricing_ts,
        excluded_costs=["data_transfer", "ancillary"],
        parameters={"current_config": cur, "proposed_config": prop},
        collected_at=now,
        source="cloudleak:simulator",
    )
    db.add(sa)
    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=acct.id,
            region=payload.pricing_region,
            event_name="scenario_created",
            properties={"scenario_id": sc.id, "scenario_type": sc.scenario_type},
            collected_at=now,
            source="cloudleak:simulator",
        )
    )
    db.commit()

    return _build_out(sc, sa, get_request_id(request))


@router.get("/{scenario_id}", response_model=ScenarioOut)
def get_scenario(
    scenario_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> ScenarioOut:
    sc = get_scoped_or_none(db, Scenario, ctx, scenario_id)
    if sc is None:
        raise HTTPException(status_code=404, detail="Scenario not found")
    sa = (
        db.execute(scoped_select(ScenarioAssumption, ctx).where(ScenarioAssumption.scenario_id == sc.id))
        .scalars()
        .one()
    )
    return _build_out(sc, sa, get_request_id(request))


def _build_out(sc: Scenario, sa: ScenarioAssumption, request_id: str) -> ScenarioOut:
    status = "estimated" if sc.current_cost_estimate is not None else "not available"
    return ScenarioOut(
        id=sc.id,
        cloud_account_id=sc.cloud_account_id,
        resource_id=sc.resource_id,
        region=sc.region,
        scenario_type=sc.scenario_type,
        estimate_status=status,
        current_cost_estimate=sc.current_cost_estimate,
        scenario_cost_estimate=sc.scenario_cost_estimate,
        estimated_difference=sc.estimated_difference,
        assumptions=ScenarioAssumptionsOut(
            operating_hours=sa.operating_hours,
            pricing_version=sa.pricing_version,
            pricing_source_timestamp=sa.pricing_source_timestamp,
            excluded_costs=sa.excluded_costs,
            parameters=sa.parameters,
        ),
        limitations=sc.limitations,
        collected_at=sc.collected_at,
        request_id=request_id,
    )
