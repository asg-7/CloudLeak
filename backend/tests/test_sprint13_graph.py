"""Sprint 13 Focused Relationship Graph, Provenance, and Depth Cap Tests."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.collectors.base import FixtureCollectorClientProvider
from cloudleak.collectors.ec2 import EC2Collector
from cloudleak.collectors.ebs import EBSCollector
from cloudleak.collectors.rds import RDSCollector
from cloudleak.collectors.runner import run_sync
from cloudleak.config import get_settings
from cloudleak.db.base import Base
from cloudleak.db.models import CloudAccount, Resource, ResourceRelationship, Workspace
from cloudleak.db.tenant import TenantContext
from cloudleak.main import create_app


def test_ec2_2_ebs_edges_and_rds_edges_have_provenance(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's13_graph.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")

    fixtures = {
        "ec2:DescribeInstances": {
            "us-east-1": {
                "Reservations": [
                    {
                        "Instances": [
                            {
                                "InstanceId": "i-graph1",
                                "InstanceType": "t3.medium",
                                "State": {"Name": "running"},
                                "BlockDeviceMappings": [
                                    {"Ebs": {"VolumeId": "vol-g1"}},
                                    {"Ebs": {"VolumeId": "vol-g2"}},
                                ],
                            }
                        ]
                    }
                ]
            }
        },
        "ec2:DescribeVolumes": {
            "us-east-1": {
                "Volumes": [
                    {"VolumeId": "vol-g1", "Size": 20, "State": "in-use"},
                    {"VolumeId": "vol-g2", "Size": 40, "State": "in-use"},
                ]
            }
        },
        "ec2:DescribeSnapshots": {"us-east-1": {"Snapshots": []}},
        "rds:DescribeDBInstances": {
            "us-east-1": {
                "DBInstances": [
                    {
                        "DBInstanceIdentifier": "db-g1",
                        "DBInstanceStatus": "available",
                        "DBSubnetGroup": {"Subnets": [{"SubnetIdentifier": "subnet-g1"}]},
                        "VpcSecurityGroups": [{"VpcSecurityGroupId": "sg-g1"}],
                    }
                ]
            }
        },
        "rds:DescribeDBClusters": {"us-east-1": {"DBClusters": []}},
    }

    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Graph"))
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

        run_sync(
            session,
            ctx,
            acct,
            [EC2Collector(), EBSCollector(), RDSCollector()],
            FixtureCollectorClientProvider(fixtures),
            ["us-east-1"],
            "graph-sync-1",
        )
        ec2_row = session.query(Resource).filter_by(native_id="i-graph1").one()
        rds_row = session.query(Resource).filter_by(native_id="db-g1").one()
        all_rels = session.query(ResourceRelationship).all()
        assert all(r.source_api and r.collected_at for r in all_rels)

    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}

    r_ec2 = client.get(f"/api/resources/{ec2_row.id}/graph?depth=2", headers=headers)
    assert r_ec2.status_code == 200
    g_ec2 = r_ec2.json()
    assert g_ec2["truncated"] is False
    assert len(g_ec2["edges"]) == 2
    assert all(e["source_api"] == "ec2:DescribeInstances" for e in g_ec2["edges"])

    r_rds = client.get(f"/api/resources/{rds_row.id}/graph?depth=2", headers=headers)
    assert r_rds.status_code == 200
    edge_types = {e["edge_type"] for e in r_rds.json()["edges"]}
    assert {"uses_subnet", "uses_security_group"}.issubset(edge_types)


def test_graph_node_cap_sets_truncated_marker(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("GRAPH_MAX_NODES", "10")
    get_settings.cache_clear()

    db_url = f"sqlite+pysqlite:///{tmp_path / 's13_cap.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    now = datetime.now(timezone.utc)

    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Cap"))
        session.add(
            CloudAccount(
                id="acc-1",
                tenant_id="t-1",
                workspace_id="ws-1",
                provider="aws",
                account_id="123456789012",
                display_name="Cap",
                status="connected",
                source="test",
            )
        )
        root = Resource(
            id="root-1",
            tenant_id="t-1",
            workspace_id="ws-1",
            cloud_account_id="acc-1",
            provider="aws",
            account_id="123456789012",
            region="us-east-1",
            resource_type="ec2_instance",
            native_id="i-root",
            state="running",
            tags={},
            native_payload={},
            first_observed_at=now,
            last_observed_at=now,
            collected_at=now,
            source="test",
        )
        session.add(root)
        for idx in range(25):
            nid = f"vol-{idx}"
            session.add(
                Resource(
                    id=nid,
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    provider="aws",
                    account_id="123456789012",
                    region="us-east-1",
                    resource_type="ebs_volume",
                    native_id=nid,
                    state="in-use",
                    tags={},
                    native_payload={},
                    first_observed_at=now,
                    last_observed_at=now,
                    collected_at=now,
                    source="test",
                )
            )
            session.add(
                ResourceRelationship(
                    id=str(uuid.uuid4()),
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id="acc-1",
                    source_resource_id="root-1",
                    target_resource_id=nid,
                    edge_type="attached_volume",
                    source_api="ec2:DescribeInstances",
                    region="us-east-1",
                    collected_at=now,
                    source="ec2:DescribeInstances",
                )
            )
        session.commit()

    client = TestClient(app)
    r = client.get("/api/resources/root-1/graph?depth=2", headers={"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"})
    assert r.status_code == 200
    body = r.json()
    assert body["truncated"] is True
    assert len(body["nodes"]) == 10
    get_settings.cache_clear()
