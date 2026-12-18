"""SQLAlchemy ORM models for all 22 CloudLeak entities."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from cloudleak.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sync_frequency_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=24)
    api_budget_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=250)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CloudAccount(Base):
    __tablename__ = "cloud_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="aws")
    account_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="cloudleak:onboarding")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CloudConnection(Base):
    __tablename__ = "cloud_connections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="aws")
    role_arn_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    external_id: Mapped[str] = mapped_column(String(128), nullable=False)
    metadata_encrypted: Mapped[str] = mapped_column(Text, nullable=False, default="")
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    last_tested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="sts:AssumeRole")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ProviderPermission(Base):
    __tablename__ = "provider_permissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    collector_name: Mapped[str] = mapped_column(String(64), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    missing_actions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="iam:Verify")


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "provider",
            "account_id",
            "region",
            "resource_type",
            "native_id",
            name="uq_resources_identity",
        ),
        Index("ix_resources_tenant_account_type", "tenant_id", "cloud_account_id", "resource_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="aws")
    account_id: Mapped[str] = mapped_column(String(64), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    native_id: Mapped[str] = mapped_column(String(255), nullable=False)
    arn: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    state: Mapped[str] = mapped_column(String(64), nullable=False, default="unknown")
    tags: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    native_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    missed_observations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    first_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False)


class ResourceRelationship(Base):
    __tablename__ = "resource_relationships"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    source_resource_id: Mapped[str] = mapped_column(ForeignKey("resources.id"), nullable=False, index=True)
    target_resource_id: Mapped[str] = mapped_column(ForeignKey("resources.id"), nullable=False, index=True)
    edge_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_api: Mapped[str] = mapped_column(String(128), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False)


class ResourceObservation(Base):
    __tablename__ = "resource_observations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    resource_id: Mapped[str] = mapped_column(ForeignKey("resources.id"), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False)


class MetricSample(Base):
    __tablename__ = "metric_samples"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    resource_id: Mapped[str] = mapped_column(ForeignKey("resources.id"), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    stat_type: Mapped[str] = mapped_column(String(32), nullable=False, default="Average")
    value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="None")
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    memory_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False)


class BillingImport(Base):
    __tablename__ = "billing_imports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    billing_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    billing_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(128), nullable=False)
    raw_reference: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CostRecord(Base):
    __tablename__ = "cost_records"
    __table_args__ = (
        Index("ix_cost_records_active_period", "tenant_id", "cloud_account_id", "superseded_by", "billing_period_start"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    billing_import_id: Mapped[str] = mapped_column(ForeignKey("billing_imports.id"), nullable=False, index=True)
    billing_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    billing_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    service: Mapped[str] = mapped_column(String(128), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    usage_type: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    linked_account: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="USD")
    cost_basis: Mapped[str] = mapped_column(String(32), nullable=False, default="unblended")
    tags: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    allocation_quality: Mapped[str] = mapped_column(String(32), nullable=False, default="attributed")
    superseded_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False)


class PricingCatalog(Base):
    __tablename__ = "pricing_catalog"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[Optional[str]] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=True, index=True)
    sku: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="aws")
    region: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_class: Mapped[str] = mapped_column(String(128), nullable=False)
    billing_period: Mapped[str] = mapped_column(String(32), nullable=False, default="hourly")
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="USD")
    effective_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(128), nullable=False)
    source_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    resource_id: Mapped[Optional[str]] = mapped_column(ForeignKey("resources.id"), nullable=True, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rule_version: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open", index=True)
    confidence_category: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    estimated_monthly_cost: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cost_basis_note: Mapped[str] = mapped_column(String(255), nullable=False, default="not available")
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_investigation: Mapped[str] = mapped_column(Text, nullable=False)
    caveats: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    assigned_to: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False)


class FindingEvidence(Base):
    __tablename__ = "finding_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    finding_id: Mapped[str] = mapped_column(ForeignKey("findings.id"), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    metric_name: Mapped[str] = mapped_column(String(128), nullable=False)
    window: Mapped[str] = mapped_column(String(64), nullable=False)
    threshold: Mapped[str] = mapped_column(String(128), nullable=False)
    observed_value: Mapped[str] = mapped_column(String(128), nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False)


class FindingStatusEvent(Base):
    __tablename__ = "finding_status_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    finding_id: Mapped[str] = mapped_column(ForeignKey("findings.id"), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    from_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    actor: Mapped[str] = mapped_column(String(255), nullable=False, default="system")
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="cloudleak:workflow")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    finding_id: Mapped[str] = mapped_column(ForeignKey("findings.id"), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    caveats: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False)


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    resource_id: Mapped[Optional[str]] = mapped_column(ForeignKey("resources.id"), nullable=True, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(64), nullable=False)
    current_cost_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    scenario_cost_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_difference: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    limitations: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="cloudleak:simulator")


class ScenarioAssumption(Base):
    __tablename__ = "scenario_assumptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    scenario_id: Mapped[str] = mapped_column(ForeignKey("scenarios.id"), nullable=False, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False)
    operating_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=730)
    pricing_version: Mapped[str] = mapped_column(String(64), nullable=False, default="not available")
    pricing_source_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    excluded_costs: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=lambda: ["data_transfer", "ancillary"])
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="cloudleak:simulator")


class SyncJob(Base):
    __tablename__ = "sync_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[str] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    collector_name: Mapped[str] = mapped_column(String(64), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    api_calls_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="cloudleak:sync")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[Optional[str]] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=True, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(255), nullable=False, default="system")
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="cloudleak:audit")


class UsageEvent(Base):
    __tablename__ = "usage_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[Optional[str]] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=True, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    event_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    properties: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="cloudleak:analytics")


class AlertPreference(Base):
    __tablename__ = "alert_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False, index=True)
    cloud_account_id: Mapped[Optional[str]] = mapped_column(ForeignKey("cloud_accounts.id"), nullable=True, index=True)
    region: Mapped[str] = mapped_column(String(64), nullable=False, default="global")
    consent_granted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    email_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    slack_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    email_target: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    slack_webhook_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    weekly_summary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    high_priority_findings: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    cost_anomalies: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sync_failures: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="cloudleak:alerts")
