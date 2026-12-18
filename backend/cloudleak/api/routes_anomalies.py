"""Sprint 9 Cost Anomaly Detection API Route."""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cloudleak.anomaly.detector import detect_and_store_anomalies
from cloudleak.api.deps import get_db, get_request_id, get_tenant_context
from cloudleak.db.models import CloudAccount
from cloudleak.db.tenant import TenantContext, get_scoped_or_none

router = APIRouter(prefix="/api/accounts", tags=["anomalies"])


class AnomalyItemOut(BaseModel):
    observed_amount: float
    expected_range_low: float
    expected_range_high: float
    deviation_pct: float
    period_start: date
    period_end: date
    service: str
    region: str
    data_completeness: str
    is_anomaly: bool


class AnomaliesResponse(BaseModel):
    cloud_account_id: str
    anomaly_count: int
    items: list[AnomalyItemOut]
    request_id: str


@router.get("/{cloud_account_id}/anomalies", response_model=AnomaliesResponse)
def get_account_anomalies(
    cloud_account_id: str,
    request: Request,
    accruing_date: Optional[date] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> AnomaliesResponse:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")

    evals, _ = detect_and_store_anomalies(db, ctx, acct, accruing_date=accruing_date)
    anomalies_only = [e for e in evals if e.is_anomaly]
    return AnomaliesResponse(
        cloud_account_id=acct.id,
        anomaly_count=len(anomalies_only),
        items=[
            AnomalyItemOut(
                observed_amount=e.observed_amount,
                expected_range_low=e.expected_range_low,
                expected_range_high=e.expected_range_high,
                deviation_pct=e.deviation_pct,
                period_start=e.period_start,
                period_end=e.period_end,
                service=e.service,
                region=e.region,
                data_completeness=e.data_completeness,
                is_anomaly=e.is_anomaly,
            )
            for e in evals
        ],
        request_id=get_request_id(request),
    )
