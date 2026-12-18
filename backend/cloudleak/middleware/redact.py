"""Secret redaction logging filter and middleware."""

from __future__ import annotations

import logging
import re
from typing import Any

REDACTED = "[REDACTED]"

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(AKIA|ASIA)[A-Z0-9]{16}\b"), REDACTED),
    (
        re.compile(
            r"(?i)(SecretAccessKey|aws_secret_access_key|SessionToken|X-Amz-Security-Token|Authorization|client_secret|ClientSecret|access_token)\s*[:=]\s*[\"']?([^\"'\s,;]+)[\"']?"
        ),
        rf"\1={REDACTED}",
    ),
    (
        re.compile(r"(?i)\"((?:SecretAccessKey|SessionToken|AccessKeyId|Authorization|X-Amz-Security-Token|client_secret|ClientSecret|access_token))\"\s*:\s*\"([^\"]+)\""),
        rf'"\1": "{REDACTED}"',
    ),
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9\-._~+/]+=*"), rf"\1{REDACTED}"),
    (re.compile(r"(?i)(RoleSessionName\s*[:=]\s*[\"']?)([^\"'\s,;]+)([\"']?)"), rf"\1{REDACTED}\3"),
]

_SECRET_KEYS = {
    "secretaccesskey",
    "aws_secret_access_key",
    "sessiontoken",
    "x-amz-security-token",
    "authorization",
    "accesskeyid",
    "rolesessionname",
    "credentials",
    "client_secret",
    "clientsecret",
    "access_token",
}


def redact_text(value: str) -> str:
    """Scrub AWS temporary credentials, auth headers, and session names from text."""
    result = value
    for pattern, replacement in _PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def redact_mapping(data: dict[str, Any]) -> dict[str, Any]:
    """Recursively redact sensitive keys and string values in a dictionary."""
    cleaned: dict[str, Any] = {}
    for k, v in data.items():
        if k.lower() in _SECRET_KEYS:
            cleaned[k] = REDACTED
        elif isinstance(v, dict):
            cleaned[k] = redact_mapping(v)
        elif isinstance(v, list):
            cleaned[k] = [redact_text(str(item)) if isinstance(item, str) else item for item in v]
        elif isinstance(v, str):
            cleaned[k] = redact_text(v)
        else:
            cleaned[k] = v
    return cleaned


class SecretRedactionFilter(logging.Filter):
    """Logging filter that strips secrets from log messages and args."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_text(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(redact_text(a) if isinstance(a, str) else a for a in record.args)
            elif isinstance(record.args, dict):
                record.args = redact_mapping(record.args)
        return True


def install_log_redaction(logger_name: str | None = None) -> None:
    """Attach SecretRedactionFilter to the root or named logger and its handlers."""
    logger = logging.getLogger(logger_name)
    flt = SecretRedactionFilter()
    if not any(isinstance(existing, SecretRedactionFilter) for existing in logger.filters):
        logger.addFilter(flt)
    for handler in logger.handlers:
        if not any(isinstance(existing, SecretRedactionFilter) for existing in handler.filters):
            handler.addFilter(flt)
