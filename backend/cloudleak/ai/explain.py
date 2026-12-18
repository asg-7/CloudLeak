"""Optional plain-language explanation layer with strict determinism guards (PRD §9)."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy.orm import Session

from cloudleak.config import get_settings
from cloudleak.db.models import AuditEvent
from cloudleak.db.tenant import TenantContext
from cloudleak.middleware.redact import redact_text

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])\d+(?:\.\d+)?(?![A-Za-z0-9_])")
FORBIDDEN_WORDS = ("safe to delete", "waste confirmed", "guaranteed")
FORBIDDEN_ACTION_VERBS = re.compile(r"\b(delete|stop|terminate|resize)\b", re.IGNORECASE)
FORBIDDEN_THRESHOLD_RE = re.compile(r"\bthresholds?\b", re.IGNORECASE)


class ExplanationContractViolation(ValueError):
    """Raised when an AI output violates PRD §9 determinism or safety contracts."""


def _extract_numbers_from_obj(obj: Any) -> set[str]:
    text = json.dumps(obj, default=str)
    # Normalize numbers both raw and float-canonical (e.g. "5.0" and "5")
    found = set(NUMBER_RE.findall(text))
    canonical = set()
    for n in found:
        canonical.add(n)
        try:
            f = float(n)
            canonical.add(str(f))
            if f.is_integer():
                canonical.add(str(int(f)))
        except ValueError:
            pass
    return canonical


def validate_explanation_contract(input_payload: dict[str, Any], output_text: str) -> str:
    """Enforce zero invented numbers, zero threshold mentions, zero forbidden words/verbs."""
    lower = output_text.lower()
    for phrase in FORBIDDEN_WORDS:
        if phrase in lower:
            raise ExplanationContractViolation(f"Forbidden phrase '{phrase}' in AI explanation")
    if FORBIDDEN_ACTION_VERBS.search(output_text):
        raise ExplanationContractViolation("Forbidden infrastructure action verb in AI explanation")
    if FORBIDDEN_THRESHOLD_RE.search(output_text):
        raise ExplanationContractViolation("Forbidden threshold mention in AI explanation")

    allowed_nums = _extract_numbers_from_obj(input_payload)
    output_nums = NUMBER_RE.findall(output_text)
    for num in output_nums:
        norm = str(float(num)) if "." in num else num
        if num not in allowed_nums and norm not in allowed_nums:
            raise ExplanationContractViolation(f"Invented number '{num}' absent from input JSON")

    return output_text


def build_strict_prompt(payload: dict[str, Any]) -> str:
    """Construct a grounded prompt instructing the model never to invent numbers or actions."""
    return (
        "Summarize this structured CloudLeak record in plain language for an engineer. "
        "STRICT RULES: Use ONLY numbers present in the input JSON. Never invent numbers, never mention thresholds, "
        "never use 'safe to delete', 'waste confirmed', or 'guaranteed', and never suggest delete, stop, terminate, or resize.\n"
        f"INPUT_JSON: {json.dumps(payload, sort_keys=True, default=str)}"
    )


def _deterministic_template_summary(payload: dict[str, Any]) -> str:
    """Fallback grounded summary using only input JSON fields (never invents numbers)."""
    kind = payload.get("kind", "record")
    if kind == "scenario":
        cur = payload.get("current_cost_estimate")
        sc = payload.get("scenario_cost_estimate")
        diff = payload.get("estimated_difference")
        if cur is not None and sc is not None and diff is not None:
            return (
                f"This {payload.get('scenario_type', 'what-if')} comparison models a current estimate of {cur} "
                f"against a proposed estimate of {sc}, an estimated difference of {diff} under the listed assumptions."
            )
        return "This scenario has incomplete pricing data, so cost estimates are marked not available."
    title = payload.get("title") or payload.get("rule_id") or "CloudLeak review item"
    region = payload.get("region", "global")
    cost = payload.get("estimated_monthly_cost")
    cost_clause = f" Estimated monthly cost is {cost}." if cost is not None else " Cost estimate is not available."
    return (
        f"{title} in {region} is surfaced as a review candidate based on recorded evidence.{cost_clause} "
        "Review workload context with the resource owner."
    )


def explain_record(
    db: Session,
    ctx: TenantContext,
    payload: dict[str, Any],
    *,
    llm_callable: Callable[[str], str] | None = None,
    request_id: str = "",
) -> dict[str, Any]:
    """Generate a contract-validated explanation when AI_EXPLANATION_ENABLED=true."""
    settings = get_settings()
    if not settings.ai_explanation_enabled:
        return {
            "enabled": False,
            "explanation": None,
            "message": "AI explanation layer is disabled (AI_EXPLANATION_ENABLED=false).",
        }

    prompt = build_strict_prompt(payload)
    raw_output = llm_callable(prompt) if llm_callable is not None else _deterministic_template_summary(payload)
    validated = validate_explanation_contract(payload, raw_output)

    db.add(
        AuditEvent(
            id=str(uuid.uuid4()),
            tenant_id=ctx.tenant_id,
            workspace_id=ctx.workspace_id,
            cloud_account_id=payload.get("cloud_account_id"),
            region=str(payload.get("region", "global")),
            event_type="ai.explanation_generated",
            actor=ctx.actor,
            request_id=request_id,
            details={
                "prompt_redacted": redact_text(prompt),
                "response_redacted": redact_text(validated),
            },
            collected_at=datetime.now(timezone.utc),
            source="cloudleak:ai",
        )
    )
    db.commit()
    return {
        "enabled": True,
        "explanation": validated,
        "message": "ok",
    }
