"""Sprint 0 Foundation, Schema, Tenant Isolation, and IAM Policy Tests."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from cloudleak.db.base import Base, make_engine, make_session_factory
from cloudleak.db.models import CloudAccount, Workspace
from cloudleak.db.tenant import TenantContext, TenantIsolationError, get_scoped_or_none, scoped_select
from cloudleak.types import (
    CloudAccountInterface,
    FindingEvidenceInterface,
    FindingInterface,
    ResourceInterface,
)

ROOT = Path(__file__).resolve().parents[2]
POLICIES_DIR = ROOT / "backend" / "policies"

EXPECTED_TABLES = {
    "users",
    "workspaces",
    "cloud_accounts",
    "cloud_connections",
    "provider_permissions",
    "resources",
    "resource_relationships",
    "resource_observations",
    "metric_samples",
    "billing_imports",
    "cost_records",
    "pricing_catalog",
    "findings",
    "finding_evidence",
    "finding_status_events",
    "recommendations",
    "scenarios",
    "scenario_assumptions",
    "sync_jobs",
    "audit_events",
    "usage_events",
    "alert_preferences",
}

FORBIDDEN_ACTION_PREFIXES = (
    "delete",
    "stop",
    "start",
    "reboot",
    "modify",
    "put",
    "create",
    "attach",
    "detach",
    "terminate",
    "revoke",
    "authorize",
)


def test_alembic_migration_creates_all_22_tables_with_tenant_id(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "alembic_s0.db"
    db_url = f"sqlite+pysqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    alembic_cfg = Config(str(ROOT / "migrations" / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(ROOT / "migrations"))
    command.upgrade(alembic_cfg, "head")

    engine = make_engine(db_url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names()) - {"alembic_version"}
    assert tables == EXPECTED_TABLES
    assert len(EXPECTED_TABLES) == 22

    for table_name in EXPECTED_TABLES:
        col_names = {col["name"] for col in inspector.get_columns(table_name)}
        assert "tenant_id" in col_names, f"Missing tenant_id on {table_name}"


def test_tenant_isolation_blocks_cross_tenant_read(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 'tenant_s0.db'}"
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    SessionLocal = make_session_factory(db_url)

    with SessionLocal() as session:
        ws_a = Workspace(id="ws-a", tenant_id="tenant-a", name="Tenant A")
        ws_b = Workspace(id="ws-b", tenant_id="tenant-b", name="Tenant B")
        acc_a = CloudAccount(
            id="acc-a",
            tenant_id="tenant-a",
            workspace_id="ws-a",
            provider="aws",
            account_id="111111111111",
            display_name="Prod A",
            status="connected",
            source="test",
        )
        acc_b = CloudAccount(
            id="acc-b",
            tenant_id="tenant-b",
            workspace_id="ws-b",
            provider="aws",
            account_id="222222222222",
            display_name="Prod B",
            status="connected",
            source="test",
        )
        session.add_all([ws_a, ws_b, acc_a, acc_b])
        session.commit()

        ctx_a = TenantContext(tenant_id="tenant-a", workspace_id="ws-a")
        rows_a = session.execute(scoped_select(CloudAccount, ctx_a)).scalars().all()
        assert [r.id for r in rows_a] == ["acc-a"]
        assert get_scoped_or_none(session, CloudAccount, ctx_a, "acc-b") is None

    with pytest.raises(TenantIsolationError):
        TenantContext(tenant_id="", workspace_id="ws-a")


def test_iam_policies_are_split_versioned_and_read_only() -> None:
    expected_files = ["inventory.json", "billing.json", "metrics.json"]
    all_actions: list[str] = []

    for filename in expected_files:
        path = POLICIES_DIR / filename
        assert path.exists(), f"Missing policy file {filename}"
        doc = json.loads(path.read_text(encoding="utf-8"))
        assert doc["Metadata"]["PolicyVersion"]
        for stmt in doc["Statement"]:
            assert stmt["Effect"] == "Allow"
            actions = stmt["Action"] if isinstance(stmt["Action"], list) else [stmt["Action"]]
            all_actions.extend(actions)

    for action in all_actions:
        assert ":" in action
        _, op = action.split(":", 1)
        op_lower = op.lower()
        for forbidden in FORBIDDEN_ACTION_PREFIXES:
            assert not op_lower.startswith(forbidden), f"Mutating IAM action found: {action}"
        assert action not in {"s3:GetObject", "s3:ListBucket"}, f"Object-level S3 action forbidden: {action}"


def test_typed_interfaces_validate() -> None:
    now = datetime.now(timezone.utc)
    acct = CloudAccountInterface(
        id="acc-1",
        tenant_id="t1",
        workspace_id="w1",
        account_id="123456789012",
        display_name="Demo",
        status="connected",
        collected_at=now,
        source="test",
    )
    res = ResourceInterface(
        tenant_id="t1",
        workspace_id="w1",
        cloud_account_id="acc-1",
        account_id="123456789012",
        region="us-east-1",
        resource_type="ec2_instance",
        native_id="i-12345",
        state="running",
        collected_at=now,
        source="ec2:DescribeInstances",
    )
    finding = FindingInterface(
        tenant_id="t1",
        workspace_id="w1",
        cloud_account_id="acc-1",
        region="us-east-1",
        rule_id="idle_ec2",
        rule_version="1.0.0",
        title="Review candidate: low utilization",
        confidence_category="medium",
        explanation="Sustained low CPU observed",
        recommended_investigation="Verify workload schedule",
        evidence=[
            FindingEvidenceInterface(
                metric_name="CPUUtilization",
                window="14d",
                threshold="p95 < 5%",
                observed_value="1.2%",
                sample_count=336,
                source="cloudwatch:GetMetricData",
                collected_at=now,
            )
        ],
        collected_at=now,
        source="rule:idle_ec2",
    )
    assert acct.provider == "aws"
    assert res.native_id == "i-12345"
    assert re.match(r"^\d+\.\d+\.\d+$", finding.rule_version)
