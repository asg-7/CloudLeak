"""Encryption helpers for connection metadata at rest."""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet

from cloudleak.config import get_settings


def _get_fernet(key: str | None = None) -> Fernet:
    raw = (key or get_settings().fernet_key).encode("utf-8")
    try:
        return Fernet(raw)
    except Exception:
        digest = hashlib.sha256(raw).digest()
        return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_str(plaintext: str, key: str | None = None) -> str:
    """Encrypt a string for storage using Fernet."""
    return _get_fernet(key).encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_str(ciphertext: str, key: str | None = None) -> str:
    """Decrypt a stored Fernet ciphertext."""
    return _get_fernet(key).decrypt(ciphertext.encode("utf-8")).decode("utf-8")


def encrypt_json(payload: dict[str, Any], key: str | None = None) -> str:
    """Encrypt a JSON-serializable metadata payload."""
    return encrypt_str(json.dumps(payload, sort_keys=True), key=key)


def decrypt_json(ciphertext: str, key: str | None = None) -> dict[str, Any]:
    """Decrypt a JSON metadata payload."""
    if not ciphertext:
        return {}
    return json.loads(decrypt_str(ciphertext, key=key))
