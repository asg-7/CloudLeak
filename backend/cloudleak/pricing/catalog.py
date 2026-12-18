"""Versioned, timestamped, traceable pricing catalog ingestion and lookup."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from cloudleak.db.models import PricingCatalog
from cloudleak.db.tenant import TenantContext, scoped_select


@dataclass(frozen=True)
class PriceQuote:
    sku: str
    region: str
    billing_period: str
    unit_price: float
    currency: str
    version: str
    source: str
    source_timestamp: datetime


def ingest_pricing_fixture(
    db: Session,
    ctx: TenantContext,
    fixture_path: Path,
    version_override: str | None = None,
    cloud_account_id: str | None = None,
) -> list[PricingCatalog]:
    """Ingest a versioned pricing catalog JSON document into pricing_catalog."""
    data: dict[str, Any] = json.loads(fixture_path.read_text(encoding="utf-8"))
    version = version_override or data["version"]
    source = data["source"]
    src_ts = datetime.fromisoformat(data["source_timestamp"].replace("Z", "+00:00"))
    currency = data.get("currency", "USD")
    now = datetime.now(timezone.utc)

    rows: list[PricingCatalog] = []
    for entry in data.get("entries", []):
        row = PricingCatalog(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=cloud_account_id,
            sku=entry["sku"],
            provider=entry.get("provider", "aws"),
            region=entry["region"],
            resource_class=entry["resource_class"],
            billing_period=entry["billing_period"],
            unit_price=float(entry["unit_price"]),
            currency=entry.get("currency", currency),
            effective_date=src_ts,
            version=version,
            source=source,
            source_timestamp=src_ts,
            collected_at=now,
        )
        db.add(row)
        rows.append(row)
    db.commit()
    return rows


def get_price(
    db: Session,
    ctx: TenantContext,
    sku: str,
    region: str,
    timestamp: datetime | None = None,
    *,
    expected_currency: str = "USD",
    max_age_days: int | None = None,
    provider: str = "aws",
) -> PriceQuote | None:
    """Return latest traceable PriceQuote for (sku, region) or None on miss/currency-mismatch/stale."""
    stmt = (
        scoped_select(PricingCatalog, ctx)
        .where(
            PricingCatalog.sku == sku,
            PricingCatalog.region == region,
            PricingCatalog.provider == provider,
        )
        .order_by(PricingCatalog.source_timestamp.desc(), PricingCatalog.collected_at.desc())
    )
    rows = db.execute(stmt).scalars().all()
    if timestamp is not None:
        cmp_ts = timestamp.replace(tzinfo=None)
        rows = [r for r in rows if r.effective_date.replace(tzinfo=None) <= cmp_ts]

    if not rows:
        return None

    latest = rows[0]
    if latest.currency != expected_currency:
        return None

    if max_age_days is not None:
        ref = (timestamp or datetime.now(timezone.utc)).replace(tzinfo=None)
        src_naive = latest.source_timestamp.replace(tzinfo=None)
        if (ref - src_naive) > timedelta(days=max_age_days):
            return None

    return PriceQuote(
        sku=latest.sku,
        region=latest.region,
        billing_period=latest.billing_period,
        unit_price=latest.unit_price,
        currency=latest.currency,
        version=latest.version,
        source=latest.source,
        source_timestamp=latest.source_timestamp,
    )
