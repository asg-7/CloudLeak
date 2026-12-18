"""Sprint 1 AWS Read-Only Connection, Security, Redaction, Audit, and CLI Probe Tests."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cloudleak.aws.sts_client import FixtureAwsProbeBackend
from cloudleak.cli.probe import run_probe
from cloudleak.db.base import Base
from cloudleak.db.models import AuditEvent, CloudAccount, CloudConnection, Workspace
from cloudleak.main import create_app
from cloudleak.middleware.redact import SecretRedactionFilter

ROOT = Path(__file__).resolve().parents[2]
STS_FIXTURE = ROOT / "fixtures" / "aws" / "sts_scenarios.json"


def _setup_app(tmp_path: Path, scenario: str = "success"):
    db_url = f"sqlite+pysqlite:///{tmp_path / f's1_{scenario}.db'}"
    backend = FixtureAwsProbeBackend(STS_FIXTURE, scenario=scenario)
    app = create_app(database_url=db_url, aws_probe_backend=backend)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        session.add_all(
            [
                Workspace(id="ws-1", tenant_id="tenant-1", name="Workspace 1"),
                Workspace(id="ws-2", tenant_id="tenant-2", name="Workspace 2"),
            ]
        )
        session.commit()
    return app


def test_connect_test_list_revoke_lifecycle_and_audit(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    app = _setup_app(tmp_path, scenario="success")
    client = TestClient(app)
    headers_1 = {"X-Tenant-Id": "tenant-1", "X-Workspace-Id": "ws-1"}

    # Install filter on pytest's caplog handler to verify real log redaction
    for h in logging.getLogger().handlers:
        h.addFilter(SecretRedactionFilter())

    with caplog.at_level(logging.DEBUG):
        res_connect = client.post(
            "/api/cloud-accounts/aws/connect",
            json={
                "display_name": "Prod AWS",
                "account_id": "123456789012",
                "role_arn": "arn:aws:iam::123456789012:role/CloudLeakReadOnlyRole",
            },
            headers=headers_1,
        )
        assert res_connect.status_code == 201
        assert res_connect.headers.get("X-Request-Id")
        body = res_connect.json()
        assert body["status"] == "pending"
        assert body["external_id"].startswith("cl-ext-")
        acct_id = body["id"]

        res_test = client.post(f"/api/cloud-accounts/{acct_id}/test", headers=headers_1)
        assert res_test.status_code == 200
        test_body = res_test.json()
        assert test_body["status"] == "connected"
        assert test_body["assumed_account_id"] == "123456789012"
        assert all(p["status"] == "OK" for p in test_body["permissions"])

        # Secrets must never appear in API responses or logs
        combined_resp = res_connect.text + res_test.text
        for secret_token in ("ASIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI", "EXAMPLE_SESSION_TOKEN"):
            assert secret_token not in combined_resp
            assert secret_token not in caplog.text

        # List should not expose external_id or encrypted fields
        res_list = client.get("/api/cloud-accounts", headers=headers_1)
        assert res_list.status_code == 200
        assert res_list.json()["total"] == 1
        assert res_list.json()["items"][0]["external_id"] is None

        # Revoke / disconnect
        res_del = client.delete(f"/api/cloud-accounts/{acct_id}", headers=headers_1)
        assert res_del.status_code == 200
        assert res_del.json()["status"] == "revoked"
        assert len(res_del.json()["revocation_instructions"]) >= 2

        # Next /test after revocation fails cleanly
        res_retest = client.post(f"/api/cloud-accounts/{acct_id}/test", headers=headers_1)
        assert res_retest.status_code == 400

    # Verify audit events
    with app.state.session_factory() as session:
        events = [e.event_type for e in session.query(AuditEvent).order_by(AuditEvent.collected_at).all()]
        assert "connection.created" in events
        assert "connection.used" in events
        assert "connection.revoked" in events
        assert "connection.test_failed" in events
        conn = session.query(CloudConnection).filter_by(cloud_account_id=acct_id).one()
        assert "CloudLeakReadOnlyRole" not in conn.role_arn_encrypted  # Encrypted at rest


def test_missing_permission_and_failed_test_not_connected(tmp_path: Path) -> None:
    app = _setup_app(tmp_path, scenario="missing_billing_permission")
    client = TestClient(app)
    headers_1 = {"X-Tenant-Id": "tenant-1", "X-Workspace-Id": "ws-1"}

    r1 = client.post(
        "/api/cloud-accounts/aws/connect",
        json={
            "display_name": "Missing Billing",
            "account_id": "123456789012",
            "role_arn": "arn:aws:iam::123456789012:role/CloudLeakReadOnlyRole",
        },
        headers=headers_1,
    )
    acct_id = r1.json()["id"]

    r2 = client.post(f"/api/cloud-accounts/{acct_id}/test", headers=headers_1)
    assert r2.status_code == 200
    assert r2.json()["status"] == "failed"
    billing_perm = [p for p in r2.json()["permissions"] if p["collector_name"] == "billing"][0]
    assert billing_perm["status"] == "MISSING"
    assert "ce:GetCostAndUsage" in billing_perm["missing_actions"]

    with app.state.session_factory() as session:
        acct = session.get(CloudAccount, acct_id)
        assert acct is not None
        assert acct.status != "connected"


def test_access_denied_and_tenant_isolation_and_input_validation(tmp_path: Path) -> None:
    app = _setup_app(tmp_path, scenario="access_denied")
    client = TestClient(app)
    headers_1 = {"X-Tenant-Id": "tenant-1", "X-Workspace-Id": "ws-1"}
    headers_2 = {"X-Tenant-Id": "tenant-2", "X-Workspace-Id": "ws-2"}

    # Reject root ARN and bad account ID
    bad_root = client.post(
        "/api/cloud-accounts/aws/connect",
        json={
            "display_name": "Root",
            "account_id": "123456789012",
            "role_arn": "arn:aws:iam::123456789012:root",
        },
        headers=headers_1,
    )
    assert bad_root.status_code == 422

    bad_acct = client.post(
        "/api/cloud-accounts/aws/connect",
        json={
            "display_name": "Bad",
            "account_id": "12345",
            "role_arn": "arn:aws:iam::123456789012:role/MyRole",
        },
        headers=headers_1,
    )
    assert bad_acct.status_code == 422

    # Valid connect in tenant-1
    r1 = client.post(
        "/api/cloud-accounts/aws/connect",
        json={
            "display_name": "Tenant1",
            "account_id": "123456789012",
            "role_arn": "arn:aws:iam::123456789012:role/MyRole",
        },
        headers=headers_1,
    )
    acct_id = r1.json()["id"]

    # Access denied on /test leaves status failed
    r_test = client.post(f"/api/cloud-accounts/{acct_id}/test", headers=headers_1)
    assert r_test.status_code == 400

    # Tenant-2 cannot list, test, or delete Tenant-1's account
    assert client.get("/api/cloud-accounts", headers=headers_2).json()["total"] == 0
    assert client.post(f"/api/cloud-accounts/{acct_id}/test", headers=headers_2).status_code == 404
    assert client.delete(f"/api/cloud-accounts/{acct_id}", headers=headers_2).status_code == 404


def test_cli_probe_with_throttling_backoff() -> None:
    summary = run_probe(
        role_arn="arn:aws:iam::123456789012:role/CloudLeakReadOnlyRole",
        external_id="cl-ext-1234567890abcdef",
        fixture_file=str(STS_FIXTURE),
        scenario="throttled_then_success",
    )
    assert summary["assumed_account_id"] == "123456789012"
    assert summary["attempts"] == 3
    assert len(summary["permissions"]) == 3
    assert len(summary["unsupported_services"]) >= 1
