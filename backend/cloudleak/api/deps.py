"""FastAPI dependencies for tenant context, database sessions, and AWS probe backend."""

from __future__ import annotations

from typing import Generator

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from cloudleak.aws.sts_client import AwsProbeBackend, Boto3AwsProbeBackend
from cloudleak.db.models import Workspace
from cloudleak.db.tenant import TenantContext, TenantIsolationError


def get_db(request: Request) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session from app.state.session_factory."""
    session_factory = request.app.state.session_factory
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def get_tenant_context(
    request: Request,
    x_tenant_id: str = Header(..., alias="X-Tenant-Id"),
    x_workspace_id: str = Header(..., alias="X-Workspace-Id"),
    x_actor: str = Header("operator", alias="X-Actor"),
    db: Session = Depends(get_db),
) -> TenantContext:
    """Resolve and validate the caller's tenant and workspace boundary."""
    try:
        ctx = TenantContext(tenant_id=x_tenant_id, workspace_id=x_workspace_id, actor=x_actor)
    except TenantIsolationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    ws = (
        db.query(Workspace)
        .filter(Workspace.id == ctx.workspace_id, Workspace.tenant_id == ctx.tenant_id)
        .one_or_none()
    )
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found for tenant")
    return ctx


def get_aws_probe_backend(request: Request) -> AwsProbeBackend:
    """Return configured AWS probe backend (real boto3 or test fixture override)."""
    backend = getattr(request.app.state, "aws_probe_backend", None)
    return backend or Boto3AwsProbeBackend()


def get_request_id(request: Request) -> str:
    """Return current X-Request-Id."""
    return getattr(request.state, "request_id", "")
