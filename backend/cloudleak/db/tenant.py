"""Tenant isolation helpers enforcing tenant_id on every query path."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Type, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

T = TypeVar("T")


class TenantIsolationError(PermissionError):
    """Raised when a cross-tenant access or missing tenant boundary is detected."""


@dataclass(frozen=True)
class TenantContext:
    """Explicit tenant/workspace execution context."""

    tenant_id: str
    workspace_id: str
    actor: str = "system"

    def __post_init__(self) -> None:
        if not self.tenant_id or not self.tenant_id.strip():
            raise TenantIsolationError("tenant_id is required for all database access")
        if not self.workspace_id or not self.workspace_id.strip():
            raise TenantIsolationError("workspace_id is required for all database access")


def scoped_select(model: Type[T], ctx: TenantContext) -> Select[tuple[T]]:
    """Build a SELECT statement strictly filtered by tenant_id (and workspace_id if present)."""
    stmt = select(model).where(getattr(model, "tenant_id") == ctx.tenant_id)
    if hasattr(model, "workspace_id"):
        stmt = stmt.where(getattr(model, "workspace_id") == ctx.workspace_id)
    return stmt


def get_scoped_or_none(session: Session, model: Type[T], ctx: TenantContext, record_id: str) -> T | None:
    """Fetch a single record by primary key strictly within the caller's tenant."""
    stmt = scoped_select(model, ctx).where(getattr(model, "id") == record_id)
    return session.execute(stmt).scalar_one_or_none()
