"""Sprint 8 Findings List, Detail, and Human Review Workflow API Routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cloudleak.api.deps import get_db, get_request_id, get_tenant_context
from cloudleak.db.models import (
    CloudAccount,
    Finding,
    FindingEvidence,
    FindingStatusEvent,
    UsageEvent,
)
from cloudleak.db.tenant import TenantContext, get_scoped_or_none, scoped_select
from cloudleak.types import DismissalReason

router = APIRouter(prefix="/api", tags=["findings"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FindingEvidenceOut(BaseModel):
    metric_name: str
    window: str
    threshold: str
    observed_value: str
    sample_count: int
    source: str
    collected_at: datetime


class FindingStatusEventOut(BaseModel):
    id: str
    from_status: Optional[str] = None
    to_status: str
    reason: Optional[str] = None
    note: str
    actor: str
    collected_at: datetime


class FindingOut(BaseModel):
    id: str
    cloud_account_id: str
    resource_id: Optional[str] = None
    region: str
    rule_id: str
    rule_version: str
    title: str
    status: str
    confidence_category: str
    estimated_monthly_cost: Optional[float] = None
    cost_basis_note: str
    explanation: str
    recommended_investigation: str
    caveats: list[str]
    assigned_to: Optional[str] = None
    collected_at: datetime
    source: str


class PaginatedFindingsOut(BaseModel):
    items: list[FindingOut]
    total: int
    limit: int
    offset: int
    request_id: str


class FindingDetailOut(FindingOut):
    evidence: list[FindingEvidenceOut]
    status_history: list[FindingStatusEventOut]
    request_id: str


class ReviewFindingRequest(BaseModel):
    action: Literal["review", "dismiss", "assign", "note", "reopen"]
    reason: Optional[DismissalReason] = None
    assigned_to: Optional[str] = None
    note: str = ""


@router.get("/accounts/{cloud_account_id}/findings", response_model=PaginatedFindingsOut)
def list_account_findings(
    cloud_account_id: str,
    request: Request,
    rule_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    confidence: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> PaginatedFindingsOut:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")

    stmt = scoped_select(Finding, ctx).where(Finding.cloud_account_id == acct.id)
    if rule_id:
        stmt = stmt.where(Finding.rule_id == rule_id)
    if status:
        stmt = stmt.where(Finding.status == status)
    if confidence:
        stmt = stmt.where(Finding.confidence_category == confidence)

    all_rows = db.execute(stmt.order_by(Finding.collected_at.desc())).scalars().all()
    page = all_rows[offset : offset + limit]
    return PaginatedFindingsOut(
        items=[
            FindingOut(
                id=f.id,
                cloud_account_id=f.cloud_account_id,
                resource_id=f.resource_id,
                region=f.region,
                rule_id=f.rule_id,
                rule_version=f.rule_version,
                title=f.title,
                status=f.status,
                confidence_category=f.confidence_category,
                estimated_monthly_cost=f.estimated_monthly_cost,
                cost_basis_note=f.cost_basis_note,
                explanation=f.explanation,
                recommended_investigation=f.recommended_investigation,
                caveats=f.caveats or [],
                assigned_to=f.assigned_to,
                collected_at=f.collected_at,
                source=f.source,
            )
            for f in page
        ],
        total=len(all_rows),
        limit=limit,
        offset=offset,
        request_id=get_request_id(request),
    )


@router.get("/findings/{finding_id}", response_model=FindingDetailOut)
def get_finding_detail(
    finding_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> FindingDetailOut:
    f = get_scoped_or_none(db, Finding, ctx, finding_id)
    if f is None:
        raise HTTPException(status_code=404, detail="Finding not found")

    ev_rows = (
        db.execute(scoped_select(FindingEvidence, ctx).where(FindingEvidence.finding_id == f.id))
        .scalars()
        .all()
    )
    hist_rows = (
        db.execute(
            scoped_select(FindingStatusEvent, ctx)
            .where(FindingStatusEvent.finding_id == f.id)
            .order_by(FindingStatusEvent.collected_at.asc())
        )
        .scalars()
        .all()
    )
    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=f.cloud_account_id,
            region=f.region,
            event_name="finding_opened",
            properties={"finding_id": f.id, "rule_id": f.rule_id},
            collected_at=_utcnow(),
            source="cloudleak:api",
        )
    )
    db.commit()

    return FindingDetailOut(
        id=f.id,
        cloud_account_id=f.cloud_account_id,
        resource_id=f.resource_id,
        region=f.region,
        rule_id=f.rule_id,
        rule_version=f.rule_version,
        title=f.title,
        status=f.status,
        confidence_category=f.confidence_category,
        estimated_monthly_cost=f.estimated_monthly_cost,
        cost_basis_note=f.cost_basis_note,
        explanation=f.explanation,
        recommended_investigation=f.recommended_investigation,
        caveats=f.caveats or [],
        assigned_to=f.assigned_to,
        collected_at=f.collected_at,
        source=f.source,
        evidence=[
            FindingEvidenceOut(
                metric_name=e.metric_name,
                window=e.window,
                threshold=e.threshold,
                observed_value=e.observed_value,
                sample_count=e.sample_count,
                source=e.source,
                collected_at=e.collected_at,
            )
            for e in ev_rows
        ],
        status_history=[
            FindingStatusEventOut(
                id=h.id,
                from_status=h.from_status,
                to_status=h.to_status,
                reason=h.reason,
                note=h.note,
                actor=h.actor,
                collected_at=h.collected_at,
            )
            for h in hist_rows
        ],
        request_id=get_request_id(request),
    )


@router.post("/findings/{finding_id}/review", response_model=FindingDetailOut)
def review_finding(
    finding_id: str,
    payload: ReviewFindingRequest,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> FindingDetailOut:
    f = get_scoped_or_none(db, Finding, ctx, finding_id)
    if f is None:
        raise HTTPException(status_code=404, detail="Finding not found")

    now = _utcnow()
    prev_status = f.status
    next_status = prev_status

    if payload.action == "review":
        next_status = "reviewed"
        usage_name = "finding_reviewed"
    elif payload.action == "dismiss":
        if payload.reason is None:
            raise HTTPException(status_code=400, detail="Dismissal requires an explicit reason.")
        next_status = "dismissed"
        usage_name = "finding_dismissed"
    elif payload.action == "reopen":
        next_status = "reopened"
        usage_name = "finding_reviewed"
    elif payload.action == "assign":
        if not payload.assigned_to:
            raise HTTPException(status_code=400, detail="assigned_to is required for assign action.")
        f.assigned_to = payload.assigned_to
        usage_name = "finding_reviewed"
    else:  # note
        usage_name = "finding_reviewed"

    f.status = next_status
    db.add(
        FindingStatusEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=f.cloud_account_id,
            finding_id=f.id,
            region=f.region,
            from_status=prev_status,
            to_status=next_status,
            reason=payload.reason,
            note=payload.note,
            actor=ctx.actor,
            collected_at=now,
            source="cloudleak:workflow",
        )
    )
    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=f.cloud_account_id,
            region=f.region,
            event_name=usage_name,
            properties={"finding_id": f.id, "action": payload.action, "reason": payload.reason},
            collected_at=now,
            source="cloudleak:workflow",
        )
    )
    db.commit()
    return get_finding_detail(finding_id=f.id, request=request, ctx=ctx, db=db)
