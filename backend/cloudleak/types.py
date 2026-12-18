"""Shared typed interfaces for CloudLeak core domain entities."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


ConfidenceCategory = Literal["low", "medium", "high"]
CollectorStatus = Literal["ok", "partial", "failed", "budget_exceeded", "unsupported"]
FindingStatus = Literal["open", "reviewed", "dismissed", "reopened"]
DismissalReason = Literal[
    "intentional_standby",
    "compliance",
    "scheduled_workload",
    "inaccurate_cost",
    "false_positive",
    "other",
]
CostBasis = Literal["amortized", "unblended", "blended"]
AllocationQuality = Literal["attributed", "partial", "unattributed"]


class CloudAccountInterface(BaseModel):
    """Typed interface representing a connected cloud account."""

    id: str
    tenant_id: str
    workspace_id: str
    provider: Literal["aws", "azure"] = "aws"
    account_id: str
    display_name: str
    status: str
    is_demo: bool = False
    region: str = "global"
    collected_at: datetime
    source: str


class ResourceInterface(BaseModel):
    """Typed interface representing a normalized cloud infrastructure resource."""

    id: Optional[str] = None
    tenant_id: str
    workspace_id: str
    cloud_account_id: str
    provider: Literal["aws", "azure"] = "aws"
    account_id: str
    region: str
    resource_type: str
    native_id: str
    arn: Optional[str] = None
    name: Optional[str] = None
    state: str
    tags: dict[str, str] = Field(default_factory=dict)
    native_payload: dict[str, Any] = Field(default_factory=dict)
    related_resource_ids: list[str] = Field(default_factory=list)
    collected_at: datetime
    source: str


class FindingEvidenceInterface(BaseModel):
    """Typed interface for structured evidence attached to a finding."""

    metric_name: str
    window: str
    threshold: str
    observed_value: str
    sample_count: int
    source: str
    collected_at: datetime


class FindingInterface(BaseModel):
    """Typed interface for a deterministic review-candidate finding."""

    id: Optional[str] = None
    tenant_id: str
    workspace_id: str
    cloud_account_id: str
    resource_id: Optional[str] = None
    region: str
    rule_id: str
    rule_version: str
    title: str
    status: FindingStatus = "open"
    confidence_category: ConfidenceCategory
    estimated_monthly_cost: Optional[float] = None
    cost_basis_note: str = "not available"
    explanation: str
    recommended_investigation: str
    caveats: list[str] = Field(default_factory=list)
    evidence: list[FindingEvidenceInterface] = Field(default_factory=list)
    collected_at: datetime
    source: str
