"""Sprint 3 Sync, Sync-Status, and Unsupported-Services API routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cloudleak.api.deps import get_db, get_request_id, get_tenant_context
from cloudleak.aws.sts_client import UNSUPPORTED_MVP_SERVICES
from cloudleak.collectors.base import CollectorClientProvider, FixtureCollectorClientProvider
from cloudleak.collectors.ebs import EBSCollector
from cloudleak.collectors.ec2 import EC2Collector
from cloudleak.collectors.lb import LoadBalancerCollector
from cloudleak.collectors.rds import RDSCollector
from cloudleak.collectors.runner import run_sync
from cloudleak.collectors.s3 import S3MetadataCollector
from cloudleak.db.models import CloudAccount, SyncJob, UsageEvent
from cloudleak.db.tenant import TenantContext, get_scoped_or_none, scoped_select

router = APIRouter(prefix="/api/accounts", tags=["sync"])

DEFAULT_COLLECTORS = (
    EC2Collector,
    EBSCollector,
    RDSCollector,
    S3MetadataCollector,
    LoadBalancerCollector,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _get_collector_client(request: Request) -> CollectorClientProvider:
    client = getattr(request.app.state, "collector_client_provider", None)
    if client is not None:
        return client
    return FixtureCollectorClientProvider({})


class SyncTriggerResponse(BaseModel):
    job_id: str
    cloud_account_id: str
    idempotency_key: str
    status: str
    collectors: list[str]
    request_id: str


class CollectorHealthOut(BaseModel):
    collector_name: str
    status: str
    last_success_at: Optional[datetime] = None
    last_run_at: Optional[datetime] = None
    error: Optional[str] = None
    api_calls_used: int = 0


class SyncStatusResponse(BaseModel):
    cloud_account_id: str
    partial_coverage: bool
    collectors: list[CollectorHealthOut]
    request_id: str


class UnsupportedServicesResponse(BaseModel):
    cloud_account_id: str
    supported_services: list[str]
    unsupported_services: list[dict[str, str]]
    request_id: str


def _execute_background_sync(
    session_factory,
    ctx: TenantContext,
    cloud_account_id: str,
    client: CollectorClientProvider,
    regions: list[str],
    idempotency_key: str,
) -> None:
    with session_factory() as db:
        acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
        if acct is None:
            return
        collectors = [cls() for cls in DEFAULT_COLLECTORS]
        run_sync(
            db=db,
            ctx=ctx,
            cloud_account=acct,
            collectors=collectors,
            client=client,
            regions=regions,
            idempotency_key=idempotency_key,
        )
        db.add(
            UsageEvent(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=acct.id,
                region="global",
                event_name="inventory_sync_completed",
                properties={"idempotency_key": idempotency_key},
                collected_at=_utcnow(),
                source="cloudleak:sync",
            )
        )
        db.commit()


@router.post("/{cloud_account_id}/sync", response_model=SyncTriggerResponse, status_code=202)
def trigger_account_sync(
    cloud_account_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> SyncTriggerResponse:
    if not idempotency_key.strip():
        raise HTTPException(status_code=400, detail="Idempotency-Key header is required.")
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")
    if acct.status == "revoked":
        raise HTTPException(status_code=400, detail="Cannot sync a revoked account.")

    existing = (
        db.execute(
            scoped_select(SyncJob, ctx).where(
                SyncJob.cloud_account_id == acct.id,
                SyncJob.idempotency_key == idempotency_key,
            )
        )
        .scalars()
        .all()
    )
    if existing:
        return SyncTriggerResponse(
            job_id=existing[0].id,
            cloud_account_id=acct.id,
            idempotency_key=idempotency_key,
            status="already_queued_or_completed",
            collectors=[c.collector_name for c in DEFAULT_COLLECTORS],
            request_id=get_request_id(request),
        )

    client = _get_collector_client(request)
    regions = getattr(request.app.state, "sync_regions", ["us-east-1"])
    job_group_id = str(uuid.uuid4())
    background_tasks.add_task(
        _execute_background_sync,
        request.app.state.session_factory,
        ctx,
        acct.id,
        client,
        regions,
        idempotency_key,
    )
    return SyncTriggerResponse(
        job_id=job_group_id,
        cloud_account_id=acct.id,
        idempotency_key=idempotency_key,
        status="queued",
        collectors=[c.collector_name for c in DEFAULT_COLLECTORS],
        request_id=get_request_id(request),
    )


@router.get("/{cloud_account_id}/sync-status", response_model=SyncStatusResponse)
def get_sync_status(
    cloud_account_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> SyncStatusResponse:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")

    jobs = (
        db.execute(
            scoped_select(SyncJob, ctx)
            .where(SyncJob.cloud_account_id == acct.id)
            .order_by(SyncJob.collected_at.desc())
        )
        .scalars()
        .all()
    )

    health: list[CollectorHealthOut] = []
    partial_coverage = False
    for cls in DEFAULT_COLLECTORS:
        c_jobs = [j for j in jobs if j.collector_name == cls.collector_name]
        if not c_jobs:
            health.append(CollectorHealthOut(collector_name=cls.collector_name, status="never_run"))
            partial_coverage = True
            continue
        latest = c_jobs[0]
        last_ok = next((j.finished_at or j.collected_at for j in c_jobs if j.status == "ok"), None)
        if latest.status != "ok":
            partial_coverage = True
        health.append(
            CollectorHealthOut(
                collector_name=cls.collector_name,
                status=latest.status,
                last_success_at=last_ok,
                last_run_at=latest.finished_at or latest.collected_at,
                error=latest.error_message,
                api_calls_used=latest.api_calls_used,
            )
        )

    return SyncStatusResponse(
        cloud_account_id=acct.id,
        partial_coverage=partial_coverage,
        collectors=health,
        request_id=get_request_id(request),
    )


@router.get("/{cloud_account_id}/unsupported-services", response_model=UnsupportedServicesResponse)
def get_unsupported_services(
    cloud_account_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> UnsupportedServicesResponse:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")
    return UnsupportedServicesResponse(
        cloud_account_id=acct.id,
        supported_services=[c.collector_name for c in DEFAULT_COLLECTORS],
        unsupported_services=list(UNSUPPORTED_MVP_SERVICES),
        request_id=get_request_id(request),
    )


@router.get("/{cloud_account_id}/metrics/sync")
def get_sync_observability_metrics(
    cloud_account_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> dict:
    """Return per-collector duration, API calls, and error count observability metrics."""
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")
    jobs = (
        db.execute(scoped_select(SyncJob, ctx).where(SyncJob.cloud_account_id == acct.id))
        .scalars()
        .all()
    )
    by_col: dict[str, dict] = {}
    for j in jobs:
        entry = by_col.setdefault(
            j.collector_name,
            {"collector_name": j.collector_name, "runs": 0, "error_count": 0, "total_api_calls": 0, "total_duration_ms": 0.0},
        )
        entry["runs"] += 1
        entry["total_api_calls"] += j.api_calls_used
        if j.status in {"failed", "budget_exceeded", "partial"}:
            entry["error_count"] += 1
        if j.started_at and j.finished_at:
            entry["total_duration_ms"] += max(0.0, (j.finished_at - j.started_at).total_seconds() * 1000.0)
    return {
        "cloud_account_id": acct.id,
        "collectors": list(by_col.values()),
        "request_id": get_request_id(request),
    }
