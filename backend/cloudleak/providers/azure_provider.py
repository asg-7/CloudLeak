"""Azure Provider implementation: RBAC verification, collectors, billing, and retail pricing."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cloudleak.billing.base import BillingLineItem
from cloudleak.collectors.base import CollectedResource
from cloudleak.providers.base import (
    ProviderBillingSource,
    ProviderCollector,
    ProviderPricingSource,
    ProviderResourceMapper,
)
from cloudleak.types import CostBasis

ALLOWED_AZURE_READ_ONLY_ROLES = {"Reader", "Cost Management Reader", "Monitoring Reader"}
FORBIDDEN_AZURE_ROLES = {"Owner", "Contributor", "User Access Administrator"}


def validate_azure_rbac_roles(roles: list[str]) -> list[str]:
    """Enforce read-only RBAC roles only (reject Contributor / Owner)."""
    for role in roles:
        if role in FORBIDDEN_AZURE_ROLES:
            raise ValueError(f"Mutating Azure RBAC role '{role}' is forbidden. Use Reader / Cost Management Reader only.")
    if "Reader" not in roles:
        raise ValueError("Azure 'Reader' RBAC role is required.")
    return roles


class AzureResourceMapper(ProviderResourceMapper):
    """Maps Azure ARM resource payloads while preserving native_payload without forced AWS equivalence."""

    provider_name = "azure"

    _TYPE_MAP = {
        "Microsoft.Compute/virtualMachines": "azure_vm",
        "Microsoft.Compute/disks": "azure_managed_disk",
        "Microsoft.Compute/snapshots": "azure_disk_snapshot",
        "Microsoft.Sql/servers/databases": "azure_sql_db",
        "Microsoft.DBforPostgreSQL/flexibleServers": "azure_postgres_db",
        "Microsoft.Storage/storageAccounts": "azure_blob_storage",
        "Microsoft.Network/loadBalancers": "azure_load_balancer",
        "Microsoft.Network/applicationGateways": "azure_application_gateway",
    }

    def map_resource(
        self,
        account_id: str,
        region: str,
        native_type: str,
        native_payload: dict[str, Any],
        collected_at: datetime,
    ) -> CollectedResource:
        norm_type = self._TYPE_MAP.get(native_type, native_type.lower().replace("/", "_"))
        native_id = str(native_payload.get("id") or native_payload.get("name"))
        return CollectedResource(
            provider="azure",
            account_id=account_id,
            region=str(native_payload.get("location") or region),
            resource_type=norm_type,
            native_id=native_id,
            arn=None,  # Azure uses Resource URI in native_id/native_payload, never forced ARN
            name=str(native_payload.get("name") or native_id),
            state=str(native_payload.get("state") or native_payload.get("provisioningState") or "Succeeded"),
            tags=dict(native_payload.get("tags") or {}),
            native_payload=dict(native_payload),
            source=f"azure:{native_type}",
            collected_at=collected_at,
        )


class AzureCollector(ProviderCollector):
    """Read-only Azure collector using AzureResourceMapper across VM, Disk, Snapshot, SQL, Blob metadata, and LB/AppGW."""

    provider_name = "azure"
    collector_name = "azure_inventory"

    def __init__(self, mapper: AzureResourceMapper | None = None) -> None:
        self.mapper = mapper or AzureResourceMapper()

    def collect(
        self,
        account_id: str,
        regions: list[str],
        client: Any,
        collected_at: datetime,
    ) -> list[CollectedResource]:
        resources: list[CollectedResource] = []
        raw_items: list[dict[str, Any]] = client.list_resources(subscription_id=account_id)
        for item in raw_items:
            loc = str(item.get("location") or "global")
            if regions and loc not in regions and loc != "global":
                continue
            resources.append(
                self.mapper.map_resource(
                    account_id=account_id,
                    region=loc,
                    native_type=item["type"],
                    native_payload=item,
                    collected_at=collected_at,
                )
            )
        return resources


class AzureCostManagementSource(ProviderBillingSource):
    """Azure Cost Management API billing source."""

    provider_name = "azure"
    source_name = "azure:CostManagementQuery"

    def __init__(self, fixture_data: dict[str, Any] | None = None) -> None:
        self.fixture_data = fixture_data or {}

    def fetch_cost_records(
        self,
        account_id: str,
        period_start: datetime,
        period_end: datetime,
        cost_basis: CostBasis = "unblended",
    ) -> tuple[list[BillingLineItem], str]:
        items: list[BillingLineItem] = []
        for row in self.fixture_data.get("rows", []):
            p_start = datetime.fromisoformat(row["period_start"]).replace(tzinfo=timezone.utc)
            p_end = datetime.fromisoformat(row["period_end"]).replace(tzinfo=timezone.utc)
            items.append(
                BillingLineItem(
                    billing_period_start=p_start,
                    billing_period_end=p_end,
                    service=row["service_name"],
                    region=row.get("resource_location", "global"),
                    usage_type=row.get("meter_subcategory", ""),
                    linked_account=account_id,
                    amount=float(row["cost"]),
                    currency=row.get("currency", "USD"),
                    cost_basis=cost_basis,
                    tags=row.get("tags", {}),
                    source=self.source_name,
                )
            )
        return items, f"azure://subscriptions/{account_id}/costmanagement"


class AzureRetailPricesSource(ProviderPricingSource):
    """Azure Retail Prices API source."""

    provider_name = "azure"

    def __init__(self, fixture_path: Path | None = None, entries: list[dict[str, Any]] | None = None) -> None:
        self.fixture_path = fixture_path
        self.entries = entries

    def fetch_catalog_entries(self, region: str) -> list[dict[str, Any]]:
        if self.entries is not None:
            raw = self.entries
        elif self.fixture_path is not None:
            raw = json.loads(self.fixture_path.read_text(encoding="utf-8")).get("pricing_entries", [])
        else:
            raw = []
        return [e for e in raw if e.get("region") == region]
