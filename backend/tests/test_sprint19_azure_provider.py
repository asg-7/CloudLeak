"""Sprint 19 Azure Connector, Security Parity, End-to-End Sync, and Cross-Provider Contract Tests."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cloudleak.billing.base import ingest_billing_period
from cloudleak.db.base import Base
from cloudleak.db.models import CloudAccount, CostRecord, Resource, Workspace
from cloudleak.db.tenant import TenantContext
from cloudleak.main import create_app
from cloudleak.middleware.redact import SecretRedactionFilter
from cloudleak.providers.aws_provider import AWSContractCollector
from cloudleak.providers.azure_provider import (
    AzureCollector,
    AzureCostManagementSource,
    AzureRetailPricesSource,
)

ROOT = Path(__file__).resolve().parents[2]
AZURE_FIXTURE = ROOT / "fixtures" / "azure" / "azure_happy.json"


class _AzureFixtureClient:
    def __init__(self, items: list[dict]) -> None:
        self._items = items

    def list_resources(self, subscription_id: str) -> list[dict]:
        return self._items


class _AWSFixtureClient:
    def __init__(self, items: list[dict]) -> None:
        self._items = items

    def list_resources(self, account_id: str) -> list[dict]:
        return self._items


def test_azure_security_parity_rejects_contributor_and_redacts_secret(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's19_az_sec.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    with app.state.session_factory() as session:
        session.add_all(
            [
                Workspace(id="ws-1", tenant_id="t-1", name="Azure 1"),
                Workspace(id="ws-2", tenant_id="t-2", name="Azure 2"),
            ]
        )
        session.commit()

    for h in logging.getLogger().handlers:
        h.addFilter(SecretRedactionFilter())

    client = TestClient(app)
    headers_1 = {"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"}
    headers_2 = {"X-Tenant-Id": "t-2", "X-Workspace-Id": "ws-2"}

    # Contributor / Owner RBAC must be rejected
    bad_rbac = client.post(
        "/api/cloud-accounts/azure/connect",
        json={
            "display_name": "Bad RBAC",
            "subscription_id": "11111111-2222-3333-4444-555555555555",
            "azure_tenant_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            "client_id": "cccccccc-1111-2222-3333-444444444444",
            "client_secret": "super-secret-azure-sp-value",
            "rbac_roles": ["Contributor"],
        },
        headers=headers_1,
    )
    assert bad_rbac.status_code == 400
    assert "forbidden" in bad_rbac.text.lower()

    # Valid Reader + Cost Management Reader connection
    with caplog.at_level(logging.DEBUG):
        ok_conn = client.post(
            "/api/cloud-accounts/azure/connect",
            json={
                "display_name": "Prod Azure",
                "subscription_id": "11111111-2222-3333-4444-555555555555",
                "azure_tenant_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
                "client_id": "cccccccc-1111-2222-3333-444444444444",
                "client_secret": "super-secret-azure-sp-value",
                "rbac_roles": ["Reader", "Cost Management Reader"],
            },
            headers=headers_1,
        )
        assert ok_conn.status_code == 201
        acct_id = ok_conn.json()["id"]
        assert ok_conn.json()["provider"] == "azure"

        test_resp = client.post(f"/api/cloud-accounts/{acct_id}/test", headers=headers_1)
        assert test_resp.status_code == 200
        assert test_resp.json()["status"] == "connected"

        # Never leak client_secret in response or logs
        assert "super-secret-azure-sp-value" not in (ok_conn.text + test_resp.text + caplog.text)

    # Tenant 2 cannot see or test Tenant 1's Azure account
    assert client.get("/api/cloud-accounts", headers=headers_2).json()["total"] == 0
    assert client.post(f"/api/cloud-accounts/{acct_id}/test", headers=headers_2).status_code == 404


def test_azure_e2e_sync_billing_pricing_and_cross_provider_contract(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's19_e2e.db'}"
    app = create_app(database_url=db_url)
    Base.metadata.create_all(app.state.engine)
    az_data = json.loads(AZURE_FIXTURE.read_text(encoding="utf-8"))
    now = datetime(2026, 12, 18, 12, 0, 0, tzinfo=timezone.utc)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")

    # Shared contract test against BOTH AWS and Azure collectors (zero AWS leakage)
    aws_col = AWSContractCollector()
    az_col = AzureCollector()

    aws_res = aws_col.collect(
        "123456789012",
        ["us-east-1"],
        _AWSFixtureClient(
            [{"native_id": "i-1", "type": "ec2_instance", "region": "us-east-1", "state": "running", "tags": {"owner": "a"}}]
        ),
        now,
    )
    az_res = az_col.collect(
        "11111111-2222-3333-4444-555555555555",
        ["eastus", "westus2"],
        _AzureFixtureClient(az_data["resources"]),
        now,
    )

    for col_out, expected_provider in [(aws_res, "aws"), (az_res, "azure")]:
        assert len(col_out) >= 1
        for r in col_out:
            assert r.provider == expected_provider
            assert r.account_id
            assert r.region
            assert r.collected_at == now
            assert r.source
            assert isinstance(r.native_payload, dict) and len(r.native_payload) > 0

    # Verify Azure native_payload preserved without forced AWS fields
    vm = next(r for r in az_res if r.resource_type == "azure_vm")
    assert vm.arn is None
    assert vm.native_payload["vmSize"] == "Standard_D2s_v5"
    assert vm.native_payload["resourceGroup"] == "rg-prod"

    # Persist Azure resources + Azure billing + Azure retail pricing
    with app.state.session_factory() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="MultiCloud"))
        acct = CloudAccount(
            id="az-acct-1",
            tenant_id="t-1",
            workspace_id="ws-1",
            provider="azure",
            account_id="11111111-2222-3333-4444-555555555555",
            display_name="Azure Prod",
            status="connected",
            source="azure:ServicePrincipal",
        )
        session.add(acct)
        session.flush()
        for r in az_res:
            session.add(
                Resource(
                    tenant_id="t-1",
                    workspace_id="ws-1",
                    cloud_account_id=acct.id,
                    provider=r.provider,
                    account_id=r.account_id,
                    region=r.region,
                    resource_type=r.resource_type,
                    native_id=r.native_id,
                    arn=r.arn,
                    name=r.name,
                    state=r.state,
                    tags=r.tags,
                    native_payload=r.native_payload,
                    first_observed_at=now,
                    last_observed_at=now,
                    collected_at=now,
                    source=r.source,
                )
            )
        session.commit()

        ingest_billing_period(
            session,
            ctx,
            acct,
            AzureCostManagementSource(az_data["billing"]),
            datetime(2026, 12, 1, tzinfo=timezone.utc),
            datetime(2026, 12, 2, tzinfo=timezone.utc),
        )
        assert session.query(CostRecord).filter_by(cloud_account_id=acct.id).count() == 1

    prices = AzureRetailPricesSource(fixture_path=AZURE_FIXTURE).fetch_catalog_entries("eastus")
    assert len(prices) == 1
    assert prices[0]["sku"] == "Standard_D2s_v5"

    client = TestClient(app)
    r_inv = client.get(
        "/api/accounts/az-acct-1/resources?provider=azure",
        headers={"X-Tenant-Id": "t-1", "X-Workspace-Id": "ws-1"},
    )
    assert r_inv.status_code == 200
    assert r_inv.json()["total"] == 6
