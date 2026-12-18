"""Explicit deterministic rule threshold tuning helper (never silent)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RuleTuningRecord:
    rule_id: str
    previous_version: str
    new_version: str
    rationale: str
    parameter_changes: dict[str, Any]


def tune_rule_thresholds(
    rule: Any,
    *,
    new_version: str,
    rationale: str,
    **threshold_updates: Any,
) -> RuleTuningRecord:
    """Apply explicit threshold updates ONLY when version bumps and rationale is documented."""
    prev_version = getattr(rule, "rule_version")
    if not rationale.strip():
        raise ValueError("Rule tuning requires a non-empty rationale.")
    if not new_version.strip() or new_version == prev_version:
        raise ValueError("Rule tuning must bump rule_version; silent threshold mutation is forbidden.")

    applied: dict[str, Any] = {}
    for attr, new_val in threshold_updates.items():
        if not hasattr(rule, attr):
            raise AttributeError(f"Rule {rule.rule_id} has no threshold attribute '{attr}'")
        old_val = getattr(rule, attr)
        setattr(rule, attr, new_val)
        applied[attr] = {"from": old_val, "to": new_val}

    rule.rule_version = new_version
    return RuleTuningRecord(
        rule_id=rule.rule_id,
        previous_version=prev_version,
        new_version=new_version,
        rationale=rationale,
        parameter_changes=applied,
    )
