"""CloudLeak CLI feasibility probe for read-only AWS cross-account roles."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from cloudleak.aws.sts_client import Boto3AwsProbeBackend, FixtureAwsProbeBackend
from cloudleak.middleware.redact import install_log_redaction
from cloudleak.security.validation import validate_external_id, validate_role_arn


def run_probe(
    role_arn: str,
    external_id: str,
    fixture_file: str | None = None,
    scenario: str = "success",
) -> dict:
    """Execute the read-only role probe and return structured summary."""
    install_log_redaction()
    arn, _ = validate_role_arn(role_arn)
    ext = validate_external_id(external_id)
    backend = (
        FixtureAwsProbeBackend(Path(fixture_file), scenario=scenario)
        if fixture_file
        else Boto3AwsProbeBackend()
    )
    result = backend.assume_and_probe(role_arn=arn, external_id=ext)
    return {
        "assumed_account_id": result.assumed_account_id,
        "role_arn": result.role_arn,
        "attempts": result.attempts,
        "permissions": [
            {
                "collector_name": p.collector_name,
                "status": p.status,
                "missing_actions": p.missing_actions,
            }
            for p in result.permissions
        ],
        "unsupported_services": result.unsupported_services,
    }


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.WARNING)
    parser = argparse.ArgumentParser(description="Probe read-only AWS cross-account IAM role.")
    parser.add_argument("--role-arn", required=True)
    parser.add_argument("--external-id", required=True)
    parser.add_argument("--fixture-file", default=None)
    parser.add_argument("--scenario", default="success")
    args = parser.parse_args(argv)

    summary = run_probe(
        role_arn=args.role_arn,
        external_id=args.external_id,
        fixture_file=args.fixture_file,
        scenario=args.scenario,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
