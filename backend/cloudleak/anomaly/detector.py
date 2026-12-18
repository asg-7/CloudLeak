"""Day-of-week aware rolling baseline cost anomaly engine (no ML)."""

from __future__ import annotations

import statistics
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Literal

from sqlalchemy.orm import Session

from cloudleak.config import get_settings
from cloudleak.db.models import CloudAccount, CostRecord, Finding, FindingEvidence, FindingStatusEvent
from cloudleak.db.tenant import TenantContext, scoped_select


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class AnomalyEvaluation:
    observed_amount: float
    expected_range_low: float
    expected_range_high: float
    deviation_pct: float
    period_start: date
    period_end: date
    service: str
    region: str
    data_completeness: Literal["complete", "partial", "insufficient_history"]
    is_anomaly: bool
    baseline_7d_avg: float | None = None
    baseline_28d_avg: float | None = None


def evaluate_series_anomalies(
    daily_series: dict[date, float],
    *,
    service: str,
    region: str,
    accruing_date: date | None = None,
    min_history_days: int = 28,
    pct_threshold: float = 25.0,
    abs_threshold_usd: float = 10.0,
    min_baseline_usd: float = 5.0,
) -> list[AnomalyEvaluation]:
    """Evaluate a daily cost series using day-of-week aware 7d/28d statistical baselines."""
    ordered_dates = sorted(daily_series.keys())
    if not ordered_dates:
        return []

    complete_dates = [d for d in ordered_dates if accruing_date is None or d < accruing_date]
    evaluations: list[AnomalyEvaluation] = []

    if accruing_date is not None and accruing_date in daily_series:
        evaluations.append(
            AnomalyEvaluation(
                observed_amount=round(daily_series[accruing_date], 4),
                expected_range_low=0.0,
                expected_range_high=0.0,
                deviation_pct=0.0,
                period_start=accruing_date,
                period_end=accruing_date,
                service=service,
                region=region,
                data_completeness="partial",
                is_anomaly=False,
            )
        )

    if len(complete_dates) < min_history_days:
        latest = complete_dates[-1] if complete_dates else ordered_dates[-1]
        evaluations.append(
            AnomalyEvaluation(
                observed_amount=round(daily_series[latest], 4),
                expected_range_low=0.0,
                expected_range_high=0.0,
                deviation_pct=0.0,
                period_start=latest,
                period_end=latest,
                service=service,
                region=region,
                data_completeness="insufficient_history",
                is_anomaly=False,
            )
        )
        return evaluations

    # Evaluate dates starting once 28 prior days exist
    for idx in range(min_history_days, len(complete_dates)):
        target_day = complete_dates[idx]
        observed = daily_series[target_day]
        window_28 = [daily_series[complete_dates[j]] for j in range(idx - 28, idx)]
        window_7 = [daily_series[complete_dates[j]] for j in range(idx - 7, idx)]
        same_dow = [
            daily_series[complete_dates[j]]
            for j in range(idx - 28, idx)
            if complete_dates[j].weekday() == target_day.weekday()
        ]

        baseline_28 = statistics.mean(window_28)
        baseline_7 = statistics.mean(window_7)
        dow_baseline = statistics.mean(same_dow) if same_dow else baseline_28
        expected = dow_baseline
        stdev = statistics.pstdev(same_dow) if len(same_dow) > 1 else 0.0
        low = max(0.0, round(expected - max(stdev * 2.0, expected * 0.15), 4))
        high = round(expected + max(stdev * 2.0, expected * (pct_threshold / 100.0)), 4)

        if expected < min_baseline_usd:
            continue

        abs_diff = observed - expected
        dev_pct = ((observed - expected) / expected) * 100.0 if expected > 0 else 0.0
        triggered = dev_pct >= pct_threshold and abs_diff >= abs_threshold_usd

        if triggered:
            evaluations.append(
                AnomalyEvaluation(
                    observed_amount=round(observed, 4),
                    expected_range_low=low,
                    expected_range_high=high,
                    deviation_pct=round(dev_pct, 2),
                    period_start=target_day,
                    period_end=target_day,
                    service=service,
                    region=region,
                    data_completeness="complete",
                    is_anomaly=True,
                    baseline_7d_avg=round(baseline_7, 4),
                    baseline_28d_avg=round(baseline_28, 4),
                )
            )

    return evaluations


def detect_and_store_anomalies(
    db: Session,
    ctx: TenantContext,
    cloud_account: CloudAccount,
    *,
    accruing_date: date | None = None,
    now: datetime | None = None,
) -> tuple[list[AnomalyEvaluation], list[Finding]]:
    """Run statistical cost anomaly detection across account and service totals and persist findings."""
    settings = get_settings()
    ts = now or _utcnow()

    rows = (
        db.execute(
            scoped_select(CostRecord, ctx).where(
                CostRecord.cloud_account_id == cloud_account.id,
                CostRecord.superseded_by.is_(None),
            )
        )
        .scalars()
        .all()
    )

    acct_daily: dict[date, float] = defaultdict(float)
    svc_daily: dict[tuple[str, str], dict[date, float]] = defaultdict(lambda: defaultdict(float))
    for r in rows:
        d = r.billing_period_start.date()
        acct_daily[d] += r.amount
        svc_daily[(r.service, r.region)][d] += r.amount

    all_evals: list[AnomalyEvaluation] = []
    all_evals.extend(
        evaluate_series_anomalies(
            acct_daily,
            service="ALL_ACCOUNT",
            region="global",
            accruing_date=accruing_date,
            min_history_days=settings.anomaly_min_history_days,
            pct_threshold=settings.anomaly_pct_threshold,
            abs_threshold_usd=settings.anomaly_abs_threshold_usd,
            min_baseline_usd=settings.anomaly_min_baseline_usd,
        )
    )
    for (svc, reg), series in sorted(svc_daily.items()):
        all_evals.extend(
            evaluate_series_anomalies(
                series,
                service=svc,
                region=reg,
                accruing_date=accruing_date,
                min_history_days=settings.anomaly_min_history_days,
                pct_threshold=settings.anomaly_pct_threshold,
                abs_threshold_usd=settings.anomaly_abs_threshold_usd,
                min_baseline_usd=settings.anomaly_min_baseline_usd,
            )
        )

    persisted: list[Finding] = []
    for ev in all_evals:
        if not ev.is_anomaly:
            continue
        f_row = Finding(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=cloud_account.id,
            resource_id=None,
            region=ev.region,
            rule_id="cost_anomaly_v1",
            rule_version="1.0.0",
            title=f"Review candidate: cost anomaly on {ev.service} ({ev.period_start.isoformat()})",
            status="open",
            confidence_category="high" if ev.deviation_pct >= 50.0 else "medium",
            estimated_monthly_cost=None,
            cost_basis_note="anomaly delta (not monthly recurring projection)",
            explanation=(
                f"Observed spend of ${ev.observed_amount:.2f} on {ev.period_start.isoformat()} for {ev.service} "
                f"exceeded expected range ${ev.expected_range_low:.2f}-${ev.expected_range_high:.2f} "
                f"(+{ev.deviation_pct:.1f}%)."
            ),
            recommended_investigation="Compare service usage types for this billing period against deployments or traffic changes.",
            caveats=[
                f"Data completeness: {ev.data_completeness}.",
                "Statistical day-of-week baseline does not distinguish planned launches from unexpected spend.",
            ],
            collected_at=ts,
            source="anomaly:statistical_baseline",
        )
        db.add(f_row)
        db.flush()
        db.add_all(
            [
                FindingEvidence(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=cloud_account.id,
                    finding_id=f_row.id,
                    region=ev.region,
                    metric_name="daily_spend_7d_baseline",
                    window="7d",
                    threshold=f"+{settings.anomaly_pct_threshold}% & +${settings.anomaly_abs_threshold_usd}",
                    observed_value=f"${ev.observed_amount:.2f} (7d avg ${ev.baseline_7d_avg:.2f})",
                    sample_count=7,
                    collected_at=ts,
                    source="ce:GetCostAndUsage",
                ),
                FindingEvidence(
                    id=str(uuid.uuid4()),
                    tenant_id=ctx.tenant_id,
                    workspace_id=ctx.workspace_id,
                    cloud_account_id=cloud_account.id,
                    finding_id=f_row.id,
                    region=ev.region,
                    metric_name="daily_spend_28d_dow_baseline",
                    window="28d",
                    threshold=f"${ev.expected_range_low:.2f}-${ev.expected_range_high:.2f}",
                    observed_value=f"${ev.observed_amount:.2f} (28d avg ${ev.baseline_28d_avg:.2f})",
                    sample_count=28,
                    collected_at=ts,
                    source="ce:GetCostAndUsage",
                ),
            ]
        )
        db.add(
            FindingStatusEvent(
                id=str(uuid.uuid4()),
                tenant_id=ctx.tenant_id,
                workspace_id=ctx.workspace_id,
                cloud_account_id=cloud_account.id,
                finding_id=f_row.id,
                region=ev.region,
                from_status=None,
                to_status="open",
                reason=None,
                note="Statistical cost anomaly detected",
                actor="system",
                collected_at=ts,
                source="anomaly:statistical_baseline",
            )
        )
        persisted.append(f_row)

    db.commit()
    return all_evals, persisted
