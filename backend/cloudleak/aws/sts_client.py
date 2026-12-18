"""AWS client abstractions, STS AssumeRole flow, and backoff helpers."""

from __future__ import annotations

import json
import logging
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Protocol

from botocore.exceptions import ClientError

from cloudleak.middleware.redact import redact_text

logger = logging.getLogger("cloudleak.aws")

SUPPORTED_MVP_SERVICES = ["ec2", "ebs", "rds", "s3_metadata", "elb"]
UNSUPPORTED_MVP_SERVICES = [
    {"service": "eks", "reason": "Deferred beyond MVP inventory"},
    {"service": "lambda", "reason": "Deferred beyond MVP inventory"},
    {"service": "dynamodb", "reason": "Deferred beyond MVP inventory"},
    {"service": "ecs", "reason": "Deferred unless explicitly enabled"},
]


class RetryableAwsError(Exception):
    """Raised when AWS returns a retryable throttling or transient 5xx error."""


class RetryableThrottlingError(RetryableAwsError):
    """Raised when AWS throttles an API call."""


def run_with_backoff(
    fn: Callable[[], Any],
    *,
    max_attempts: int = 4,
    base_delay: float = 0.05,
    sleep_fn: Callable[[float], None] = time.sleep,
    jitter_fn: Callable[[float, float], float] = random.uniform,
) -> tuple[Any, int]:
    """Execute fn with exponential backoff and jitter on throttling/transient errors. Returns (result, attempts)."""
    attempt = 0
    while True:
        attempt += 1
        try:
            return fn(), attempt
        except RetryableAwsError:
            if attempt >= max_attempts:
                raise
            delay = base_delay * (2 ** (attempt - 1)) + jitter_fn(0.0, base_delay)
            sleep_fn(delay)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"Throttling", "ThrottlingException", "RequestLimitExceeded", "TooManyRequestsException"}:
                if attempt >= max_attempts:
                    raise
                delay = base_delay * (2 ** (attempt - 1)) + jitter_fn(0.0, base_delay)
                sleep_fn(delay)
            else:
                raise


@dataclass
class CollectorPermissionCheck:
    collector_name: str
    status: str  # OK | MISSING
    missing_actions: list[str]


@dataclass
class RoleProbeResult:
    assumed_account_id: str
    role_arn: str
    permissions: list[CollectorPermissionCheck]
    unsupported_services: list[dict[str, str]]
    attempts: int
    error: str | None = None


class AwsProbeBackend(Protocol):
    """Abstraction over real boto3 STS/IAM or deterministic synthetic fixtures."""

    def assume_and_probe(self, role_arn: str, external_id: str) -> RoleProbeResult: ...


class Boto3AwsProbeBackend:
    """Real AWS STS AssumeRole + read-only collector permission probe."""

    def assume_and_probe(self, role_arn: str, external_id: str) -> RoleProbeResult:
        import boto3

        sts = boto3.client("sts")

        def _assume():
            return sts.assume_role(
                RoleArn=role_arn,
                RoleSessionName="cloudleak-readonly-probe",
                ExternalId=external_id,
                DurationSeconds=900,
            )

        resp, attempts = run_with_backoff(_assume)
        creds = resp["Credentials"]
        # Never log creds; construct ephemeral session strictly in memory.
        session = boto3.Session(
            aws_access_key_id=creds["AccessKeyId"],
            aws_secret_access_key=creds["SecretAccessKey"],
            aws_session_token=creds["SessionToken"],
        )
        ident = session.client("sts").get_caller_identity()
        account_id = ident["Account"]

        checks = [
            self._check_inventory(session),
            self._check_billing(session),
            self._check_metrics(session),
        ]
        return RoleProbeResult(
            assumed_account_id=account_id,
            role_arn=role_arn,
            permissions=checks,
            unsupported_services=list(UNSUPPORTED_MVP_SERVICES),
            attempts=attempts,
        )

    def _check_inventory(self, session: Any) -> CollectorPermissionCheck:
        missing: list[str] = []
        try:
            session.client("ec2", region_name="us-east-1").describe_regions(DryRun=False)
        except ClientError as exc:
            if "AccessDenied" in str(exc) or "UnauthorizedOperation" in str(exc):
                missing.append("ec2:DescribeRegions")
        try:
            session.client("s3").list_buckets()
        except ClientError as exc:
            if "AccessDenied" in str(exc):
                missing.append("s3:ListAllMyBuckets")
        return CollectorPermissionCheck(
            collector_name="inventory",
            status="MISSING" if missing else "OK",
            missing_actions=missing,
        )

    def _check_billing(self, session: Any) -> CollectorPermissionCheck:
        missing: list[str] = []
        try:
            session.client("ce", region_name="us-east-1").get_cost_and_usage(
                TimePeriod={"Start": "2026-01-01", "End": "2026-01-02"},
                Granularity="DAILY",
                Metrics=["UnblendedCost"],
            )
        except ClientError as exc:
            if "AccessDenied" in str(exc):
                missing.append("ce:GetCostAndUsage")
        return CollectorPermissionCheck(
            collector_name="billing",
            status="MISSING" if missing else "OK",
            missing_actions=missing,
        )

    def _check_metrics(self, session: Any) -> CollectorPermissionCheck:
        missing: list[str] = []
        try:
            session.client("cloudwatch", region_name="us-east-1").list_metrics(Namespace="AWS/EC2")
        except ClientError as exc:
            if "AccessDenied" in str(exc):
                missing.append("cloudwatch:ListMetrics")
        return CollectorPermissionCheck(
            collector_name="metrics",
            status="MISSING" if missing else "OK",
            missing_actions=missing,
        )


class FixtureAwsProbeBackend:
    """Deterministic fixture-backed STS + IAM probe backend for tests and offline CLI."""

    def __init__(self, fixture_path: Path, scenario: str = "success") -> None:
        self.fixture_path = fixture_path
        self.scenario = scenario
        self._call_count = 0

    def assume_and_probe(self, role_arn: str, external_id: str) -> RoleProbeResult:
        data = json.loads(self.fixture_path.read_text(encoding="utf-8"))
        scenarios = data["scenarios"]
        cfg = scenarios.get(self.scenario)
        if cfg is None:
            raise ValueError(f"Unknown fixture scenario: {self.scenario}")

        def _simulate() -> dict[str, Any]:
            self._call_count += 1
            if self.scenario == "throttled_then_success" and self._call_count < 3:
                raise RetryableThrottlingError("Rate exceeded")
            if cfg.get("sts_error"):
                raise PermissionError(cfg["sts_error"])
            if cfg.get("expected_external_id") and cfg["expected_external_id"] != external_id:
                raise PermissionError("AccessDenied: ExternalId mismatch on trust relationship.")
            return cfg

        resolved, attempts = run_with_backoff(_simulate, base_delay=0.001)
        # Simulate logging without leaking secrets (middleware redacts if anything slips)
        creds = resolved.get("credentials", {})
        if creds:
            logger.debug(
                "Assumed role %s with AccessKeyId=%s SecretAccessKey=%s SessionToken=%s",
                redact_text(role_arn),
                creds.get("AccessKeyId", ""),
                creds.get("SecretAccessKey", ""),
                creds.get("SessionToken", ""),
            )
        checks = [
            CollectorPermissionCheck(
                collector_name=p["collector_name"],
                status=p["status"],
                missing_actions=p.get("missing_actions", []),
            )
            for p in resolved.get("permissions", [])
        ]
        return RoleProbeResult(
            assumed_account_id=resolved["assumed_account_id"],
            role_arn=role_arn,
            permissions=checks,
            unsupported_services=resolved.get("unsupported_services", list(UNSUPPORTED_MVP_SERVICES)),
            attempts=attempts,
        )
