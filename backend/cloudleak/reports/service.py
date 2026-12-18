"""Weekly summary reports, filtered CSV/PDF exports, and opt-in alert dispatchers."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any, Callable, Sequence

from sqlalchemy.orm import Session

from cloudleak.db.models import (
    AlertPreference,
    CloudAccount,
    CostRecord,
    Finding,
    SyncJob,
)
from cloudleak.db.tenant import TenantContext, scoped_select


def build_simple_pdf(title: str, lines: list[str]) -> bytes:
    """Generate a valid minimal PDF-1.4 document with pure Python (no native deps)."""
    def _esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    text_ops = ["BT", "/F1 12 Tf", "50 760 Td", f"({_esc(title)}) Tj", "/F1 9 Tf", "0 -22 Td"]
    for line in lines[:45]:
        text_ops.append(f"({_esc(line[:110])}) Tj")
        text_ops.append("0 -14 Td")
    text_ops.append("ET")
    stream_bytes = "\n".join(text_ops).encode("latin-1", errors="replace")

    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
        + stream_bytes
        + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return buf.getvalue()


def findings_to_csv(findings: Sequence[Finding]) -> str:
    """Serialize filtered findings deterministically to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "rule_id", "rule_version", "region", "status", "confidence", "estimated_monthly_cost", "title"])
    for f in findings:
        writer.writerow([
            f.id,
            f.rule_id,
            f.rule_version,
            f.region,
            f.status,
            f.confidence_category,
            f.estimated_monthly_cost if f.estimated_monthly_cost is not None else "not available",
            f.title,
        ])
    return buf.getvalue()


def costs_to_csv(records: Sequence[CostRecord]) -> str:
    """Serialize filtered cost records deterministically to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["period_start", "period_end", "service", "region", "amount", "currency", "cost_basis", "allocation_quality"])
    for r in records:
        writer.writerow([
            r.billing_period_start.date().isoformat(),
            r.billing_period_end.date().isoformat(),
            r.service,
            r.region,
            f"{r.amount:.4f}",
            r.currency,
            r.cost_basis,
            r.allocation_quality,
        ])
    return buf.getvalue()


def generate_weekly_summary(db: Session, ctx: TenantContext, account: CloudAccount) -> dict[str, Any]:
    """Assemble weekly summary report data from findings, costs, anomalies, and sync health."""
    findings = db.execute(scoped_select(Finding, ctx).where(Finding.cloud_account_id == account.id)).scalars().all()
    high_priority = [f for f in findings if f.confidence_category == "high" and f.status == "open"]
    anomalies = [f for f in findings if f.rule_id == "cost_anomaly_v1"]
    sync_jobs = (
        db.execute(
            scoped_select(SyncJob, ctx)
            .where(SyncJob.cloud_account_id == account.id)
            .order_by(SyncJob.collected_at.desc())
        )
        .scalars()
        .all()
    )
    failed_collectors = [j.collector_name for j in sync_jobs if j.status == "failed"]
    costs = (
        db.execute(
            scoped_select(CostRecord, ctx).where(
                CostRecord.cloud_account_id == account.id,
                CostRecord.superseded_by.is_(None),
            )
        )
        .scalars()
        .all()
    )
    total_spend = round(sum(c.amount for c in costs), 2)
    return {
        "cloud_account_id": account.id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_open_findings": len([f for f in findings if f.status == "open"]),
        "high_priority_findings": len(high_priority),
        "anomaly_findings": len(anomalies),
        "total_spend": total_spend,
        "failed_collectors": sorted(set(failed_collectors)),
    }


def dispatch_alert_if_consented(
    pref: AlertPreference | None,
    event_kind: str,
    payload: dict[str, Any],
    *,
    send_email_fn: Callable[[str, dict[str, Any]], None] | None = None,
    send_slack_fn: Callable[[str, dict[str, Any]], None] | None = None,
) -> bool:
    """Send email/Slack alert ONLY when explicit consent_granted=True and channel+event are enabled."""
    if pref is None or not pref.consent_granted:
        return False

    flag_map = {
        "weekly_summary": pref.weekly_summary,
        "high_priority_findings": pref.high_priority_findings,
        "cost_anomalies": pref.cost_anomalies,
        "sync_failures": pref.sync_failures,
    }
    if not flag_map.get(event_kind, False):
        return False

    dispatched = False
    if pref.email_enabled and pref.email_target and send_email_fn is not None:
        send_email_fn(pref.email_target, payload)
        dispatched = True
    if pref.slack_enabled and pref.slack_webhook_encrypted and send_slack_fn is not None:
        send_slack_fn(pref.slack_webhook_encrypted, payload)
        dispatched = True
    return dispatched
