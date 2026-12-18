"""Sprint 18 Final DoD Security Audits: Zero Mutation Paths, Tenant Isolation, Credential Handling."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cloudleak.aws.sts_client import FixtureAwsProbeBackend
from cloudleak.collectors.base import FixtureCollectorClientProvider
from cloudleak.db.base import Base
from cloudleak.db.models import CloudAccount, Workspace
from cloudleak.main import create_app
from cloudleak.middleware.redact import SecretRedactionFilter

ROOT = Path(__file__).resolve().parents[2]
STS_FIXTURE = ROOT / "fixtures" / "aws" / "sts_scenarios.json"
MVP_FIXTURE = ROOT / "fixtures" / "aws" / "mvp_all_services.json"


def test_zero_mutation_paths() -> None:
    # 1. Verify all IAM policies contain zero mutating prefixes
    forbidden = (
        "delete", "stop", "start", "reboot", "modify", "put",
        "create", "attach", "detach", "terminate", "revoke", "authorize",
    )
    for pol_path in (ROOT / "backend" / "policies").glob("*.json"):
        doc = json.loads(pol_path.read_text(encoding="utf-8"))
        for stmt in doc["Statement"]:
            for action in stmt["Action"]:
                op = action.split(":", 1)[1].lower()
                assert not any(op.startswith(f) for f in forbidden), f"Mutating IAM action in {pol_path}: {action}"

    # 2. Verify backend Python code calls zero mutating cloud SDK operations
    mutating_sdk_re = re.compile(
        r"\.(delete_(?!metric_samples|resource_observations|superseded_cost_records)|terminate_|stop_|start_|reboot_|modify_|put_|create_(?!all|engine|app)|attach_|detach_|revoke_|authorize_)"
    )
    for py_file in (ROOT / "backend" / "cloudleak").rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        assert not mutating_sdk_re.search(content), f"Mutating cloud SDK call pattern found in {py_file}"


def test_tenant_isolation_all_endpoints(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's18_iso.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        session.add_all(
            [
                Workspace(id="ws-a", tenant_id="t-a", name="Tenant A"),
                Workspace(id="ws-b", tenant_id="t-b", name="Tenant B"),
                CloudAccount(
                    id="acc-a",
                    tenant_id="t-a",
                    workspace_id="ws-a",
                    provider="aws",
                    account_id="111111111111",
                    display_name="Acct A",
                    status="connected",
                    source="test",
                ),
            ]
        )
        session.commit()

    client = TestClient(app)
    headers_b = {"X-Tenant-Id": "t-b", "X-Workspace-Id": "ws-b"}

    # Tenant B must receive 404 (or empty list on collection endpoints) for Tenant A's resources
    assert client.get("/api/cloud-accounts", headers=headers_b).json()["total"] == 0
    for path in [
        "/api/accounts/acc-a/resources",
        "/api/accounts/acc-a/costs",
        "/api/accounts/acc-a/findings",
        "/api/accounts/acc-a/anomalies",
        "/api/accounts/acc-a/sync-status",
        "/api/accounts/acc-a/unsupported-services",
        "/api/accounts/acc-a/metrics/sync",
        "/api/accounts/acc-a/reports/weekly",
        "/api/accounts/acc-a/exports/findings",
        "/api/accounts/acc-a/exports/costs",
        "/api/resources/missing-id",
        "/api/resources/missing-id/graph",
        "/api/findings/missing-id",
        "/api/scenarios/missing-id",
    ]:
        resp = client.get(path, headers=headers_b)
        assert resp.status_code == 404, f"Expected 404 cross-tenant for {path}, got {resp.status_code}"

    # Tenant B cannot query Tenant A's workspace alerts
    assert client.get("/api/workspaces/ws-a/alerts", headers=headers_b).status_code == 404


def test_credential_handling_lifecycle(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's18_creds.db'}"
    app = create_app(
        database_url=db_url,
        aws_probe_backend=FixtureAwsProbeBackend(STS_FIXTURE, scenario="success"),
        collector_client_provider=FixtureCollectorClientProvider(json.loads(MVP_FIXTURE.read_text(encoding="utf-8"))),
    )
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Cred Audit"))
        session.commit()

    for h in logging.getLogger().handlers:
        h.addFilter(SecretRedactionFilter())

    client = TestClient(app)
    headers = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}
    responses_text: list[str] = []

    with caplog.at_level(logging.DEBUG):
        r1 = client.post(
            "/api/cloud-accounts/aws/connect",
            json={"display_name": "P", "account_id": "123456789012", "role_arn": "arn:aws:iam::123456789012:role/R"},
            headers=headers,
        )
        responses_text.append(r1.text)
        acct_id = r1.json()["id"]

        r2 = client.post(f"/api/cloud-accounts/{acct_id}/test", headers=headers)
        responses_text.append(r2.text)

        r3 = client.post(f"/api/accounts/{acct_id}/sync", headers={**headers, "Idempotency-Key": "s18-k1"})
        responses_text.append(r3.text)

        r4 = client.get("/api/cloud-accounts", headers=headers)
        responses_text.append(r4.text)

        r5 = client.delete(f"/api/cloud-accounts/{acct_id}", headers=headers)
        responses_text.append(r5.text)

    combined = "\n".join(responses_text) + "\n" + caplog.text
    for secret in ("ASIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI", "EXAMPLE_SESSION_TOKEN"):
        assert secret not in combined
