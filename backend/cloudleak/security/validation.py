"""Strict input validation for AWS account IDs, role ARNs, and external IDs."""

from __future__ import annotations

import re
import uuid

AWS_ACCOUNT_ID_RE = re.compile(r"^\d{12}$")
AWS_ROLE_ARN_RE = re.compile(r"^arn:aws(-[a-z]+)?:iam::(\d{12}):role/[\w+=,.@/-]{1,512}$")
EXTERNAL_ID_RE = re.compile(r"^[A-Za-z0-9\-_]{16,128}$")


def generate_external_id() -> str:
    """Generate a cryptographically random workspace-scoped External ID."""
    return f"cl-ext-{uuid.uuid4().hex}"


def validate_aws_account_id(account_id: str) -> str:
    """Validate a 12-digit AWS account ID."""
    if not AWS_ACCOUNT_ID_RE.match(account_id):
        raise ValueError("AWS account_id must be a 12-digit numeric string.")
    return account_id


def validate_role_arn(role_arn: str) -> tuple[str, str]:
    """Validate an IAM Role ARN and extract its 12-digit account ID."""
    if ":root" in role_arn or role_arn.strip().endswith(":root"):
        raise ValueError("Root account credentials or root ARNs are never permitted.")
    match = AWS_ROLE_ARN_RE.match(role_arn.strip())
    if not match:
        raise ValueError("Invalid AWS IAM Role ARN format.")
    return role_arn.strip(), match.group(2)


def validate_external_id(external_id: str) -> str:
    """Validate external_id charset and minimum length."""
    if not EXTERNAL_ID_RE.match(external_id):
        raise ValueError("external_id must be 16-128 characters matching [A-Za-z0-9-_].")
    return external_id
