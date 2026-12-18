"""Sprint 5 & 6 Server-Side Cost Aggregation API Route."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cloudleak.api.deps import get_db, get_request_id, get_tenant_context
from cloudleak.db.models import BillingImport, CloudAccount, CostRecord
from cloudleak.db.tenant import TenantContext, get_scoped_or_none, scoped_select

router = APIRouter(prefix="/api/accounts", tags=["costs"])


class BreakdownItem(BaseModel):
    key: str
    amount: float


class DailyCostPoint(BaseModel):
    date: str
    amount: float


class MonthOverMonthOut(BaseModel):
    status: str  # available | insufficient_history
    current_30d_amount: Optional[float] = None
    previous_30d_amount: Optional[float] = None
    delta_amount: Optional[float] = None
    delta_pct: Optional[float] = None
    note: str


class CostsAggregateOut(BaseModel):
    cloud_account_id: str
    total: float
    unallocated_amount: float
    unallocated_explanation: str
    currency: str
    cost_basis: str
    billing_period: dict[str, Optional[str]]
    last_successful_billing_sync: Optional[datetime] = None
    by_service: list[BreakdownItem]
    by_region: list[BreakdownItem]
    daily_series: list[DailyCostPoint]
    month_over_month: MonthOverMonthOut
    request_id: str


@router.get("/{cloud_account_id}/costs", response_model=CostsAggregateOut)
def get_account_costs(
    cloud_account_id: str,
    request: Request,
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    account: Optional[str] = Query(None, description="Linked account filter"),
    region: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    tag: Optional[str] = Query(None, description="Tag filter key:value or key"),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> CostsAggregateOut:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")

    stmt = scoped_select(CostRecord, ctx).where(
        CostRecord.cloud_account_id == acct.id,
        CostRecord.superseded_by.is_(None),
    )
    if account:
        stmt = stmt.where(CostRecord.linked_account == account)
    if region:
        stmt = stmt.where(CostRecord.region == region)
    if service:
        stmt = stmt.where(CostRecord.service == service)

    rows = db.execute(stmt).scalars().all()

    if date_from:
        dt_from = datetime.fromisoformat(date_from).date()
        rows = [r for r in rows if r.billing_period_start.date() >= dt_from]
    if date_to:
        dt_to = datetime.fromisoformat(date_to).date()
        rows = [r for r in rows if r.billing_period_start.date() <= dt_to]
    if tag:
        if ":" in tag:
            k, v = tag.split(":", 1)
            rows = [r for r in rows if str((r.tags or {}).get(k, "")) == v]
        else:
            rows = [r for r in rows if tag in (r.tags or {})]

    total = round(sum(r.amount for r in rows), 4)
    unallocated = round(sum(r.amount for r in rows if r.allocation_quality == "unattributed"), 4)

    by_svc: dict[str, float] = defaultdict(float)
    by_reg: dict[str, float] = defaultdict(float)
    daily: dict[str, float] = defaultdict(float)
    for r in rows:
        by_svc[r.service] += r.amount
        by_reg[r.region] += r.amount
        daily[r.billing_period_start.date().isoformat()] += r.amount

    sorted_dates = sorted(daily.keys())
    if len(sorted_dates) >= 60:
        recent_30 = round(sum(daily[d] for d in sorted_dates[-30:]), 4)
        prev_30 = round(sum(daily[d] for d in sorted_dates[-60:-30]), 4)
        delta = round(recent_30 - prev_30, 4)
        pct = round((delta / prev_30) * 100.0, 2) if prev_30 > 0 else None
        mom = MonthOverMonthOut(
            status="available",
            current_30d_amount=recent_30,
            previous_30d_amount=prev_30,
            delta_amount=delta,
            delta_pct=pct,
            note="Comparing last 30 complete days against prior 30 days.",
        )
    else:
        mom = MonthOverMonthOut(
            status="insufficient_history",
            note=f"Insufficient history for month-over-month comparison ({len(sorted_dates)} days available; requires >= 60 days).",
        )

    last_import = (
        db.execute(
            scoped_select(BillingImport, ctx)
            .where(BillingImport.cloud_account_id == acct.id, BillingImport.status == "completed")
            .order_by(BillingImport.imported_at.desc())
        )
        .scalars()
        .first()
    )

    currency = rows[0].currency if rows else "USD"
    cost_basis = rows[0].cost_basis if rows else "unblended"

    return CostsAggregateOut(
        cloud_account_id=acct.id,
        total=total,
        unallocated_amount=unallocated,
        unallocated_explanation=(
            "Shared or service-level costs without allocation tags, linked account, or usage-type detail; "
            "not attributable to a single resource."
        ),
        currency=currency,
        cost_basis=cost_basis,
        billing_period={
            "start": sorted_dates[0] if sorted_dates else None,
            "end": sorted_dates[-1] if sorted_dates else None,
        },
        last_successful_billing_sync=last_import.imported_at if last_import else None,
        by_service=[
            BreakdownItem(key=k, amount=round(v, 4))
            for k, v in sorted(by_svc.items(), key=lambda x: x[1], reverse=True)
        ],
        by_region=[
            BreakdownItem(key=k, amount=round(v, 4))
            for k, v in sorted(by_reg.items(), key=lambda x: x[1], reverse=True)
        ],
        daily_series=[DailyCostPoint(date=d, amount=round(daily[d], 4)) for d in sorted_dates],
        month_over_month=mom,
        request_id=get_request_id(request),
    )
