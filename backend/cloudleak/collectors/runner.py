"""Bounded-concurrency collector sync runner with deterministic upsert & N-miss deletion."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Sequence

from sqlalchemy.orm import Session

from cloudleak.collectors.base import (
    BaseCollector,
    CollectedRelationship,
    CollectedResource,
    CollectorClientProvider,
    CollectorResult,
)
from cloudleak.config import get_settings
from cloudleak.db.models import (
    CloudAccount,
    Resource,
    ResourceObservation,
    ResourceRelationship,
    SyncJob,
)
from cloudleak.db.tenant import TenantContext, scoped_select


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _upsert_collector_output(
    db: Session,
    ctx: TenantContext,
    cloud_account: CloudAccount,
    collector: BaseCollector,
    result: CollectorResult,
    idempotency_key: str,
    started_at: datetime,
    finished_at: datetime,
    missing_threshold: int,
) -> SyncJob:
    job = SyncJob(
        id=str(uuid.uuid4()),
        tenant_id=ctx.tenant_id,
        workspace_id=ctx.workspace_id,
        cloud_account_id=cloud_account.id,
        idempotency_key=idempotency_key,
        collector_name=collector.collector_name,
        region=result.region,
        status=result.status,
        api_calls_used=result.api_calls_used,
        error_message=result.error_message,
        started_at=started_at,
        finished_at=finished_at,
        collected_at=finished_at,
        source=collector.source_api,
    )
    db.add(job)

    # Critical safety invariant: a failed or budget-exceeded collector must NEVER erase
    # or increment missed_observations on previously valid inventory.
    if result.status in {"failed"}:
        return job

    seen_keys: set[tuple[str, str, str, str, str]] = set()
    resource_id_by_key: dict[tuple[str, str, str, str, str], str] = {}

    for item in result.resources:
        ident = (item.provider, item.account_id, item.region, item.resource_type, item.native_id)
        seen_keys.add(ident)
        existing = (
            db.execute(
                scoped_select(Resource, ctx).where(
                    Resource.provider == item.provider,
                    Resource.account_id == item.account_id,
                    Resource.region == item.region,
                    Resource.resource_type == item.resource_type,
                    Resource.native_id == item.native_id,
                )
            )
            .scalars()
            .first()
        )

        if existing is None:
            res_row = Resource(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=cloud_account.id,
                provider=item.provider,
                account_id=item.account_id,
                region=item.region,
                resource_type=item.resource_type,
                native_id=item.native_id,
                arn=item.arn,
                name=item.name,
                state=item.state,
                tags=item.tags,
                native_payload=item.native_payload,
                missed_observations=0,
                is_deleted=False,
                first_observed_at=item.collected_at,
                last_observed_at=item.collected_at,
                collected_at=item.collected_at,
                source=item.source,
            )
            db.add(res_row)
            db.flush()
            resource_id_by_key[ident] = res_row.id
            db.add(
                ResourceObservation(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=cloud_account.id,
                    resource_id=res_row.id,
                    region=item.region,
                    state=item.state,
                    attributes={"tags": item.tags, "native_payload": item.native_payload},
                    collected_at=item.collected_at,
                    source=item.source,
                )
            )
        else:
            changed = (
                existing.state != item.state
                or existing.tags != item.tags
                or existing.native_payload != item.native_payload
                or existing.name != item.name
                or existing.is_deleted
                or existing.missed_observations != 0
            )
            existing.arn = item.arn
            existing.name = item.name
            existing.state = item.state
            existing.tags = item.tags
            existing.native_payload = item.native_payload
            existing.missed_observations = 0
            existing.is_deleted = False
            if changed:
                existing.last_observed_at = item.collected_at
                existing.collected_at = item.collected_at
                db.add(
                    ResourceObservation(
                        id=str(uuid.uuid4()),
                        tenant_id=ctx.tenant_id,
                        workspace_id=ctx.workspace_id,
                        cloud_account_id=cloud_account.id,
                        resource_id=existing.id,
                        region=item.region,
                        state=item.state,
                        attributes={"tags": item.tags, "native_payload": item.native_payload},
                        collected_at=item.collected_at,
                        source=item.source,
                    )
                )
            resource_id_by_key[ident] = existing.id

    # Only when the collector succeeded cleanly ('ok') do we increment missed_observations
    # for resources of this collector's managed_resource_types that were absent.
    if result.status == "ok":
        existing_managed = (
            db.execute(
                scoped_select(Resource, ctx).where(
                    Resource.cloud_account_id == cloud_account.id,
                    Resource.resource_type.in_(collector.managed_resource_types),
                    Resource.is_deleted == False,  # noqa: E712
                )
            )
            .scalars()
            .all()
        )
        for existing in existing_managed:
            ident = (
                existing.provider,
                existing.account_id,
                existing.region,
                existing.resource_type,
                existing.native_id,
            )
            if ident not in seen_keys:
                existing.missed_observations += 1
                if existing.missed_observations >= missing_threshold:
                    existing.is_deleted = True

    # Persist relationships whose endpoints exist in this account
    all_acct_resources = (
        db.execute(scoped_select(Resource, ctx).where(Resource.cloud_account_id == cloud_account.id))
        .scalars()
        .all()
    )
    for r in all_acct_resources:
        resource_id_by_key[(r.provider, r.account_id, r.region, r.resource_type, r.native_id)] = r.id

    for rel in result.relationships:
        src_id = resource_id_by_key.get(rel.source_resource_key)
        tgt_id = resource_id_by_key.get(rel.target_resource_key)
        if not src_id or not tgt_id:
            continue
        existing_rel = (
            db.execute(
                scoped_select(ResourceRelationship, ctx).where(
                    ResourceRelationship.source_resource_id == src_id,
                    ResourceRelationship.target_resource_id == tgt_id,
                    ResourceRelationship.edge_type == rel.edge_type,
                )
            )
            .scalars()
            .first()
        )
        if existing_rel is None:
            db.add(
                ResourceRelationship(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=cloud_account.id,
                    source_resource_id=src_id,
                    target_resource_id=tgt_id,
                    edge_type=rel.edge_type,
                    source_api=rel.source_api,
                    region=rel.region,
                    collected_at=rel.collected_at,
                    source=rel.source_api,
                )
            )

    return job


def run_sync(
    db: Session,
    ctx: TenantContext,
    cloud_account: CloudAccount,
    collectors: Sequence[BaseCollector],
    client: CollectorClientProvider,
    regions: list[str],
    idempotency_key: str,
    collected_at: datetime | None = None,
    max_concurrency: int | None = None,
    api_budget: int | None = None,
    missing_threshold: int | None = None,
) -> list[SyncJob]:
    """Run collectors with bounded concurrency and persist idempotent inventory updates."""
    settings = get_settings()
    concurrency = max(1, max_concurrency or settings.sync_max_concurrency)
    budget = api_budget if api_budget is not None else settings.sync_api_budget
    threshold = missing_threshold or settings.sync_missing_threshold
    ts = collected_at or _utcnow()

    # Check idempotency: if a sync with this key already completed for this account, return existing jobs
    existing_jobs = (
        db.execute(
            scoped_select(SyncJob, ctx).where(
                SyncJob.cloud_account_id == cloud_account.id,
                SyncJob.idempotency_key == idempotency_key,
            )
        )
        .scalars()
        .all()
    )
    if existing_jobs:
        return list(existing_jobs)

    per_collector_budget = max(1, budget // max(1, len(collectors)))
    results: list[tuple[BaseCollector, CollectorResult, datetime, datetime]] = []

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        future_map = {}
        for col in collectors:
            s_at = ts
            fut = pool.submit(col.execute, cloud_account.account_id, regions, client, ts, per_collector_budget)
            future_map[fut] = (col, s_at)

        for fut in as_completed(future_map):
            col, s_at = future_map[fut]
            res = fut.result()
            results.append((col, res, s_at, ts))

    # Deterministic ordering before DB writes
    results.sort(key=lambda pair: pair[0].collector_name)
    jobs: list[SyncJob] = []
    for col, res, s_at, f_at in results:
        job = _upsert_collector_output(
            db=db,
            ctx=ctx,
            cloud_account=cloud_account,
            collector=col,
            result=res,
            idempotency_key=idempotency_key,
            started_at=s_at,
            finished_at=f_at,
            missing_threshold=threshold,
        )
        jobs.append(job)

    db.commit()
    return jobs
