"""Beta validation quality metrics: false-positive rate, insufficient-evidence rate, north-star KPI."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from cloudleak.db.models import CloudAccount, Finding, FindingStatusEvent
from cloudleak.db.tenant import TenantContext, scoped_select


def compute_beta_quality_metrics(
    db: Session,
    ctx: TenantContext,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute per-rule false-positive rate, insufficient-evidence rate, and weekly reviewed findings/account."""
    ts = now or datetime.now(timezone.utc)
    week_ago = (ts - timedelta(days=7)).replace(tzinfo=None)

    accounts = (
        db.execute(
            scoped_select(CloudAccount, ctx).where(CloudAccount.status == "connected")
        )
        .scalars()
        .all()
    )
    findings = db.execute(scoped_select(Finding, ctx)).scalars().all()
    events = db.execute(scoped_select(FindingStatusEvent, ctx)).scalars().all()

    dismissed_fp_ids = {
        ev.finding_id
        for ev in events
        if ev.to_status == "dismissed" and ev.reason == "false_positive"
    }
    weekly_reviewed_finding_ids = {
        ev.finding_id
        for ev in events
        if ev.to_status in {"reviewed", "dismissed"}
        and ev.collected_at.replace(tzinfo=None) >= week_ago
    }

    by_rule: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total": 0, "false_positives": 0, "insufficient_evidence": 0}
    )
    for f in findings:
        st = by_rule[f.rule_id]
        st["total"] += 1
        if f.id in dismissed_fp_ids:
            st["false_positives"] += 1
        if "insufficient evidence" in f.title.lower():
            st["insufficient_evidence"] += 1

    per_rule_rates = {
        rule_id: {
            "total_findings": d["total"],
            "false_positive_count": d["false_positives"],
            "false_positive_rate": round(d["false_positives"] / d["total"], 4) if d["total"] else 0.0,
            "insufficient_evidence_count": d["insufficient_evidence"],
            "insufficient_evidence_rate": round(d["insufficient_evidence"] / d["total"], 4) if d["total"] else 0.0,
        }
        for rule_id, d in sorted(by_rule.items())
    }

    acct_count = len(accounts)
    north_star = round(len(weekly_reviewed_finding_ids) / acct_count, 4) if acct_count else 0.0
    return {
        "connected_accounts": acct_count,
        "weekly_reviewed_findings": len(weekly_reviewed_finding_ids),
        "weekly_reviewed_findings_per_account": north_star,
        "per_rule": per_rule_rates,
    }
