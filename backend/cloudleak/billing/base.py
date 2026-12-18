"""Pluggable BillingSource interface and append-and-supersede ingestion service."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from cloudleak.db.models import BillingImport, CloudAccount, CostRecord, UsageEvent
from cloudleak.db.tenant import TenantContext, scoped_select
from cloudleak.types import AllocationQuality, CostBasis


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class BillingLineItem:
    billing_period_start: datetime
    billing_period_end: datetime
    service: str
    region: str
    usage_type: str
    linked_account: str
    amount: float
    currency: str
    cost_basis: CostBasis
    tags: dict[str, str]
    source: str


class BillingSource(ABC):
    """Abstract billing source so Cost Explorer, CUR, and Azure Cost Management plug in cleanly."""

    source_name: str

    @abstractmethod
    def fetch_cost_records(
        self,
        account_id: str,
        period_start: datetime,
        period_end: datetime,
        cost_basis: CostBasis = "unblended",
    ) -> tuple[list[BillingLineItem], str]:
        """Fetch normalized billing line items and a raw_reference string."""


def classify_allocation_quality(item: BillingLineItem) -> AllocationQuality:
    """Flag unattributed shared costs honestly per FR-04."""
    has_tags = bool(item.tags)
    has_linked = bool(item.linked_account.strip())
    has_usage = bool(item.usage_type.strip())
    if not has_tags and not has_linked and not has_usage:
        return "unattributed"
    if has_tags and has_linked:
        return "attributed"
    return "partial"


def ingest_billing_period(
    db: Session,
    ctx: TenantContext,
    cloud_account: CloudAccount,
    billing_source: BillingSource,
    period_start: datetime,
    period_end: datetime,
    cost_basis: CostBasis = "unblended",
    imported_at: datetime | None = None,
) -> BillingImport:
    """Ingest billing data idempotently with append-and-supersede late-correction handling."""
    ts = imported_at or _utcnow()
    items, raw_ref = billing_source.fetch_cost_records(
        account_id=cloud_account.account_id,
        period_start=period_start,
        period_end=period_end,
        cost_basis=cost_basis,
    )

    currencies = {i.currency for i in items}
    if len(currencies) > 1:
        raise ValueError(f"Mixed currencies in single billing import not supported without FX table: {sorted(currencies)}")

    imp = BillingImport(
        id=str(uuid.uuid4()),
        tenant_id=ctx.tenant_id,
        workspace_id=ctx.workspace_id,
        cloud_account_id=cloud_account.id,
        region="global",
        billing_period_start=period_start,
        billing_period_end=period_end,
        source=billing_source.source_name,
        raw_reference=raw_ref,
        status="completed",
        imported_at=ts,
        collected_at=ts,
    )
    db.add(imp)
    db.flush()

    # Load currently active (non-superseded) records for this account
    active_existing = (
        db.execute(
            scoped_select(CostRecord, ctx).where(
                CostRecord.cloud_account_id == cloud_account.id,
                CostRecord.superseded_by.is_(None),
            )
        )
        .scalars()
        .all()
    )

    def _dim_key(
        p_start: datetime,
        p_end: datetime,
        service: str,
        region: str,
        usage_type: str,
        linked_account: str,
        basis: str,
        tags: dict[str, Any],
    ) -> tuple:
        norm_start = p_start.replace(tzinfo=None)
        norm_end = p_end.replace(tzinfo=None)
        return (
            norm_start.isoformat(),
            norm_end.isoformat(),
            service,
            region,
            usage_type,
            linked_account,
            basis,
            tuple(sorted((tags or {}).items())),
        )

    existing_by_key: dict[tuple, CostRecord] = {
        _dim_key(
            r.billing_period_start,
            r.billing_period_end,
            r.service,
            r.region,
            r.usage_type,
            r.linked_account,
            r.cost_basis,
            r.tags,
        ): r
        for r in active_existing
    }

    for item in items:
        key = _dim_key(
            item.billing_period_start,
            item.billing_period_end,
            item.service,
            item.region,
            item.usage_type,
            item.linked_account,
            item.cost_basis,
            item.tags,
        )
        prev = existing_by_key.get(key)
        quality = classify_allocation_quality(item)

        if prev is not None:
            if abs(prev.amount - item.amount) < 1e-9 and prev.currency == item.currency:
                # Exact re-import of identical record -> idempotent no-op (never double-count)
                continue
            # Late billing correction: INSERT new row and mark previous superseded_by = new_id
            new_id = str(uuid.uuid4())
            new_row = CostRecord(
                id=new_id,
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=cloud_account.id,
                billing_import_id=imp.id,
                billing_period_start=item.billing_period_start,
                billing_period_end=item.billing_period_end,
                service=item.service,
                region=item.region,
                usage_type=item.usage_type,
                linked_account=item.linked_account,
                amount=item.amount,
                currency=item.currency,
                cost_basis=item.cost_basis,
                tags=item.tags,
                allocation_quality=quality,
                superseded_by=None,
                imported_at=ts,
                collected_at=ts,
                source=item.source,
            )
            db.add(new_row)
            prev.superseded_by = new_id
            existing_by_key[key] = new_row
        else:
            new_row = CostRecord(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=cloud_account.id,
                billing_import_id=imp.id,
                billing_period_start=item.billing_period_start,
                billing_period_end=item.billing_period_end,
                service=item.service,
                region=item.region,
                usage_type=item.usage_type,
                linked_account=item.linked_account,
                amount=item.amount,
                currency=item.currency,
                cost_basis=item.cost_basis,
                tags=item.tags,
                allocation_quality=quality,
                superseded_by=None,
                imported_at=ts,
                collected_at=ts,
                source=item.source,
            )
            db.add(new_row)
            existing_by_key[key] = new_row

    db.add(
        UsageEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=cloud_account.id,
            region="global",
            event_name="billing_import_completed",
            properties={"billing_import_id": imp.id, "source": billing_source.source_name},
            collected_at=ts,
            source="cloudleak:billing",
        )
    )
    db.commit()
    return imp
