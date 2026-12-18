"""Collector framework base classes, deterministic upsert, and sync runner."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Protocol

from cloudleak.aws.sts_client import RetryableAwsError, RetryableThrottlingError, run_with_backoff
from cloudleak.types import CollectorStatus


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CollectorPermissionError(PermissionError):
    """Raised when a collector lacks required read-only permissions."""


@dataclass
class CollectedResource:
    provider: str
    account_id: str
    region: str
    resource_type: str
    native_id: str
    arn: str | None
    name: str | None
    state: str
    tags: dict[str, str]
    native_payload: dict[str, Any]
    source: str
    collected_at: datetime


@dataclass
class CollectedRelationship:
    source_resource_key: tuple[str, str, str, str, str]  # (provider, account_id, region, type, native_id)
    target_resource_key: tuple[str, str, str, str, str]
    edge_type: str
    source_api: str
    region: str
    collected_at: datetime


@dataclass
class CollectorResult:
    collector_name: str
    status: CollectorStatus
    resources: list[CollectedResource] = field(default_factory=list)
    relationships: list[CollectedRelationship] = field(default_factory=list)
    api_calls_used: int = 0
    error_message: str | None = None
    region: str = "global"


class CollectorClientProvider(Protocol):
    """Protocol providing read-only cloud API responses (boto3 or fixture-backed)."""

    def call(self, service: str, operation: str, region: str, **kwargs: Any) -> dict[str, Any]: ...


class FixtureCollectorClientProvider:
    """Deterministic fixture-backed API response provider for collector tests."""

    def __init__(self, fixtures: dict[str, Any]) -> None:
        self.fixtures = fixtures
        self._attempts: dict[tuple[str, str, str], int] = {}

    def call(self, service: str, operation: str, region: str, **kwargs: Any) -> dict[str, Any]:
        key = (service, operation, region)
        self._attempts[key] = self._attempts.get(key, 0) + 1
        attempt = self._attempts[key]

        op_key = f"{service}:{operation}"
        entry = self.fixtures.get(op_key, {})
        if region in entry and isinstance(entry[region], dict):
            entry = entry[region]

        if isinstance(entry, dict) and entry.get("error"):
            err = entry["error"]
            if err == "Throttling" and attempt < entry.get("succeed_on_attempt", 99):
                raise RetryableThrottlingError(f"Throttled calling {op_key} in {region}")
            if err == "AccessDenied":
                raise CollectorPermissionError(f"AccessDenied calling {op_key} in {region}")
            if err == "TransientError" and attempt < entry.get("succeed_on_attempt", 99):
                raise RetryableAwsError(f"Transient error calling {op_key} in {region}")
            if err not in {"Throttling", "TransientError"}:
                raise RuntimeError(str(err))

        return entry if isinstance(entry, dict) else {}


class BaseCollector(ABC):
    """Abstract base class for all read-only CloudLeak resource collectors."""

    collector_name: str
    required_permissions: tuple[str, ...]
    supported_regions: tuple[str, ...] = ("us-east-1", "us-west-2")
    source_api: str
    managed_resource_types: tuple[str, ...]

    def execute(
        self,
        account_id: str,
        regions: list[str],
        client: CollectorClientProvider,
        collected_at: datetime | None = None,
        api_budget_remaining: int = 250,
    ) -> CollectorResult:
        ts = collected_at or _utcnow()
        all_resources: list[CollectedResource] = []
        all_relationships: list[CollectedRelationship] = []
        api_calls = 0
        partial_errors: list[str] = []

        for region in regions:
            if api_calls >= api_budget_remaining:
                return CollectorResult(
                    collector_name=self.collector_name,
                    status="budget_exceeded",
                    resources=all_resources,
                    relationships=all_relationships,
                    api_calls_used=api_calls,
                    error_message=f"API call budget reached before region {region}",
                    region=region,
                )
            try:
                res, rels, calls = self.collect_region(account_id, region, client, ts)
                all_resources.extend(res)
                all_relationships.extend(rels)
                api_calls += calls
            except CollectorPermissionError as exc:
                partial_errors.append(str(exc))
            except Exception as exc:
                partial_errors.append(f"{region}: {exc}")

        if partial_errors and not all_resources and len(partial_errors) >= len(regions):
            return CollectorResult(
                collector_name=self.collector_name,
                status="failed",
                resources=[],
                relationships=[],
                api_calls_used=api_calls,
                error_message="; ".join(partial_errors),
            )
        if partial_errors:
            return CollectorResult(
                collector_name=self.collector_name,
                status="partial",
                resources=all_resources,
                relationships=all_relationships,
                api_calls_used=api_calls,
                error_message="; ".join(partial_errors),
            )
        return CollectorResult(
            collector_name=self.collector_name,
            status="ok",
            resources=all_resources,
            relationships=all_relationships,
            api_calls_used=api_calls,
        )

    @abstractmethod
    def collect_region(
        self,
        account_id: str,
        region: str,
        client: CollectorClientProvider,
        collected_at: datetime,
    ) -> tuple[list[CollectedResource], list[CollectedRelationship], int]:
        """Collect normalized resources and relationships for one region."""

    @staticmethod
    def _call_with_retry(
        fn: Callable[[], dict[str, Any]],
        *,
        max_attempts: int = 4,
    ) -> tuple[dict[str, Any], int]:
        return run_with_backoff(fn, max_attempts=max_attempts, base_delay=0.001)
