"""CloudWatch metrics collector for bounded compute utilization telemetry."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from cloudleak.aws.sts_client import run_with_backoff
from cloudleak.collectors.base import CollectorClientProvider
from cloudleak.config import get_settings
from cloudleak.db.models import CloudAccount, MetricSample, Resource
from cloudleak.db.tenant import TenantContext, scoped_select


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def collect_ec2_metrics(
    db: Session,
    ctx: TenantContext,
    cloud_account: CloudAccount,
    client: CollectorClientProvider,
    window_days: int | None = None,
    collected_at: datetime | None = None,
) -> list[MetricSample]:
    """Collect bounded CPUUtilization, NetworkIn, NetworkOut, and explicit memory_available status."""
    settings = get_settings()
    days = window_days or settings.metrics_window_days
    now = collected_at or _utcnow()
    win_start = now - timedelta(days=days)

    ec2_resources = (
        db.execute(
            scoped_select(Resource, ctx).where(
                Resource.cloud_account_id == cloud_account.id,
                Resource.resource_type == "ec2_instance",
                Resource.is_deleted == False,  # noqa: E712
            )
        )
        .scalars()
        .all()
    )

    samples: list[MetricSample] = []
    for res in ec2_resources:
        resp, _ = run_with_backoff(
            lambda r=res: client.call(
                "cloudwatch",
                "GetMetricData",
                r.region,
                InstanceId=r.native_id,
                WindowDays=days,
            ),
            base_delay=0.001,
        )
        # Check optional CloudWatch Agent memory metric availability
        cw_agent_resp, _ = run_with_backoff(
            lambda r=res: client.call(
                "cloudwatch",
                "ListMetrics",
                r.region,
                Namespace="CWAgent",
                InstanceId=r.native_id,
            ),
            base_delay=0.001,
        )
        agent_metrics = cw_agent_resp.get("Metrics", [])
        mem_available = any(m.get("MetricName") == "mem_used_percent" for m in agent_metrics)

        metric_results = resp.get("MetricDataResults", [])
        # Support per-instance keyed fixture dictionaries cleanly
        if res.native_id in resp and isinstance(resp[res.native_id], dict):
            metric_results = resp[res.native_id].get("MetricDataResults", [])

        for m in metric_results:
            m_name = m["MetricName"]
            if m_name not in {"CPUUtilization", "NetworkIn", "NetworkOut", "mem_used_percent"}:
                continue
            sample = MetricSample(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=cloud_account.id,
                resource_id=res.id,
                region=res.region,
                metric_name=m_name,
                stat_type=m.get("Stat", "p95"),
                value=m.get("Value"),
                unit=m.get("Unit", "None"),
                window_start=win_start,
                window_end=now,
                memory_available=mem_available,
                collected_at=now,
                source="cloudwatch:GetMetricData",
            )
            db.add(sample)
            samples.append(sample)

        # Even if no metric points came back, record explicit memory_available=False marker if missing
        if not metric_results:
            marker = MetricSample(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=cloud_account.id,
                resource_id=res.id,
                region=res.region,
                metric_name="CPUUtilization",
                stat_type="p95",
                value=None,
                unit="Percent",
                window_start=win_start,
                window_end=now,
                memory_available=mem_available,
                collected_at=now,
                source="cloudwatch:GetMetricData",
            )
            db.add(marker)
            samples.append(marker)

    db.commit()
    return samples
