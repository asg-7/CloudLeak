"""Rule 2: Unattached EBS volume review candidate."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Sequence

from sqlalchemy.orm import Session

from cloudleak.db.models import CloudAccount, MetricSample, Resource
from cloudleak.db.tenant import TenantContext
from cloudleak.rules.base import (
    BaseDetectionRule,
    EmittedFinding,
    EvidenceRecord,
    lookup_catalog_monthly_cost,
)


def _parse_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


class UnattachedEBSRule(BaseDetectionRule):
    """Identify EBS volumes in 'available' state older than threshold without recent snapshots."""

    rule_id = "unattached_ebs"
    rule_version = "1.0.0"
    observation_window_days = 14
    input_metrics = ("ebs_attachment_state",)

    def __init__(self, min_age_days: int = 14, recent_snapshot_days: int = 7) -> None:
        self.min_age_days = min_age_days
        self.recent_snapshot_days = recent_snapshot_days

    def evaluate(
        self,
        db: Session,
        ctx: TenantContext,
        cloud_account: CloudAccount,
        resources: Sequence[Resource],
        metrics_by_resource: dict[str, list[MetricSample]],
        now: datetime,
    ) -> list[EmittedFinding]:
        # Build snapshot lookup by volume_id
        snaps_by_vol: dict[str, list[datetime]] = {}
        for r in resources:
            if r.resource_type == "ebs_snapshot":
                payload = r.native_payload or {}
                vol_id = payload.get("volume_id")
                st = _parse_dt(payload.get("start_time"))
                if vol_id and st:
                    snaps_by_vol.setdefault(vol_id, []).append(st)

        findings: list[EmittedFinding] = []
        for res in resources:
            if res.resource_type != "ebs_volume" or res.state != "available":
                continue

            payload = res.native_payload or {}
            created = _parse_dt(payload.get("create_time")) or res.first_observed_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            age_days = (now - created).days
            if age_days < self.min_age_days:
                continue

            # Check if a recent snapshot implies active retention management
            recent_snaps = [
                dt for dt in snaps_by_vol.get(res.native_id, [])
                if (now - dt).days <= self.recent_snapshot_days
            ]
            if recent_snaps:
                continue

            size_gb = float(payload.get("size_gb") or 0)
            vol_type = str(payload.get("volume_type") or "gp3")
            unit_gb_price, cost_note = lookup_catalog_monthly_cost(db, ctx, f"ebs:{vol_type}", res.region)
            est_cost = round(unit_gb_price * size_gb, 4) if unit_gb_price is not None else None

            findings.append(
                EmittedFinding(
                    resource_id=res.id,
                    region=res.region,
                    rule_id=self.rule_id,
                    rule_version=self.rule_version,
                    title=f"Review candidate: unattached EBS volume {res.native_id} ({int(size_gb)} GB {vol_type})",
                    confidence_category="high",
                    estimated_monthly_cost=est_cost,
                    cost_basis_note=cost_note if est_cost is not None else "not available",
                    explanation=(
                        f"Volume {res.native_id} has been in 'available' (unattached) state for ~{age_days} days "
                        f"with no snapshot taken in the last {self.recent_snapshot_days} days."
                    ),
                    recommended_investigation="Confirm with the resource owner whether data retention or snapshot archival is required.",
                    caveats=[
                        "Volume may hold pre-seeded data for a blue/green or disaster recovery workflow.",
                    ],
                    evidence=[
                        EvidenceRecord(
                            metric_name="volume_state_age_days",
                            window=f"{self.min_age_days}d",
                            threshold=f"state=available & age>={self.min_age_days}d",
                            observed_value=f"available ({age_days}d)",
                            sample_count=1,
                            source="ec2:DescribeVolumes",
                        )
                    ],
                    source=f"rule:{self.rule_id}",
                )
            )
        return findings
