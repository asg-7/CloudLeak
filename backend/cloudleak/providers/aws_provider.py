"""AWS adapter implementing ProviderResourceMapper and ProviderCollector for cross-provider contract parity."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from cloudleak.collectors.base import CollectedResource
from cloudleak.providers.base import ProviderCollector, ProviderResourceMapper


class AWSResourceMapper(ProviderResourceMapper):
    """Maps raw AWS resource dicts into CollectedResource while preserving native_payload."""

    provider_name = "aws"

    def map_resource(
        self,
        account_id: str,
        region: str,
        native_type: str,
        native_payload: dict[str, Any],
        collected_at: datetime,
    ) -> CollectedResource:
        native_id = str(native_payload.get("native_id") or native_payload.get("id"))
        return CollectedResource(
            provider="aws",
            account_id=account_id,
            region=region,
            resource_type=native_type,
            native_id=native_id,
            arn=native_payload.get("arn"),
            name=native_payload.get("name") or native_id,
            state=str(native_payload.get("state") or "active"),
            tags=dict(native_payload.get("tags") or {}),
            native_payload=dict(native_payload),
            source=f"aws:{native_type}",
            collected_at=collected_at,
        )


class AWSContractCollector(ProviderCollector):
    """ProviderCollector adapter for AWS contract parity tests."""

    provider_name = "aws"
    collector_name = "aws_inventory"

    def __init__(self, mapper: AWSResourceMapper | None = None) -> None:
        self.mapper = mapper or AWSResourceMapper()

    def collect(
        self,
        account_id: str,
        regions: list[str],
        client: Any,
        collected_at: datetime,
    ) -> list[CollectedResource]:
        return [
            self.mapper.map_resource(
                account_id=account_id,
                region=item["region"],
                native_type=item["type"],
                native_payload=item,
                collected_at=collected_at,
            )
            for item in client.list_resources(account_id=account_id)
            if not regions or item["region"] in regions
        ]
