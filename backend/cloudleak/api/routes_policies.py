"""Serve exact versioned read-only IAM policies from backend/policies/."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter

router = APIRouter(prefix="/api/policies", tags=["policies"])
POLICIES_DIR = Path(__file__).resolve().parents[2] / "policies"


@router.get("")
def get_iam_policies() -> dict[str, dict]:
    """Return the 3 separated read-only IAM policy JSON documents."""
    out: dict[str, dict] = {}
    for name in ("inventory", "billing", "metrics"):
        out[name] = json.loads((POLICIES_DIR / f"{name}.json").read_text(encoding="utf-8"))
    return out
