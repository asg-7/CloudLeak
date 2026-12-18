"""Rule 4: Untagged resource (ownership hygiene — never a savings claim)."""

from __future__ import annotations

from datetime import datetime
from typing import Sequence

from sqlalchemy.orm import Session

from cloudleak.db.models import CloudAccount, MetricSample, Resource
from cloudleak.db.tenant import TenantContext
from cloudleak.rules.base import BaseDetectionRule, EmittedFinding, EvidenceRecord

REQUIRED_OWNERSHIP_TAGS = ("owner", "environment", "cost_center")


class UntaggedResourceRule(BaseDetectionRule):
    """Detect resources missing owner, environment, or cost_center tags."""

    rule_id = "untagged_resource"
    rule_version = "1.0.0"
    observation_window_days = 1
    input_metrics = ("required_ownership_tags",)

    def __init__(self, required_tags: tuple[str, ...] = REQUIRED_OWNERSHIP_TAGS) -> None:
        self.required_tags = required_tags

    def evaluate(
        self,
        db: Session,
        ctx: TenantContext,
        cloud_account: CloudAccount,
        resources: Sequence[Resource],
        metrics_by_resource: dict[str, list[MetricSample]],
        now: datetime,
    ) -> list[EmittedFinding]:
        findings: list[EmittedFinding] = []
        for res in resources:
            lower_keys = {str(k).lower(): str(v).strip() for k, v in (res.tags or {}).items()}
            missing = [tag for tag in self.required_tags if not lower_keys.get(tag)]
            if not missing:
                continue

            findings.append(
                EmittedFinding(
                    resource_id=res.id,
                    region=res.region,
                    rule_id=self.rule_id,
                    rule_version=self.rule_version,
                    title=f"Ownership hygiene: missing tags on {res.name or res.native_id}",
                    confidence_category="high",
                    estimated_monthly_cost=None,
                    cost_basis_note="ownership hygiene — not a savings claim",
                    explanation=(
                        f"Resource {res.native_id} ({res.resource_type}) is missing ownership hygiene tags: "
                        f"{', '.join(missing)}."
                    ),
                    recommended_investigation="Assign an owner, environment, and cost_center tag to improve cost attribution.",
                    caveats=[
                        "This is an ownership hygiene finding, not a direct cost savings claim.",
                    ],
                    evidence=[
                        EvidenceRecord(
                            metric_name="missing_ownership_tags",
                            window="current",
                            threshold=", ".join(self.required_tags),
                            observed_value=", ".join(missing),
                            sample_count=1,
                            source=res.source,
                        )
                    ],
                    source=f"rule:{self.rule_id}",
                )
            )
        return findings
