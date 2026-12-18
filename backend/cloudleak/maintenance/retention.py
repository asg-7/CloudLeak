"""Retention policy enforcement for raw metrics, observations, and superseded billing records."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from cloudleak.config import get_settings
from cloudleak.db.models import CostRecord, MetricSample, ResourceObservation


def enforce_retention_policies(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Delete raw telemetry and superseded billing rows older than configured retention limits."""
    settings = get_settings()
    ts = now or datetime.now(timezone.utc)

    metrics_cutoff = ts - timedelta(days=settings.retention_raw_metrics_days)
    obs_cutoff = ts - timedelta(days=settings.retention_observations_days)
    cost_cutoff = ts - timedelta(days=settings.retention_cost_records_days)

    del_metrics = (
        db.query(MetricSample)
        .filter(MetricSample.collected_at < metrics_cutoff)
        .delete(synchronize_session=False)
    )
    del_obs = (
        db.query(ResourceObservation)
        .filter(ResourceObservation.collected_at < obs_cutoff)
        .delete(synchronize_session=False)
    )
    del_costs = (
        db.query(CostRecord)
        .filter(
            CostRecord.superseded_by.is_not(None),
            CostRecord.collected_at < cost_cutoff,
        )
        .delete(synchronize_session=False)
    )
    db.commit()
    return {
        "deleted_metric_samples": int(del_metrics),
        "deleted_resource_observations": int(del_obs),
        "deleted_superseded_cost_records": int(del_costs),
    }
