"""Demo workspace bootstrap endpoint (zero AWS credentials, zero network calls)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cloudleak.api.deps import get_db, get_request_id
from cloudleak.cli.seed_demo import seed_demo_workspace
from cloudleak.db.base import Base
from cloudleak.db.models import CloudAccount

router = APIRouter(prefix="/api/demo", tags=["demo"])


class DemoBootstrapOut(BaseModel):
    tenant_id: str
    workspace_id: str
    cloud_account_id: str
    display_name: str
    is_demo: bool
    request_id: str


@router.post("/bootstrap", response_model=DemoBootstrapOut)
def bootstrap_demo_workspace(
    request: Request,
    full: bool = False,
    db: Session = Depends(get_db),
) -> DemoBootstrapOut:
    """Idempotently initialize schema and synthetic demo workspace without AWS calls."""
    Base.metadata.create_all(bind=request.app.state.engine)
    seed_demo_workspace(db, workspace_id="demo", full=full)
    acct = db.query(CloudAccount).filter_by(workspace_id="demo").first()
    return DemoBootstrapOut(
        tenant_id="demo",
        workspace_id="demo",
        cloud_account_id=acct.id if acct else "demo-aws-1",
        display_name=acct.display_name if acct else "Acme Sandbox (Demo)",
        is_demo=True,
        request_id=get_request_id(request),
    )
