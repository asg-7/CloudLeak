"""Sprint 4 Inventory API, Resource Detail, Demo Mode, Zero-Network, and Demo p95 Tests."""

from __future__ import annotations

import math
import time
from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.cli.seed_demo import seed_demo_workspace
from cloudleak.db.base import Base
from cloudleak.db.models import CloudAccount
from cloudleak.main import create_app


def _p95(samples_ms: list[float]) -> float:
    ordered = sorted(samples_ms)
    idx = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[idx]


def test_demo_seed_inventory_pagination_filters_detail_and_zero_aws(tmp_path: Path, monkeypatch) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's4_demo.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)

    # Guard: forbid any boto3 network call in demo mode
    def _no_boto3(*args, **kwargs):
        raise AssertionError("AWS SDK must never be called in demo mode")

    import boto3
    monkeypatch.setattr(boto3, "client", _no_boto3)
    monkeypatch.setattr(boto3, "Session", _no_boto3)

    client = TestClient(app)
    res_boot = client.post("/api/demo/bootstrap")
    assert res_boot.status_code == 200
    acct_id = res_boot.json()["cloud_account_id"]

    # Idempotent re-seed leaves 12 resources
    with app.state.session_factory() as session:
        seed_demo_workspace(session, workspace_id="demo")
        assert session.query(CloudAccount).filter_by(id=acct_id).one().is_demo is True

    headers = {"X-Tenant-Id": "demo", "X-Workspace-Id": "demo"}

    # Paginated list (page size 5 -> 3 pages for 12 resources)
    p1 = client.get(f"/api/accounts/{acct_id}/resources?limit=5", headers=headers)
    assert p1.status_code == 200
    b1 = p1.json()
    assert b1["total"] == 12
    assert len(b1["items"]) == 5
    assert b1["next_cursor"] is not None

    p2 = client.get(f"/api/accounts/{acct_id}/resources?limit=5&cursor={b1['next_cursor']}", headers=headers)
    b2 = p2.json()
    assert len(b2["items"]) == 5
    assert b2["next_cursor"] is not None

    p3 = client.get(f"/api/accounts/{acct_id}/resources?limit=5&cursor={b2['next_cursor']}", headers=headers)
    b3 = p3.json()
    assert len(b3["items"]) == 2
    assert b3["next_cursor"] is None

    # Filter by resource_type, region, tag
    ec2s = client.get(f"/api/accounts/{acct_id}/resources?resource_type=ec2_instance", headers=headers).json()
    assert ec2s["total"] == 3

    west = client.get(f"/api/accounts/{acct_id}/resources?region=us-west-2", headers=headers).json()
    assert west["total"] == 2

    tagged = client.get(f"/api/accounts/{acct_id}/resources?tag=owner:platform", headers=headers).json()
    assert tagged["total"] >= 3

    # Resource detail
    detail = client.get("/api/resources/res-ec2-1", headers=headers)
    assert detail.status_code == 200
    d = detail.json()
    assert d["native_id"] == "i-0demo000000000001"
    assert d["ownership"]["owner"] == "platform"
    assert "res-ebs-1" in d["related_resource_ids"]
    assert len(d["available_metrics_summary"]) >= 2
    assert d["cost_provenance"]["status"] == "service_level_context_only"

    # Measure demo workspace p95 latency (< 2000ms)
    latencies_ms: list[float] = []
    for _ in range(25):
        t0 = time.perf_counter()
        r = client.get(f"/api/accounts/{acct_id}/resources?limit=25", headers=headers)
        assert r.status_code == 200
        latencies_ms.append((time.perf_counter() - t0) * 1000)
    assert _p95(latencies_ms) < 2000.0
