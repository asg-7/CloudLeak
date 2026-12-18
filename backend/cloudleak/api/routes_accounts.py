"""Sprint 1 Cloud Account Connection & Security Routes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from cloudleak.api.deps import get_aws_probe_backend, get_db, get_request_id, get_tenant_context
from cloudleak.aws.sts_client import AwsProbeBackend
from cloudleak.db.models import AuditEvent, CloudAccount, CloudConnection, ProviderPermission, UsageEvent, Workspace
from cloudleak.db.tenant import TenantContext, get_scoped_or_none, scoped_select
from cloudleak.providers.azure_provider import validate_azure_rbac_roles
from cloudleak.security.crypto import decrypt_json, decrypt_str, encrypt_json, encrypt_str
from cloudleak.security.validation import (
    generate_external_id,
    validate_aws_account_id,
    validate_external_id,
    validate_role_arn,
)

router = APIRouter(prefix="/api/cloud-accounts", tags=["cloud-accounts"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _record_audit(
    db: Session,
    ctx: TenantContext,
    event_type: str,
    request_id: str,
    cloud_account_id: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        AuditEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=cloud_account_id,
            region="global",
            event_type=event_type,
            actor=ctx.actor,
            request_id=request_id,
            details=details or {},
            collected_at=_utcnow(),
            source="cloudleak:api",
        )
    )


class ConnectAWSRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=120)
    account_id: str
    role_arn: str
    external_id: Optional[str] = None

    @field_validator("account_id")
    @classmethod
    def _val_account(cls, v: str) -> str:
        return validate_aws_account_id(v)

    @field_validator("role_arn")
    @classmethod
    def _val_arn(cls, v: str) -> str:
        arn, _ = validate_role_arn(v)
        return arn

    @field_validator("external_id")
    @classmethod
    def _val_ext(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return validate_external_id(v)


class CloudAccountOut(BaseModel):
    id: str
    workspace_id: str
    provider: str
    account_id: str
    display_name: str
    status: str
    is_demo: bool
    external_id: Optional[str] = None
    region: str
    collected_at: datetime
    source: str


class PaginatedCloudAccountsOut(BaseModel):
    items: list[CloudAccountOut]
    total: int
    limit: int
    offset: int
    request_id: str


class PermissionResultOut(BaseModel):
    collector_name: str
    status: str
    missing_actions: list[str]


class TestConnectionOut(BaseModel):
    cloud_account_id: str
    status: str
    assumed_account_id: Optional[str] = None
    permissions: list[PermissionResultOut]
    unsupported_services: list[dict[str, str]]
    error: Optional[str] = None
    request_id: str


class DisconnectOut(BaseModel):
    cloud_account_id: str
    status: str
    revocation_instructions: list[str]
    request_id: str


@router.post("/aws/connect", response_model=CloudAccountOut, status_code=201)
def connect_aws_account(
    payload: ConnectAWSRequest,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> CloudAccountOut:
    ws = get_scoped_or_none(db, Workspace, ctx, ctx.workspace_id)
    if ws and ws.is_demo:
        raise HTTPException(status_code=400, detail="Demo workspaces cannot connect to real AWS accounts.")

    _, arn_account_id = validate_role_arn(payload.role_arn)
    if arn_account_id != payload.account_id:
        raise HTTPException(status_code=400, detail="Role ARN account ID does not match account_id.")

    ext_id = payload.external_id or generate_external_id()
    now = _utcnow()
    acct = CloudAccount(
        id=str(uuid.uuid4()),
        tenant_id=ctx.tenant_id,
        workspace_id=ctx.workspace_id,
        provider="aws",
        account_id=payload.account_id,
        display_name=payload.display_name,
        status="pending",
        is_demo=False,
        region="global",
        collected_at=now,
        source="cloudleak:onboarding",
    )
    conn = CloudConnection(
        id=str(uuid.uuid4()),
        tenant_id=ctx.tenant_id,
        workspace_id=ctx.workspace_id,
        cloud_account_id=acct.id,
        provider="aws",
        role_arn_encrypted=encrypt_str(payload.role_arn),
        external_id=ext_id,
        metadata_encrypted=encrypt_json({"account_id": payload.account_id, "auth_mode": "sts_assume_role"}),
        region="global",
        status="pending",
        collected_at=now,
        source="sts:AssumeRole",
    )
    db.add_all([acct, conn])
    _record_audit(
        db,
        ctx,
        "connection.created",
        get_request_id(request),
        cloud_account_id=acct.id,
        details={"provider": "aws", "account_id": payload.account_id},
    )
    db.commit()
    return CloudAccountOut(
        id=acct.id,
        workspace_id=acct.workspace_id,
        provider=acct.provider,
        account_id=acct.account_id,
        display_name=acct.display_name,
        status=acct.status,
        is_demo=acct.is_demo,
        external_id=ext_id,
        region=acct.region,
        collected_at=acct.collected_at,
        source=acct.source,
    )


class ConnectAzureRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=120)
    subscription_id: str = Field(..., min_length=10, max_length=64)
    azure_tenant_id: str = Field(..., min_length=10, max_length=64)
    client_id: str = Field(..., min_length=10, max_length=64)
    client_secret: str = Field(..., min_length=8, max_length=256)
    rbac_roles: list[str] = Field(default_factory=lambda: ["Reader", "Cost Management Reader"])


@router.post("/azure/connect", response_model=CloudAccountOut, status_code=201)
def connect_azure_account(
    payload: ConnectAzureRequest,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> CloudAccountOut:
    ws = get_scoped_or_none(db, Workspace, ctx, ctx.workspace_id)
    if ws and ws.is_demo:
        raise HTTPException(status_code=400, detail="Demo workspaces cannot connect to real Azure subscriptions.")

    try:
        validate_azure_rbac_roles(payload.rbac_roles)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    now = _utcnow()
    acct = CloudAccount(
        id=str(uuid.uuid4()),
        tenant_id=ctx.tenant_id,
        workspace_id=ctx.workspace_id,
        provider="azure",
        account_id=payload.subscription_id,
        display_name=payload.display_name,
        status="pending",
        is_demo=False,
        region="global",
        collected_at=now,
        source="cloudleak:azure_onboarding",
    )
    conn = CloudConnection(
        id=str(uuid.uuid4()),
        tenant_id=ctx.tenant_id,
        workspace_id=ctx.workspace_id,
        cloud_account_id=acct.id,
        provider="azure",
        role_arn_encrypted=encrypt_str(f"sp://{payload.azure_tenant_id}/{payload.client_id}"),
        external_id=payload.azure_tenant_id,
        metadata_encrypted=encrypt_json(
            {
                "auth_mode": "service_principal",
                "azure_tenant_id": payload.azure_tenant_id,
                "client_id": payload.client_id,
                "client_secret": payload.client_secret,
                "rbac_roles": payload.rbac_roles,
            }
        ),
        region="global",
        status="pending",
        collected_at=now,
        source="azure:ServicePrincipal",
    )
    db.add_all([acct, conn])
    _record_audit(
        db,
        ctx,
        "connection.created",
        get_request_id(request),
        cloud_account_id=acct.id,
        details={"provider": "azure", "subscription_id": payload.subscription_id},
    )
    db.commit()
    return CloudAccountOut(
        id=acct.id,
        workspace_id=acct.workspace_id,
        provider=acct.provider,
        account_id=acct.account_id,
        display_name=acct.display_name,
        status=acct.status,
        is_demo=acct.is_demo,
        external_id=None,  # Never return secrets or client_secret
        region=acct.region,
        collected_at=acct.collected_at,
        source=acct.source,
    )


@router.post("/{cloud_account_id}/test", response_model=TestConnectionOut)
def test_aws_connection(
    cloud_account_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
    probe_backend: AwsProbeBackend = Depends(get_aws_probe_backend),
) -> TestConnectionOut:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")
    conn = (
        db.execute(
            scoped_select(CloudConnection, ctx).where(CloudConnection.cloud_account_id == acct.id)
        )
        .scalars()
        .first()
    )
    if conn is None or conn.status == "revoked" or conn.revoked_at is not None:
        acct.status = "revoked"
        _record_audit(
            db,
            ctx,
            "connection.test_failed",
            get_request_id(request),
            cloud_account_id=acct.id,
            details={"reason": "Connection is revoked"},
        )
        db.commit()
        raise HTTPException(status_code=400, detail="Connection has been revoked. Re-create connection to re-test.")

    role_arn = decrypt_str(conn.role_arn_encrypted)
    now = _utcnow()
    if acct.provider == "azure":
        meta = decrypt_json(conn.metadata_encrypted)
        roles = meta.get("rbac_roles", [])
        try:
            validate_azure_rbac_roles(roles)
            perms = [
                PermissionResultOut(collector_name="azure_inventory", status="OK", missing_actions=[]),
                PermissionResultOut(
                    collector_name="azure_billing",
                    status="OK" if "Cost Management Reader" in roles else "MISSING",
                    missing_actions=[] if "Cost Management Reader" in roles else ["Microsoft.CostManagement/query/read"],
                ),
            ]
            any_missing = any(p.status != "OK" for p in perms)
            acct.status = "failed" if any_missing else "connected"
            conn.status = acct.status
            conn.last_tested_at = now
            _record_audit(db, ctx, "connection.used" if not any_missing else "connection.test_failed", get_request_id(request), cloud_account_id=acct.id, details={"provider": "azure"})
            db.commit()
            return TestConnectionOut(
                cloud_account_id=acct.id,
                status=acct.status,
                assumed_account_id=acct.account_id,
                permissions=perms,
                unsupported_services=[],
                error="Missing Azure Cost Management Reader role." if any_missing else None,
                request_id=get_request_id(request),
            )
        except Exception as exc:
            acct.status = "failed"
            conn.status = "failed"
            _record_audit(db, ctx, "connection.test_failed", get_request_id(request), cloud_account_id=acct.id, details={"error": str(exc)})
            db.commit()
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        result = probe_backend.assume_and_probe(role_arn=role_arn, external_id=conn.external_id)
    except Exception as exc:
        acct.status = "failed"
        conn.status = "failed"
        conn.last_tested_at = now
        _record_audit(
            db,
            ctx,
            "connection.test_failed",
            get_request_id(request),
            cloud_account_id=acct.id,
            details={"error": str(exc)},
        )
        db.add(
            UsageEvent(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=acct.id,
                region="global",
                event_name="connection_test_fail",
                properties={"error": str(exc)},
                collected_at=now,
                source="cloudleak:api",
            )
        )
        db.commit()
        raise HTTPException(status_code=400, detail=f"Connection test failed: {exc}") from exc

    if result.assumed_account_id != acct.account_id:
        acct.status = "failed"
        conn.status = "failed"
        _record_audit(
            db,
            ctx,
            "connection.test_failed",
            get_request_id(request),
            cloud_account_id=acct.id,
            details={"reason": "Account ID mismatch"},
        )
        db.commit()
        raise HTTPException(status_code=400, detail="Assumed AWS account ID does not match registered account_id.")

    # Replace previous permission rows for this account
    db.query(ProviderPermission).filter(
        ProviderPermission.tenant_id == ctx.tenant_id,
        ProviderPermission.cloud_account_id == acct.id,
    ).delete()

    any_missing = False
    for perm in result.permissions:
        if perm.status != "OK":
            any_missing = True
        db.add(
            ProviderPermission(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=acct.id,
                collector_name=perm.collector_name,
                region="global",
                status=perm.status,
                missing_actions=perm.missing_actions,
                checked_at=now,
                collected_at=now,
                source="iam:Verify",
            )
        )

    acct.status = "failed" if any_missing else "connected"
    conn.status = acct.status
    conn.last_tested_at = now
    _record_audit(
        db,
        ctx,
        "connection.test_failed" if any_missing else "connection.used",
        get_request_id(request),
        cloud_account_id=acct.id,
        details={"status": acct.status, "attempts": result.attempts},
    )
    if any_missing:
        db.add(
            UsageEvent(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=acct.id,
                region="global",
                event_name="connection_test_fail",
                properties={"reason": "missing_permissions"},
                collected_at=now,
                source="cloudleak:api",
            )
        )
    else:
        db.add_all(
            [
                UsageEvent(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=acct.id,
                    region="global",
                    event_name="connection_test_pass",
                    properties={"provider": acct.provider},
                    collected_at=now,
                    source="cloudleak:api",
                ),
                UsageEvent(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=acct.id,
                    region="global",
                    event_name="account_connected",
                    properties={"provider": acct.provider},
                    collected_at=now,
                    source="cloudleak:api",
                ),
            ]
        )
    db.commit()

    return TestConnectionOut(
        cloud_account_id=acct.id,
        status=acct.status,
        assumed_account_id=result.assumed_account_id,
        permissions=[
            PermissionResultOut(
                collector_name=p.collector_name,
                status=p.status,
                missing_actions=p.missing_actions,
            )
            for p in result.permissions
        ],
        unsupported_services=result.unsupported_services,
        error="One or more required read-only permissions are missing." if any_missing else None,
        request_id=get_request_id(request),
    )


@router.get("", response_model=PaginatedCloudAccountsOut)
def list_cloud_accounts(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> PaginatedCloudAccountsOut:
    base_stmt = scoped_select(CloudAccount, ctx)
    all_rows = db.execute(base_stmt).scalars().all()
    page = all_rows[offset : offset + limit]
    return PaginatedCloudAccountsOut(
        items=[
            CloudAccountOut(
                id=a.id,
                workspace_id=a.workspace_id,
                provider=a.provider,
                account_id=a.account_id,
                display_name=a.display_name,
                status=a.status,
                is_demo=a.is_demo,
                external_id=None,  # Never re-expose connection secrets/tokens on list
                region=a.region,
                collected_at=a.collected_at,
                source=a.source,
            )
            for a in page
        ],
        total=len(all_rows),
        limit=limit,
        offset=offset,
        request_id=get_request_id(request),
    )


@router.delete("/{cloud_account_id}", response_model=DisconnectOut)
def disconnect_cloud_account(
    cloud_account_id: str,
    request: Request,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> DisconnectOut:
    acct = get_scoped_or_none(db, CloudAccount, ctx, cloud_account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Cloud account not found")

    now = _utcnow()
    acct.status = "revoked"
    conns = db.execute(scoped_select(CloudConnection, ctx).where(CloudConnection.cloud_account_id == acct.id)).scalars().all()
    for conn in conns:
        conn.status = "revoked"
        conn.revoked_at = now
        conn.metadata_encrypted = ""

    _record_audit(
        db,
        ctx,
        "connection.revoked",
        get_request_id(request),
        cloud_account_id=acct.id,
        details={"account_id": acct.account_id},
    )
    db.commit()

    return DisconnectOut(
        cloud_account_id=acct.id,
        status="revoked",
        revocation_instructions=[
            "Open the AWS IAM Console -> Roles -> select the CloudLeak read-only role.",
            "Remove the CloudLeak trust relationship statement (or delete the role).",
            "Detach the CloudLeakReadOnlyInventory, Billing, and Metrics policies.",
        ],
        request_id=get_request_id(request),
    )
