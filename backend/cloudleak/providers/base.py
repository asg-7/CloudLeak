"""Provider-neutral abstraction interfaces for multi-cloud expansion (PRD §4, FR-13)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from cloudleak.billing.base import BillingLineItem
from cloudleak.collectors.base import CollectedResource
from cloudleak.types import CostBasis


class ProviderResourceMapper(ABC):
    """Maps native provider payloads into Resource records while preserving native_payload."""

    provider_name: str

    @abstractmethod
    def map_resource(
        self,
        account_id: str,
        region: str,
        native_type: str,
        native_payload: dict[str, Any],
        collected_at: datetime,
    ) -> CollectedResource:
        """Map a single native resource without forcing incompatible provider equivalences."""


class ProviderCollector(ABC):
    """Provider-neutral collector contract."""

    provider_name: str
    collector_name: str

    @abstractmethod
    def collect(
        self,
        account_id: str,
        regions: list[str],
        client: Any,
        collected_at: datetime,
    ) -> list[CollectedResource]:
        """Collect read-only normalized resources with preserved native_payload."""


class ProviderBillingSource(ABC):
    """Provider-neutral billing ingestion contract."""

    provider_name: str
    source_name: str

    @abstractmethod
    def fetch_cost_records(
        self,
        account_id: str,
        period_start: datetime,
        period_end: datetime,
        cost_basis: CostBasis = "unblended",
    ) -> tuple[list[BillingLineItem], str]:
        """Fetch normalized billing records with explicit currency and cost_basis."""


class ProviderPricingSource(ABC):
    """Provider-neutral pricing catalog contract."""

    provider_name: str

    @abstractmethod
    def fetch_catalog_entries(self, region: str) -> list[dict[str, Any]]:
        """Return versioned, timestamped pricing entries for pricing_catalog."""
