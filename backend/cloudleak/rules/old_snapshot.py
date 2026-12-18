"""Rule 3: Old EBS snapshot review candidate (never recommends blind deletion)."""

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
from cloudleak.rules.unattached_ebs import _parse_dt


class OldSnapshotRule(BaseDetectionRule):
    """Identify EBS snapshots older than retention threshold with full volume/retention context."""

    rule_id = "old_snapshot"
    rule_version = "1.0.0"
    observation_window_days = 90
    input_metrics = ("snapshot_age_days",)

    def __init__(self, max_age_days: int = 90) -> None:
        self.max_age_days = max_age_days

    def evaluate(
        self,
        db: Session,
        ctx: TenantContext,
        cloud_account: CloudAccount,
        resources: Sequence[Resource],
        metrics_by_resource: dict[str, list[MetricSample]],
        now: datetime,
    ) -> list[EmittedFinding]:
        volumes_by_id = {r.native_id: r for r in resources if r.resource_type == "ebs_volume"}
        findings: list[EmittedFinding] = []

        for res in resources:
            if res.resource_type != "ebs_snapshot":
                continue
            payload = res.native_payload or {}
            start_dt = _parse_dt(payload.get("start_time")) or res.first_observed_at
            if start_dt.tzinfo is None:
                start_dt = start_dt.replace(tzinfo=timezone.utc)
            age_days = (now - start_dt).days
            if age_days <= self.max_age_days:
                continue

            tags = res.tags or {}
            has_lifecycle_tag = any(k.lower() in {"dlm:lifecycle", "retention", "compliance"} for k in tags)
            vol_id = payload.get("volume_id")
            vol_exists = vol_id in volumes_by_id if vol_id else False
            size_gb = float(payload.get("volume_size_gb") or 0)
            unit_price, cost_note = lookup_catalog_monthly_cost(db, ctx, "ebs:snapshot", res.region)
            est_cost = round(unit_price * size_gb, 4) if unit_price is not None else None

            findings.append(
                EmittedFinding(
                    resource_id=res.id,
                    region=res.region,
                    rule_id=self.rule_id,
                    rule_version=self.rule_version,
                    title=f"Review candidate: snapshot {res.native_id} is {age_days} days old",
                    confidence_category="low" if has_lifecycle_tag else "medium",
                    estimated_monthly_cost=est_cost,
                    cost_basis_note=cost_note if est_cost is not None else "not available",
                    explanation=(
                        f"Snapshot {res.native_id} ({int(size_gb)} GB) is {age_days} days old. "
                        f"Associated volume {vol_id or 'unknown'} is {'present' if vol_exists else 'not found in current inventory'}. "
                        f"Lifecycle/retention tag detected: {'yes' if has_lifecycle_tag else 'no'}."
                    ),
                    recommended_investigation=(
                        "Review against your backup retention policy and confirm dependencies before archiving or retiring."
                    ),
                    caveats=[
                        "Do not delete snapshots without verifying compliance retention and AMI lineage.",
                        "Incremental snapshot billing means deleting one snapshot may not reduce cost proportionally.",
                    ],
                    evidence=[
                        EvidenceRecord(
                            metric_name="snapshot_age_days",
                            window=f">{self.max_age_days}d",
                            threshold=f"> {self.max_age_days} days",
                            observed_value=f"{age_days} days",
                            sample_count=1,
                            source="ec2:DescribeSnapshots",
                        )
                    ],
                    source=f"rule:{self.rule_id}",
                )
            )
        return findings
