"""Sprint 12 Optional AI Explanation API Route."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cloudleak.ai.explain import ExplanationContractViolation, explain_record
from cloudleak.api.deps import get_db, get_request_id, get_tenant_context
from cloudleak.db.tenant import TenantContext

router = APIRouter(prefix="/api/ai", tags=["ai"])


class ExplainRequest(BaseModel):
    payload: dict[str, Any]


class ExplainResponse(BaseModel):
    enabled: bool
    explanation: Optional[str] = None
    message: str
    request_id: str


@router.post("/explain", response_model=ExplainResponse)
def explain_endpoint(
    body: ExplainRequest,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> ExplainResponse:
    llm_fn = getattr(request.app.state, "ai_llm_callable", None)
    try:
        res = explain_record(
            db,
            ctx,
            body.payload,
            llm_callable=llm_fn,
            request_id=get_request_id(request),
        )
    except ExplanationContractViolation as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ExplainResponse(**res, request_id=get_request_id(request))
