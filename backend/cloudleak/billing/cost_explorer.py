"""AWS Cost Explorer BillingSource implementation (live boto3 + fixture-backed)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cloudleak.aws.sts_client import RetryableThrottlingError, run_with_backoff
from cloudleak.billing.base import BillingLineItem, BillingSource
from cloudleak.types import CostBasis


class CostExplorerSource(BillingSource):
    """Pulls AWS Cost Explorer GetCostAndUsage with retry/backoff."""

    source_name = "ce:GetCostAndUsage"

    def __init__(self, fixture_data: dict[str, Any] | None = None, client_fn=None) -> None:
        self.fixture_data = fixture_data
        self.client_fn = client_fn
        self._attempts = 0

    def fetch_cost_records(
        self,
        account_id: str,
        period_start: datetime,
        period_end: datetime,
        cost_basis: CostBasis = "unblended",
    ) -> tuple[list[BillingLineItem], str]:
        metric_map = {
            "unblended": "UnblendedCost",
            "amortized": "AmortizedCost",
            "blended": "BlendedCost",
        }
        ce_metric = metric_map[cost_basis]

        def _call() -> dict[str, Any]:
            self._attempts += 1
            if self.fixture_data is not None:
                if self.fixture_data.get("error") == "Throttling" and self._attempts < self.fixture_data.get("succeed_on_attempt", 3):
                    raise RetryableThrottlingError("Cost Explorer throttled")
                return self.fixture_data
            if self.client_fn is not None:
                return self.client_fn(account_id, period_start, period_end, ce_metric)
            import boto3

            ce = boto3.client("ce", region_name="us-east-1")
            return ce.get_cost_and_usage(
                TimePeriod={
                    "Start": period_start.strftime("%Y-%m-%d"),
                    "End": period_end.strftime("%Y-%m-%d"),
                },
                Granularity="DAILY",
                Metrics=[ce_metric],
                GroupBy=[
                    {"Type": "DIMENSION", "Key": "SERVICE"},
                    {"Type": "DIMENSION", "Key": "REGION"},
                ],
            )

        resp, _ = run_with_backoff(_call, base_delay=0.001)
        items: list[BillingLineItem] = []

        for result in resp.get("ResultsByTime", []):
            p_start = datetime.fromisoformat(result["TimePeriod"]["Start"]).replace(tzinfo=timezone.utc)
            p_end = datetime.fromisoformat(result["TimePeriod"]["End"]).replace(tzinfo=timezone.utc)
            for group in result.get("Groups", []):
                keys = group.get("Keys", [])
                service = keys[0] if len(keys) > 0 else "Unknown"
                region = keys[1] if len(keys) > 1 else "global"
                meta = group.get("Meta", {})
                metrics = group.get("Metrics", {})
                metric_obj = metrics.get(ce_metric) or next(iter(metrics.values()), {"Amount": "0", "Unit": "USD"})
                items.append(
                    BillingLineItem(
                        billing_period_start=p_start,
                        billing_period_end=p_end,
                        service=service,
                        region=region or "global",
                        usage_type=meta.get("usage_type", ""),
                        linked_account=meta.get("linked_account", ""),
                        amount=float(metric_obj["Amount"]),
                        currency=metric_obj.get("Unit", "USD"),
                        cost_basis=cost_basis,
                        tags=meta.get("tags", {}),
                        source=self.source_name,
                    )
                )

        raw_ref = f"ce://{account_id}/{period_start.strftime('%Y-%m-%d')}_{period_end.strftime('%Y-%m-%d')}/{cost_basis}"
        return items, raw_ref
