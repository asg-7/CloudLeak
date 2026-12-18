"""Rule 1: Idle EC2 review candidate (with standby exclusion & missing-metric handling)."""

from __future__ import annotations

from datetime import datetime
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

STANDBY_TAG_KEYS = {"standby", "do-not-touch", "do_not_touch", "keep-alive"}


def _is_standby_tagged(tags: dict) -> bool:
    for k, v in (tags or {}).items():
        kl = str(k).lower()
        vl = str(v).lower()
        if kl in STANDBY_TAG_KEYS and vl in {"true", "yes", "1", "standby"}:
            return True
        if kl == "role" and vl in {"standby", "dr", "failover"}:
            return True
    return False


class IdleEC2Rule(BaseDetectionRule):
    """Identify running EC2 instances with sustained low CPU and low network activity."""

    rule_id = "idle_ec2"
    rule_version = "1.0.0"
    observation_window_days = 14
    input_metrics = ("CPUUtilization", "NetworkIn", "NetworkOut")

    def __init__(
        self,
        cpu_p95_threshold_pct: float = 5.0,
        network_bytes_threshold: float = 5_000_000.0,
        min_samples: int = 1,
    ) -> None:
        self.cpu_p95_threshold_pct = cpu_p95_threshold_pct
        self.network_bytes_threshold = network_bytes_threshold
        self.min_samples = min_samples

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
            net_in = [s for s in samples if s.metric_name == "NetworkIn" and s.value is not None]
            net_out = [s for s in samples if s.metric_name == "NetworkOut" and s.value is not None]

            if len(cpu_samples) < self.min_samples or not net_in or not net_out:
                missing = []
                if len(cpu_samples) < self.min_samples:
                    missing.append("CPUUtilization")
                if not net_in:
                    missing.append("NetworkIn")
                if not net_out:
                    missing.append("NetworkOut")
                findings.append(
                    EmittedFinding(
                        resource_id=res.id,
                        region=res.region,
                        rule_id=self.rule_id,
                        rule_version=self.rule_version,
                        title=f"Insufficient evidence for idle EC2 review ({res.native_id})",
                        confidence_category="low",
                        estimated_monthly_cost=None,
                        cost_basis_note="not available",
                        explanation=(
                            f"Cannot evaluate {res.native_id} for sustained low utilization because required "
                            f"CloudWatch metrics are missing: {', '.join(missing)}."
                        ),
                        recommended_investigation="Verify CloudWatch telemetry collection or permissions before reviewing.",
                        caveats=[
                            f"Missing required metrics: {', '.join(missing)}",
                            "Memory metrics unavailable unless CloudWatch Agent is installed.",
                        ],
                        evidence=[
                            EvidenceRecord(
                                metric_name=missing[0],
                                window=f"{self.observation_window_days}d",
                                threshold=f"samples >= {self.min_samples}",
                                observed_value="missing",
                                sample_count=0,
                                source="cloudwatch:GetMetricData",
                            )
                        ],
                        source=f"rule:{self.rule_id}",
                    )
                )
                continue

            max_cpu = max(s.value for s in cpu_samples if s.value is not None)
            total_net = sum(s.value or 0.0 for s in net_in) + sum(s.value or 0.0 for s in net_out)
            if max_cpu < self.cpu_p95_threshold_pct and total_net < self.network_bytes_threshold:
                inst_type = (res.native_payload or {}).get("instance_type", "")
                est_cost, cost_note = lookup_catalog_monthly_cost(db, ctx, inst_type, res.region)
                mem_avail = any(s.memory_available for s in samples)
                caveats = [
                    "Low CPU and network do not confirm waste; verify batch/cron or failover role.",
                ]
                if not mem_avail:
                    caveats.append("Memory utilization unavailable (no CloudWatch Agent metric observed).")

                findings.append(
                    EmittedFinding(
                        resource_id=res.id,
                        region=res.region,
                        rule_id=self.rule_id,
                        rule_version=self.rule_version,
                        title=f"Review candidate: sustained low utilization on {res.name or res.native_id}",
                        confidence_category="medium" if mem_avail else "low",
                        estimated_monthly_cost=est_cost,
                        cost_basis_note=cost_note,
                        explanation=(
                            f"Instance {res.native_id} ({inst_type or 'unknown'}) showed CPUUtilization={max_cpu:.2f}% "
                            f"and total network={total_net:.0f} bytes over the {self.observation_window_days}-day window."
                        ),
                        recommended_investigation="Confirm workload schedule and owner intent before taking any action.",
                        caveats=caveats,
                        evidence=[
                            EvidenceRecord(
                                metric_name="CPUUtilization",
                                window=f"{self.observation_window_days}d",
                                threshold=f"< {self.cpu_p95_threshold_pct}%",
                                observed_value=f"{max_cpu:.2f}%",
                                sample_count=len(cpu_samples),
                                source="cloudwatch:GetMetricData",
                            ),
                            EvidenceRecord(
                                metric_name="NetworkIn+NetworkOut",
                                window=f"{self.observation_window_days}d",
                                threshold=f"< {self.network_bytes_threshold:.0f} B",
                                observed_value=f"{total_net:.0f} B",
                                sample_count=len(net_in) + len(net_out),
                                source="cloudwatch:GetMetricData",
                            ),
                        ],
                        source=f"rule:{self.rule_id}",
                    )
                )
        return findings
