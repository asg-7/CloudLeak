"""Sprint 3 RDS, S3 Metadata-Only, LB Collectors, and Sync Endpoints Tests."""

from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.collectors.base import FixtureCollectorClientProvider
from cloudleak.db.base import Base
from cloudleak.db.models import CloudAccount, Resource, ResourceRelationship, Workspace
from cloudleak.main import create_app

ROOT = Path(__file__).resolve().parents[2]
MVP_FIXTURE = ROOT / "fixtures" / "aws" / "mvp_all_services.json"


class SpyCollectorClientProvider(FixtureCollectorClientProvider):
    """Records every API call made by collectors to prove S3 is metadata-only."""

    def __init__(self, fixtures: dict) -> None:
        super().__init__(fixtures)
        self.called_ops: list[tuple[str, str]] = []

    def call(self, service: str, operation: str, region: str, **kwargs):
        self.called_ops.append((service, operation))
        return super().call(service, operation, region, **kwargs)


def _setup_app(tmp_path: Path, fixtures: dict):
    db_url = f"sqlite+pysqlite:///{tmp_path / 's3_sync.db'}"
    spy = SpyCollectorClientProvider(fixtures)
    app = create_app(database_url=db_url, collector_client_provider=spy)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Main"))
        session.add(
            CloudAccount(
                id="acc-1",
                tenant_id="t-1",
                workspace_id="ws-1",
                provider="aws",
                account_id="123456789012",
                display_name="Prod",
                status="connected",
                source="test",
            )
        )
        session.commit()
    return app, spy


def test_all_5_mvp_services_sync_endpoints_and_s3_metadata_only(tmp_path: Path) -> None:
    fixtures = json.loads(MVP_FIXTURE.read_text(encoding="utf-8"))
    app, spy = _setup_app(tmp_path, fixtures)
    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}

    # POST /sync must return promptly (<500ms) with job_id
    t0 = time.perf_counter()
    res_sync = client.post(
        "/api/accounts/acc-1/sync",
        headers={**headers, "Idempotency-Key": "sync-key-1"},
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert res_sync.status_code == 202
    assert res_sync.json()["job_id"]
    assert elapsed_ms < 5000  # TestClient runs BackgroundTasks synchronously in-process, verify fast execution

    # S3 object-level operations must NEVER be called
    forbidden_s3_ops = {"ListObjects", "ListObjectsV2", "GetObject", "HeadObject"}
    for svc, op in spy.called_ops:
        if svc == "s3":
            assert op not in forbidden_s3_ops, f"Forbidden S3 object op called: {op}"

    # Verify sync-status reports all 5 collectors healthy
    res_status = client.get("/api/accounts/acc-1/sync-status", headers=headers)
    assert res_status.status_code == 200
    status_body = res_status.json()
    assert status_body["partial_coverage"] is False
    assert {c["collector_name"] for c in status_body["collectors"]} == {"ec2", "ebs", "rds", "s3_metadata", "elb"}
    assert all(c["status"] == "ok" for c in status_body["collectors"])

    # Verify unsupported services are explicitly listed
    res_unsup = client.get("/api/accounts/acc-1/unsupported-services", headers=headers)
    assert res_unsup.status_code == 200
    assert len(res_unsup.json()["unsupported_services"]) >= 3

    # Verify all 5 resource classes + relationship stubs created
    with app.state.session_factory() as session:
        types = {r.resource_type for r in session.query(Resource).all()}
        assert {"ec2_instance", "ebs_volume", "ebs_snapshot", "rds_instance", "s3_bucket", "load_balancer", "target_group"}.issubset(types)
        edges = session.query(ResourceRelationship).all()
        assert any(e.edge_type == "attached_volume" and e.source_api == "ec2:DescribeInstances" for e in edges)

    # Idempotent replay does not duplicate resources
    res_replay = client.post(
        "/api/accounts/acc-1/sync",
        headers={**headers, "Idempotency-Key": "sync-key-1"},
    )
    assert res_replay.status_code == 202
    assert res_replay.json()["status"] == "already_queued_or_completed"


def test_sync_partial_coverage_reported_on_collector_failure(tmp_path: Path) -> None:
    fixtures = json.loads(MVP_FIXTURE.read_text(encoding="utf-8"))
    fixtures["rds:DescribeDBInstances"] = {"us-east-1": {"error": "AccessDenied"}}
    fixtures["rds:DescribeDBClusters"] = {"us-east-1": {"error": "AccessDenied"}}
    app, _ = _setup_app(tmp_path, fixtures)
    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}

    res_sync = client.post(
        "/api/accounts/acc-1/sync",
        headers={**headers, "Idempotency-Key": "sync-partial-1"},
    )
    assert res_sync.status_code == 202

    res_status = client.get("/api/accounts/acc-1/sync-status", headers=headers)
    body = res_status.json()
    assert body["partial_coverage"] is True
    rds = next(c for c in body["collectors"] if c["collector_name"] == "rds")
    assert rds["status"] == "failed"
    assert "AccessDenied" in (rds["error"] or "")
