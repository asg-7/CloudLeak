"""Deterministic rule harness for CloudLeak waste-review candidates."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Sequence

from sqlalchemy.orm import Session

from cloudleak.db.models import (
    CloudAccount,
    Finding,
    FindingEvidence,
    FindingStatusEvent,
    MetricSample,
    PricingCatalog,
    Resource,
    UsageEvent,
)
from cloudleak.db.tenant import TenantContext, scoped_select
from cloudleak.types import ConfidenceCategory


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


FORBIDDEN_PHRASES = ("waste confirmed", "safe to delete", "guaranteed savings", "realised savings")


@dataclass
class EvidenceRecord:
    metric_name: str
    window: str
    threshold: str
    observed_value: str
    sample_count: int
    source: str


@dataclass
class EmittedFinding:
    resource_id: str | None
    region: str
    rule_id: str
    rule_version: str
    title: str
    confidence_category: ConfidenceCategory
    estimated_monthly_cost: float | None
    cost_basis_note: str
    explanation: str
    recommended_investigation: str
    caveats: list[str]
    evidence: list[EvidenceRecord] = field(default_factory=list)
    source: str = "cloudleak:rules"


class BaseDetectionRule(ABC):
    """Base class for deterministic, explainable, non-LLM detection rules."""

    rule_id: str
    rule_version: str
    observation_window_days: int = 14
    input_metrics: tuple[str, ...] = ()
    default_caveats: tuple[str, ...] = ()

    @abstractmethod
    def evaluate(
        self,
        db: Session,
        ctx: TenantContext,
        cloud_account: CloudAccount,
        resources: Sequence[Resource],
        metrics_by_resource: dict[str, list[MetricSample]],
        now: datetime,
    ) -> list[EmittedFinding]:
        """Evaluate resources deterministically and return review candidates."""


def lookup_catalog_monthly_cost(
    db: Session,
    ctx: TenantContext,
    sku: str,
    region: str,
) -> tuple[float | None, str]:
    """Traceable pricing lookup for rules; returns (monthly_cost, cost_basis_note)."""
    row = (
        db.execute(
            scoped_select(PricingCatalog, ctx)
            .where(PricingCatalog.sku == sku, PricingCatalog.region == region)
            .order_by(PricingCatalog.source_timestamp.desc())
        )
        .scalars()
        .first()
    )
    if row is None:
        return None, "not available"
    monthly = row.unit_price * 730.0 if row.billing_period == "hourly" else row.unit_price
    return round(monthly, 4), f"pricing_catalog v{row.version} ({row.source})"


def run_rules_engine(
    db: Session,
    ctx: TenantContext,
    cloud_account: CloudAccount,
    rules: Sequence[BaseDetectionRule],
    now: datetime | None = None,
) -> list[Finding]:
    """Execute deterministic rules and persist findings + evidence + initial status event."""
    ts = now or _utcnow()
    resources = (
        db.execute(
            scoped_select(Resource, ctx).where(
                Resource.cloud_account_id == cloud_account.id,
                Resource.is_deleted == False,  # noqa: E712
            )
        )
        .scalars()
        .all()
    )
    metrics = (
        db.execute(
            scoped_select(MetricSample, ctx).where(MetricSample.cloud_account_id == cloud_account.id)
        )
        .scalars()
        .all()
    )
    metrics_by_res: dict[str, list[MetricSample]] = {}
    for m in metrics:
        metrics_by_res.setdefault(m.resource_id, []).append(m)

    persisted: list[Finding] = []
    for rule in rules:
        emitted = rule.evaluate(db, ctx, cloud_account, resources, metrics_by_res, ts)
        for item in emitted:
            lower_text = (item.title + " " + item.explanation + " " + item.recommended_investigation).lower()
            for bad in FORBIDDEN_PHRASES:
                if bad in lower_text:
                    raise ValueError(f"Forbidden phrase '{bad}' detected in rule {rule.rule_id}")
            if not item.evidence:
                raise ValueError(f"Rule {rule.rule_id} emitted finding without evidence rows")

            f_row = Finding(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=cloud_account.id,
                resource_id=item.resource_id,
                region=item.region,
                rule_id=item.rule_id,
                rule_version=item.rule_version,
                title=item.title,
                status="open",
                confidence_category=item.confidence_category,
                estimated_monthly_cost=item.estimated_monthly_cost,
                cost_basis_note=item.cost_basis_note,
                explanation=item.explanation,
                recommended_investigation=item.recommended_investigation,
                caveats=item.caveats,
                collected_at=ts,
                source=item.source,
            )
            db.add(f_row)
            db.flush()

            for ev in item.evidence:
                db.add(
                    FindingEvidence(
                        id=str(uuid.uuid4()),
                        tenant_id=ctx.tenant_id,
                        workspace_id=ctx.workspace_id,
                        cloud_account_id=cloud_account.id,
                        finding_id=f_row.id,
                        region=item.region,
                        metric_name=ev.metric_name,
                        window=ev.window,
                        threshold=ev.threshold,
                        observed_value=ev.observed_value,
                        sample_count=ev.sample_count,
                        collected_at=ts,
                        source=ev.source,
                    )
                )

            db.add(
                FindingStatusEvent(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=cloud_account.id,
                    finding_id=f_row.id,
                    region=item.region,
                    from_status=None,
                    to_status="open",
                    reason=None,
                    note="Initial deterministic rule evaluation",
                    actor="system",
                    collected_at=ts,
                    source=item.source,
                )
            )
            db.add(
                UsageEvent(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=cloud_account.id,
                    region=item.region,
                    event_name="finding_generated",
                    properties={"finding_id": f_row.id, "rule_id": f_row.rule_id},
                    collected_at=ts,
                    source="cloudleak:rules",
                )
            )
            persisted.append(f_row)

    db.commit()
    return persisted
