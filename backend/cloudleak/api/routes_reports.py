"""Sprint 14 Reports, Filtered Exports, Opt-In Alerts, and Analytics Funnel API Routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cloudleak.api.deps import get_db, get_request_id, get_tenant_context
from cloudleak.db.models import AlertPreference, CloudAccount, CostRecord, Finding, UsageEvent
from cloudleak.db.tenant import TenantContext, get_scoped_or_none, scoped_select
from cloudleak.reports.service import (
    build_simple_pdf,
    costs_to_csv,
    findings_to_csv,
    generate_weekly_summary,
)
from cloudleak.security.crypto import encrypt_str

router = APIRouter(prefix="/api", tags=["reports-alerts"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AlertPreferenceIn(BaseModel):
    consent_granted: bool = False
    email_enabled: bool = False
    slack_enabled: bool = False
    email_target: Optional[str] = None
    slack_webhook_url: Optional[str] = None
    weekly_summary: bool = False
    high_priority_findings: bool = False
    cost_anomalies: bool = False
    sync_failures: bool = False


class AlertPreferenceOut(BaseModel):
    workspace_id: str
    consent_granted: bool
    email_enabled: bool
    slack_enabled: bool
    email_target: Optional[str] = None
    slack_configured: bool
    weekly_summary: bool
    high_priority_findings: bool
    cost_anomalies: bool
    sync_failures: bool
    request_id: str


@router.get("/workspaces/{workspace_id}/alerts", response_model=AlertPreferenceOut)
def get_alert_preferences(
    workspace_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> AlertPreferenceOut:
    if workspace_id != ctx.workspace_id:
        raise HTTPException(status_code=404, detail="Workspace not found")
    pref = db.execute(scoped_select(AlertPreference, ctx)).scalars().first()
    if pref is None:
        return AlertPreferenceOut(
            workspace_id=workspace_id,
            consent_granted=False,
            email_enabled=False,
            slack_enabled=False,
            email_target=None,
            slack_configured=False,
            weekly_summary=False,
            high_priority_findings=False,
            cost_anomalies=False,
            sync_failures=False,
            request_id=get_request_id(request),
        )
    return AlertPreferenceOut(
        workspace_id=workspace_id,
        consent_granted=pref.consent_granted,
        email_enabled=pref.email_enabled,
        slack_enabled=pref.slack_enabled,
        email_target=pref.email_target,
        slack_configured=bool(pref.slack_webhook_encrypted),
        weekly_summary=pref.weekly_summary,
        high_priority_findings=pref.high_priority_findings,
        cost_anomalies=pref.cost_anomalies,
        sync_failures=pref.sync_failures,
        request_id=get_request_id(request),
    )


@router.put("/workspaces/{workspace_id}/alerts", response_model=AlertPreferenceOut)
def update_alert_preferences(
    workspace_id: str,
    payload: AlertPreferenceIn,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> AlertPreferenceOut:
    if workspace_id != ctx.workspace_id:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if (payload.email_enabled or payload.slack_enabled) and not payload.consent_granted:
        raise HTTPException(status_code=400, detail="Explicit opt-in consent_granted=true is required to enable alerts.")

    pref = db.execute(scoped_select(AlertPreference, ctx)).scalars().first()
    now = _utcnow()
    enc_webhook = encrypt_str(payload.slack_webhook_url) if payload.slack_webhook_url else None
    if pref is None:
        pref = AlertPreference(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            region="global",
            consent_granted=payload.consent_granted,
            email_enabled=payload.email_enabled,
            slack_enabled=payload.slack_enabled,
            email_target=payload.email_target,
            slack_webhook_encrypted=enc_webhook,
            weekly_summary=payload.weekly_summary,
            high_priority_findings=payload.high_priority_findings,
            cost_anomalies=payload.cost_anomalies,
            sync_failures=payload.sync_failures,
            collected_at=now,
            source="cloudleak:alerts",
        )
        db.add(pref)
    else:
        pref.consent_granted = payload.consent_granted
        pref.email_enabled = payload.email_enabled
        pref.slack_enabled = payload.slack_enabled
        pref.email_target = payload.email_target
        if enc_webhook:
            pref.slack_webhook_encrypted = enc_webhook
        pref.weekly_summary = payload.weekly_summary
        pref.high_priority_findings = payload.high_priority_findings
        pref.cost_anomalies = payload.cost_anomalies
        pref.sync_failures = payload.sync_failures
        pref.collected_at = now
    db.commit()
    return get_alert_preferences(workspace_id=workspace_id, request=request, ctx=ctx, db=db)


@router.post("/workspaces/{workspace_id}/session")
def record_user_session(
    workspace_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if workspace_id != ctx.workspace_id:
        raise HTTPException(status_code=404, detail="Workspace not found")
    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            region="global",
            event_name="user_returned",
            properties={"actor": ctx.actor},
            collected_at=_utcnow(),
            source="cloudleak:session",
        )
    )
    db.commit()
    return {"status": "recorded", "request_id": get_request_id(request)}


@router.get("/accounts/{cloud_account_id}/reports/weekly")
def get_weekly_report(
    cloud_account_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> dict:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")
    report = generate_weekly_summary(db, ctx, acct)
    report["request_id"] = get_request_id(request)
    return report


@router.get("/accounts/{cloud_account_id}/exports/findings")
def export_findings(
    cloud_account_id: str,
    format: str = Query("csv", pattern="^(csv|pdf)$"),
    rule_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    confidence: Optional[str] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> Response:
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
    rows = db.execute(stmt.order_by(Finding.collected_at.desc())).scalars().all()

    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=acct.id,
            region="global",
            event_name="report_exported",
            properties={"kind": "findings", "format": format, "row_count": len(rows)},
            collected_at=_utcnow(),
            source="cloudleak:export",
        )
    )
    db.commit()

    if format == "csv":
        return Response(content=findings_to_csv(rows), media_type="text/csv")
    lines = [f"{f.rule_id} [{f.status}] {f.title}" for f in rows]
    return Response(content=build_simple_pdf("CloudLeak Findings Export", lines), media_type="application/pdf")


@router.get("/accounts/{cloud_account_id}/exports/costs")
def export_costs(
    cloud_account_id: str,
    format: str = Query("csv", pattern="^(csv|pdf)$"),
    region: Optional[str] = Query(None),
    service: Optional[str] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> Response:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")

    stmt = scoped_select(CostRecord, ctx).where(
        CostRecord.cloud_account_id == acct.id,
        CostRecord.superseded_by.is_(None),
    )
    if region:
        stmt = stmt.where(CostRecord.region == region)
    if service:
        stmt = stmt.where(CostRecord.service == service)
    rows = db.execute(stmt.order_by(CostRecord.billing_period_start.asc())).scalars().all()

    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=acct.id,
            region="global",
            event_name="report_exported",
            properties={"kind": "costs", "format": format, "row_count": len(rows)},
            collected_at=_utcnow(),
            source="cloudleak:export",
        )
    )
    db.commit()

    if format == "csv":
        return Response(content=costs_to_csv(rows), media_type="text/csv")
    lines = [f"{r.billing_period_start.date()} | {r.service} | {r.region} | {r.currency} {r.amount:.2f}" for r in rows]
    return Response(content=build_simple_pdf("CloudLeak Cost Export", lines), media_type="application/pdf")
