"""Sprint 4 Inventory list and Resource detail API routes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cloudleak.api.deps import get_db, get_request_id, get_tenant_context
from cloudleak.db.models import (
    CloudAccount,
    CostRecord,
    Finding,
    MetricSample,
    Resource,
    ResourceRelationship,
)
from cloudleak.db.tenant import TenantContext, get_scoped_or_none, scoped_select

router = APIRouter(prefix="/api", tags=["resources"])


class ResourceSummaryOut(BaseModel):
    id: str
    cloud_account_id: str
    provider: str
    account_id: str
    region: str
    resource_type: str
    native_id: str
    arn: Optional[str] = None
    name: Optional[str] = None
    state: str
    tags: dict[str, Any]
    first_observed_at: datetime
    last_observed_at: datetime
    collected_at: datetime
    source: str


class PaginatedResourcesOut(BaseModel):
    items: list[ResourceSummaryOut]
    total: int
    limit: int
    next_cursor: Optional[str] = None
    request_id: str


class CostProvenanceSummary(BaseModel):
    status: str
    estimated_monthly_cost: Optional[float] = None
    currency: Optional[str] = None
    cost_basis: Optional[str] = None
    billing_period: Optional[str] = None
    source: Optional[str] = None
    note: str


class MetricSummaryItem(BaseModel):
    metric_name: str
    stat_type: str
    value: Optional[float] = None
    unit: str
    memory_available: bool
    window_start: datetime
    window_end: datetime
    source: str


class ResourceDetailOut(BaseModel):
    id: str
    cloud_account_id: str
    provider: str
    account_id: str
    region: str
    resource_type: str
    native_id: str
    arn: Optional[str] = None
    name: Optional[str] = None
    state: str
    tags: dict[str, Any]
    ownership: dict[str, Optional[str]]
    native_payload: dict[str, Any]
    related_resource_ids: list[str]
    available_metrics_summary: list[MetricSummaryItem]
    cost_provenance: CostProvenanceSummary
    linked_finding_ids: list[str]
    first_observed_at: datetime
    last_observed_at: datetime
    collected_at: datetime
    source: str
    request_id: str


@router.get("/accounts/{cloud_account_id}/resources", response_model=PaginatedResourcesOut)
def list_account_resources(
    cloud_account_id: str,
    request: Request,
    provider: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    region: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    tag: Optional[str] = Query(None, description="Filter as key:value or key"),
    cursor: Optional[str] = Query(None),
    limit: int = Query(25, ge=1, le=200),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> PaginatedResourcesOut:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")

    stmt = (
        scoped_select(Resource, ctx)
        .where(Resource.cloud_account_id == acct.id, Resource.is_deleted == False)  # noqa: E712
        .order_by(Resource.id.asc())
    )
    if provider:
        stmt = stmt.where(Resource.provider == provider)
    if resource_type:
        stmt = stmt.where(Resource.resource_type == resource_type)
    if region:
        stmt = stmt.where(Resource.region == region)
    if state:
        stmt = stmt.where(Resource.state == state)

    all_rows = db.execute(stmt).scalars().all()
    if tag:
        if ":" in tag:
            k, v = tag.split(":", 1)
            all_rows = [r for r in all_rows if str((r.tags or {}).get(k, "")) == v]
        else:
            all_rows = [r for r in all_rows if tag in (r.tags or {})]

    total = len(all_rows)
    start_idx = 0
    if cursor:
        for idx, row in enumerate(all_rows):
            if row.id == cursor:
                start_idx = idx + 1
                break

    page = all_rows[start_idx : start_idx + limit]
    next_cursor = page[-1].id if (start_idx + limit) < total and page else None

    return PaginatedResourcesOut(
        items=[
            ResourceSummaryOut(
                id=r.id,
                cloud_account_id=r.cloud_account_id,
                provider=r.provider,
                account_id=r.account_id,
                region=r.region,
                resource_type=r.resource_type,
                native_id=r.native_id,
                arn=r.arn,
                name=r.name,
                state=r.state,
                tags=r.tags or {},
                first_observed_at=r.first_observed_at,
                last_observed_at=r.last_observed_at,
                collected_at=r.collected_at,
                source=r.source,
            )
            for r in page
        ],
        total=total,
        limit=limit,
        next_cursor=next_cursor,
        request_id=get_request_id(request),
    )


@router.get("/resources/{resource_id}", response_model=ResourceDetailOut)
def get_resource_detail(
    resource_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> ResourceDetailOut:
    res = get_scoped_or_none(db, Resource, ctx, resource_id)
    if res is None:
        raise HTTPException(status_code=404, detail="Resource not found")

    rels = (
        db.execute(
            scoped_select(ResourceRelationship, ctx).where(
                (ResourceRelationship.source_resource_id == res.id)
                | (ResourceRelationship.target_resource_id == res.id)
            )
        )
        .scalars()
        .all()
    )
    related_ids = sorted(
        {
            rel.target_resource_id if rel.source_resource_id == res.id else rel.source_resource_id
            for rel in rels
        }
    )

    metrics = (
        db.execute(
            scoped_select(MetricSample, ctx)
            .where(MetricSample.resource_id == res.id)
            .order_by(MetricSample.window_end.desc())
        )
        .scalars()
        .all()
    )

    findings = (
        db.execute(scoped_select(Finding, ctx).where(Finding.resource_id == res.id))
        .scalars()
        .all()
    )

    # Check if service-level cost exists in cost_records as context (never fabricate per-resource cost)
    service_map = {
        "ec2_instance": "Amazon Elastic Compute Cloud - Compute",
        "ebs_volume": "Amazon Elastic Block Store",
        "ebs_snapshot": "Amazon Elastic Block Store",
        "rds_instance": "Amazon Relational Database Service",
        "rds_cluster": "Amazon Relational Database Service",
        "s3_bucket": "Amazon Simple Storage Service",
        "load_balancer": "Elastic Load Balancing",
    }
    svc_name = service_map.get(res.resource_type)
    cost_summary = CostProvenanceSummary(
        status="not_attributed",
        note="Resource-level billing attribution requires resource-level CUR/Cost Explorer; see service-level cost dashboard.",
    )
    if svc_name:
        cost_rows = (
            db.execute(
                scoped_select(CostRecord, ctx).where(
                    CostRecord.cloud_account_id == res.cloud_account_id,
                    CostRecord.service == svc_name,
                    CostRecord.superseded_by.is_(None),
                )
            )
            .scalars()
            .all()
        )
        if cost_rows:
            svc_total = round(sum(c.amount for c in cost_rows), 4)
            cost_summary = CostProvenanceSummary(
                status="service_level_context_only",
                estimated_monthly_cost=svc_total,
                currency=cost_rows[0].currency,
                cost_basis=cost_rows[0].cost_basis,
                billing_period=f"{cost_rows[0].billing_period_start.date()}..{cost_rows[-1].billing_period_end.date()}",
                source=cost_rows[0].source,
                note="Service-level aggregate context only; individual resource spend is not directly allocated.",
            )

    tags = res.tags or {}
    ownership = {
        "owner": tags.get("owner") or tags.get("Owner"),
        "environment": tags.get("environment") or tags.get("Environment"),
        "cost_center": tags.get("cost_center") or tags.get("CostCenter"),
    }

    return ResourceDetailOut(
        id=res.id,
        cloud_account_id=res.cloud_account_id,
        provider=res.provider,
        account_id=res.account_id,
        region=res.region,
        resource_type=res.resource_type,
        native_id=res.native_id,
        arn=res.arn,
        name=res.name,
        state=res.state,
        tags=tags,
        ownership=ownership,
        native_payload=res.native_payload or {},
        related_resource_ids=related_ids,
        available_metrics_summary=[
            MetricSummaryItem(
                metric_name=m.metric_name,
                stat_type=m.stat_type,
                value=m.value,
                unit=m.unit,
                memory_available=m.memory_available,
                window_start=m.window_start,
                window_end=m.window_end,
                source=m.source,
            )
            for m in metrics
        ],
        cost_provenance=cost_summary,
        linked_finding_ids=[f.id for f in findings],
        first_observed_at=res.first_observed_at,
        last_observed_at=res.last_observed_at,
        collected_at=res.collected_at,
        source=res.source,
        request_id=get_request_id(request),
    )
