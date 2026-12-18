"""Sprint 2 Collector Framework, EC2, EBS, Idempotency, Partial Failure, and Deletion Tests."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from cloudleak.collectors.base import FixtureCollectorClientProvider
from cloudleak.collectors.ebs import EBSCollector
from cloudleak.collectors.ec2 import EC2Collector
from cloudleak.collectors.runner import run_sync
from cloudleak.db.base import Base, make_engine, make_session_factory
from cloudleak.db.models import CloudAccount, Resource, ResourceObservation, SyncJob, Workspace
from cloudleak.db.tenant import TenantContext

ROOT = Path(__file__).resolve().parents[2]
EC2_EBS_FIXTURE = ROOT / "fixtures" / "aws" / "ec2_ebs_happy.json"


def _seed_account(tmp_path: Path, name: str):
    db_url = f"sqlite+pysqlite:///{tmp_path / f'{name}.db'}"
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    SessionLocal = make_session_factory(db_url)
    with SessionLocal() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Test"))
        acct = CloudAccount(
            id="acc-1",
            tenant_id="t-1",
            workspace_id="ws-1",
            provider="aws",
            account_id="123456789012",
            display_name="Prod",
            status="connected",
            source="test",
        )
        session.add(acct)
        session.commit()
    return SessionLocal, TenantContext(tenant_id="t-1", workspace_id="ws-1")


def _snapshot_resources(session) -> list[tuple]:
    rows = session.query(Resource).order_by(Resource.resource_type, Resource.native_id).all()
    return [
        (
            r.id,
            r.native_id,
            r.state,
            r.tags,
            r.native_payload,
            r.first_observed_at,
            r.last_observed_at,
            r.missed_observations,
            r.is_deleted,
        )
        for r in rows
    ]


def test_ec2_ebs_happy_path_and_2x_idempotency(tmp_path: Path) -> None:
    SessionLocal, ctx = _seed_account(tmp_path, "s2_happy")
    fixtures = json.loads(EC2_EBS_FIXTURE.read_text(encoding="utf-8"))
    client = FixtureCollectorClientProvider(fixtures)
    t0 = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 12, 1, 11, 0, 0, tzinfo=timezone.utc)

    with SessionLocal() as session:
        acct = session.get(CloudAccount, "acc-1")
        jobs1 = run_sync(
            session, ctx, acct, [EC2Collector(), EBSCollector()], client, ["us-east-1"], "idem-1", collected_at=t0
        )
        assert all(j.status == "ok" for j in jobs1)
        state_after_1 = _snapshot_resources(session)
        obs_count_1 = session.query(ResourceObservation).count()
        assert len(state_after_1) == 4  # 1 EC2 + 2 EBS volumes + 1 EBS snapshot
        assert obs_count_1 == 4

        # Second sync with identical fixtures (even with new idempotency key & timestamp)
        jobs2 = run_sync(
            session, ctx, acct, [EC2Collector(), EBSCollector()], client, ["us-east-1"], "idem-2", collected_at=t1
        )
        assert all(j.status == "ok" for j in jobs2)
        state_after_2 = _snapshot_resources(session)
        obs_count_2 = session.query(ResourceObservation).count()
        assert state_after_2 == state_after_1
        assert obs_count_2 == obs_count_1


def test_empty_throttling_and_transient_error_recovery(tmp_path: Path) -> None:
    SessionLocal, ctx = _seed_account(tmp_path, "s2_retry")
    fixtures = {
        "ec2:DescribeInstances": {"us-east-1": {"error": "Throttling", "succeed_on_attempt": 3, "Reservations": []}},
        "ec2:DescribeVolumes": {"us-east-1": {"error": "TransientError", "succeed_on_attempt": 2, "Volumes": []}},
        "ec2:DescribeSnapshots": {"us-east-1": {"Snapshots": []}},
    }
    client = FixtureCollectorClientProvider(fixtures)
    with SessionLocal() as session:
        acct = session.get(CloudAccount, "acc-1")
        jobs = run_sync(session, ctx, acct, [EC2Collector(), EBSCollector()], client, ["us-east-1"], "idem-retry")
        assert all(j.status == "ok" for j in jobs)
        assert session.query(Resource).count() == 0


def test_partial_failure_keeps_healthy_inventory_and_logs_error(tmp_path: Path) -> None:
    SessionLocal, ctx = _seed_account(tmp_path, "s2_partial")
    happy_fixtures = json.loads(EC2_EBS_FIXTURE.read_text(encoding="utf-8"))
    with SessionLocal() as session:
        acct = session.get(CloudAccount, "acc-1")
        run_sync(
            session,
            ctx,
            acct,
            [EC2Collector(), EBSCollector()],
            FixtureCollectorClientProvider(happy_fixtures),
            ["us-east-1"],
            "idem-init",
        )
        assert session.query(Resource).count() == 4

        # Now EBS fails with AccessDenied while EC2 stays healthy
        failing_fixtures = {
            **happy_fixtures,
            "ec2:DescribeVolumes": {"us-east-1": {"error": "AccessDenied"}},
        }
        jobs = run_sync(
            session,
            ctx,
            acct,
            [EC2Collector(), EBSCollector()],
            FixtureCollectorClientProvider(failing_fixtures),
            ["us-east-1"],
            "idem-fail-ebs",
        )
        job_map = {j.collector_name: j for j in jobs}
        assert job_map["ec2"].status == "ok"
        assert job_map["ebs"].status == "failed"
        assert "AccessDenied" in (job_map["ebs"].error_message or "")

        # Healthy AND previously valid EBS resources must remain intact and NOT deleted
        assert session.query(Resource).filter_by(is_deleted=False).count() == 4


def test_deletion_requires_three_consecutive_missed_observations(tmp_path: Path) -> None:
    SessionLocal, ctx = _seed_account(tmp_path, "s2_del")
    happy_fixtures = json.loads(EC2_EBS_FIXTURE.read_text(encoding="utf-8"))
    empty_ec2 = {**happy_fixtures, "ec2:DescribeInstances": {"us-east-1": {"Reservations": []}}}

    with SessionLocal() as session:
        acct = session.get(CloudAccount, "acc-1")
        run_sync(
            session, ctx, acct, [EC2Collector()], FixtureCollectorClientProvider(happy_fixtures), ["us-east-1"], "k0"
        )
        inst = session.query(Resource).filter_by(resource_type="ec2_instance").one()
        assert inst.is_deleted is False

        # Miss 1 & 2 -> NOT deleted
        run_sync(session, ctx, acct, [EC2Collector()], FixtureCollectorClientProvider(empty_ec2), ["us-east-1"], "k1")
        session.refresh(inst)
        assert inst.missed_observations == 1
        assert inst.is_deleted is False

        run_sync(session, ctx, acct, [EC2Collector()], FixtureCollectorClientProvider(empty_ec2), ["us-east-1"], "k2")
        session.refresh(inst)
        assert inst.missed_observations == 2
        assert inst.is_deleted is False

        # Miss 3 -> marked deleted
        run_sync(session, ctx, acct, [EC2Collector()], FixtureCollectorClientProvider(empty_ec2), ["us-east-1"], "k3")
        session.refresh(inst)
        assert inst.missed_observations == 3
        assert inst.is_deleted is True
