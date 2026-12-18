"""Rule 5: Oversized compute review candidate (honest memory-unavailable handling)."""

from __future__ import annotations

from datetime import datetime
from typing import Sequence

from sqlalchemy.orm import Session

from cloudleak.db.models import CloudAccount, MetricSample, PricingCatalog, Resource
from cloudleak.db.tenant import TenantContext, scoped_select
from cloudleak.rules.base import BaseDetectionRule, EmittedFinding, EvidenceRecord
from cloudleak.rules.idle_ec2 import _is_standby_tagged

DOWNSIZE_FAMILY_MAP = {
    "m5.xlarge": "m5.large",
    "m5.large": "t3.medium",
    "t3.large": "t3.medium",
    "t3.medium": "t3.small",
}


class OversizedComputeRule(BaseDetectionRule):
    """Compare CPU, network, and memory (where available) to flag oversized compute candidates."""

    rule_id = "oversized_compute"
    rule_version = "1.0.0"
    observation_window_days = 14
    input_metrics = ("CPUUtilization", "NetworkIn", "NetworkOut", "mem_used_percent")

    def __init__(self, cpu_threshold_pct: float = 20.0, mem_threshold_pct: float = 35.0) -> None:
        self.cpu_threshold_pct = cpu_threshold_pct
        self.mem_threshold_pct = mem_threshold_pct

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
            if res.resource_type != "ec2_instance" or res.state != "running":
                continue
            if _is_standby_tagged(res.tags):
                continue

            samples = metrics_by_resource.get(res.id, [])
            cpu_samples = [s for s in samples if s.metric_name == "CPUUtilization" and s.value is not None]
            if not cpu_samples:
                continue

            max_cpu = max(s.value for s in cpu_samples if s.value is not None)
            if max_cpu >= self.cpu_threshold_pct:
                continue

            mem_avail = any(s.memory_available for s in samples)
            mem_samples = [s for s in samples if s.metric_name == "mem_used_percent" and s.value is not None]
            inst_type = (res.native_payload or {}).get("instance_type", "")

            if not mem_avail or not mem_samples:
                # Memory unavailable -> suggest investigation only, NO family recommendation!
                findings.append(
                    EmittedFinding(
                        resource_id=res.id,
                        region=res.region,
                        rule_id=self.rule_id,
                        rule_version=self.rule_version,
                        title=f"Review candidate: low CPU on {res.name or res.native_id} (memory unavailable)",
                        confidence_category="low",
                        estimated_monthly_cost=None,
                        cost_basis_note="not available",
                        explanation=(
                            f"Instance {res.native_id} ({inst_type}) showed CPUUtilization={max_cpu:.2f}%, "
                            "but memory metrics are unavailable (no CloudWatch Agent metric observed). "
                            "No instance family change is recommended without memory headroom verification."
                        ),
                        recommended_investigation=(
                            "Inspect OS memory utilization or install CloudWatch Agent before evaluating a smaller instance family."
                        ),
                        caveats=[
                            "Memory metrics unavailable; memory-bound workloads can have low CPU while saturating RAM.",
                        ],
                        evidence=[
                            EvidenceRecord(
                                metric_name="CPUUtilization",
                                window=f"{self.observation_window_days}d",
                                threshold=f"< {self.cpu_threshold_pct}%",
                                observed_value=f"{max_cpu:.2f}%",
                                sample_count=len(cpu_samples),
                                source="cloudwatch:GetMetricData",
                            )
                        ],
                        source=f"rule:{self.rule_id}",
                    )
                )
                continue

            max_mem = max(s.value for s in mem_samples if s.value is not None)
            if max_mem >= self.mem_threshold_pct:
                continue

            candidate_family = DOWNSIZE_FAMILY_MAP.get(inst_type)
            est_diff: float | None = None
            cost_note = "not available"
            family_clause = "No valid smaller family mapping exists in pricing_catalog."

            if candidate_family:
                cur_price = (
                    db.execute(
                        scoped_select(PricingCatalog, ctx)
                        .where(PricingCatalog.sku == inst_type, PricingCatalog.region == res.region)
                        .order_by(PricingCatalog.source_timestamp.desc())
                    )
                    .scalars()
                    .first()
                )
                cand_price = (
                    db.execute(
                        scoped_select(PricingCatalog, ctx)
                        .where(PricingCatalog.sku == candidate_family, PricingCatalog.region == res.region)
                        .order_by(PricingCatalog.source_timestamp.desc())
                    )
                    .scalars()
                    .first()
                )
                if cur_price and cand_price:
                    cur_mo = cur_price.unit_price * 730.0 if cur_price.billing_period == "hourly" else cur_price.unit_price
                    cand_mo = cand_price.unit_price * 730.0 if cand_price.billing_period == "hourly" else cand_price.unit_price
                    est_diff = round(max(0.0, cur_mo - cand_mo), 4)
                    cost_note = f"pricing_catalog v{cand_price.version} ({cand_price.source})"
                    family_clause = f"Candidate family {candidate_family} is available in pricing_catalog."

            findings.append(
                EmittedFinding(
                    resource_id=res.id,
                    region=res.region,
                    rule_id=self.rule_id,
                    rule_version=self.rule_version,
                    title=f"Review candidate: potentially oversized {inst_type} ({res.native_id})",
                    confidence_category="medium",
                    estimated_monthly_cost=est_diff,
                    cost_basis_note=cost_note,
                    explanation=(
                        f"Instance {res.native_id} ({inst_type}) showed CPU={max_cpu:.2f}% and Memory={max_mem:.2f}%. "
                        f"{family_clause}"
                    ),
                    recommended_investigation="Validate peak burst requirements and test candidate sizing in staging.",
                    caveats=[
                        "Check burst traffic, disk IOPS limits, and network bandwidth before changing instance class.",
                    ],
                    evidence=[
                        EvidenceRecord(
                            metric_name="CPUUtilization",
                            window=f"{self.observation_window_days}d",
                            threshold=f"< {self.cpu_threshold_pct}%",
                            observed_value=f"{max_cpu:.2f}%",
                            sample_count=len(cpu_samples),
                            source="cloudwatch:GetMetricData",
                        ),
                        EvidenceRecord(
                            metric_name="mem_used_percent",
                            window=f"{self.observation_window_days}d",
                            threshold=f"< {self.mem_threshold_pct}%",
                            observed_value=f"{max_mem:.2f}%",
                            sample_count=len(mem_samples),
                            source="CWAgent:mem_used_percent",
                        ),
                    ],
                    source=f"rule:{self.rule_id}",
                )
            )
        return findings
