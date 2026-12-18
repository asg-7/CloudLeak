"""Sprint 17 Beta Quality Metrics & Explicit Rule Tuning Tests."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from cloudleak.analytics.beta_metrics import compute_beta_quality_metrics
from cloudleak.db.base import Base, make_engine, make_session_factory
from cloudleak.db.models import CloudAccount, Finding, FindingStatusEvent, Workspace
from cloudleak.db.tenant import TenantContext
from cloudleak.rules.idle_ec2 import IdleEC2Rule
from cloudleak.rules.tuning import tune_rule_thresholds


def test_beta_quality_metrics_and_explicit_version_bump(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's17_beta.db'}"
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    SessionLocal = make_session_factory(db_url)
    now = datetime.now(timezone.utc)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")

    with SessionLocal() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Beta"))
        session.add(
            CloudAccount(
                id="acc-1",
                tenant_id="t-1",
                workspace_id="ws-1",
                provider="aws",
                account_id="123456789012",
                display_name="Beta 1",
                status="connected",
                source="test",
            )
        )
        session.add_all(
            [
                Finding(
                    id="f1",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    region="us-east-1",
                    rule_id="idle_ec2",
                    rule_version="1.0.0",
                    title="Review candidate: idle",
                    status="dismissed",
                    confidence_category="low",
                    explanation="low cpu",
                    recommended_investigation="check",
                    caveats=[],
                    collected_at=now,
                    source="rule:idle_ec2",
                ),
                Finding(
                    id="f2",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    region="us-east-1",
                    rule_id="idle_ec2",
                    rule_version="1.0.0",
                    title="Insufficient evidence for idle EC2 review",
                    status="reviewed",
                    confidence_category="low",
                    explanation="missing",
                    recommended_investigation="check",
                    caveats=[],
                    collected_at=now,
                    source="rule:idle_ec2",
                ),
            ]
        )
        session.add_all(
            [
                FindingStatusEvent(
                    id="e1",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    finding_id="f1",
                    to_status="dismissed",
                    reason="false_positive",
                    collected_at=now,
                ),
                FindingStatusEvent(
                    id="e2",
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    finding_id="f2",
                    to_status="reviewed",
                    collected_at=now,
                ),
            ]
        )
        session.commit()

        metrics = compute_beta_quality_metrics(session, ctx, now=now)
        assert metrics["connected_accounts"] == 1
        assert metrics["weekly_reviewed_findings_per_account"] == 2.0
        assert metrics["per_rule"]["idle_ec2"]["false_positive_rate"] == 0.5
        assert metrics["per_rule"]["idle_ec2"]["insufficient_evidence_rate"] == 0.5

    # Rule tuning rejects silent change without version bump
    rule = IdleEC2Rule()
    with pytest.raises(ValueError, match="bump rule_version"):
        tune_rule_thresholds(rule, new_version="1.0.0", rationale="no bump", cpu_p95_threshold_pct=3.0)

    record = tune_rule_thresholds(
        rule,
        new_version="1.1.0",
        rationale="Lowered CPU threshold after beta false-positive review",
        cpu_p95_threshold_pct=3.0,
    )
    assert rule.rule_version == "1.1.0"
    assert rule.cpu_p95_threshold_pct == 3.0
    assert record.parameter_changes["cpu_p95_threshold_pct"] == {"from": 5.0, "to": 3.0}
