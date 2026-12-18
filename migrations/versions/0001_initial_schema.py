"""Initial CloudLeak schema covering all 22 core tenant-isolated entities.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-18 00:00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "workspaces",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("sync_frequency_hours", sa.Integer, nullable=False, server_default="24"),
        sa.Column("api_budget_limit", sa.Integer, nullable=False, server_default="250"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "cloud_accounts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("provider", sa.String(32), nullable=False, server_default="aws"),
        sa.Column("account_id", sa.String(64), nullable=False, index=True),
        sa.Column("display_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("is_demo", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "cloud_connections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("provider", sa.String(32), nullable=False, server_default="aws"),
        sa.Column("role_arn_encrypted", sa.Text, nullable=False),
        sa.Column("external_id", sa.String(128), nullable=False),
        sa.Column("metadata_encrypted", sa.Text, nullable=False, server_default=""),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "provider_permissions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("collector_name", sa.String(64), nullable=False),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("missing_actions", sa.JSON, nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "resources",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("provider", sa.String(32), nullable=False, server_default="aws"),
        sa.Column("account_id", sa.String(64), nullable=False),
        sa.Column("region", sa.String(64), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("native_id", sa.String(255), nullable=False),
        sa.Column("arn", sa.String(512), nullable=True),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("state", sa.String(64), nullable=False, server_default="unknown"),
        sa.Column("tags", sa.JSON, nullable=False),
        sa.Column("native_payload", sa.JSON, nullable=False),
        sa.Column("missed_observations", sa.Integer, nullable=False, server_default="0"),
        sa.Column("is_deleted", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
        sa.UniqueConstraint("tenant_id", "provider", "account_id", "region", "resource_type", "native_id", name="uq_resources_identity"),
    )
    op.create_index("ix_resources_tenant_account_type", "resources", ["tenant_id", "cloud_account_id", "resource_type"])

    op.create_table(
        "resource_relationships",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("source_resource_id", sa.String(36), sa.ForeignKey("resources.id"), nullable=False, index=True),
        sa.Column("target_resource_id", sa.String(36), sa.ForeignKey("resources.id"), nullable=False, index=True),
        sa.Column("edge_type", sa.String(64), nullable=False),
        sa.Column("source_api", sa.String(128), nullable=False),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "resource_observations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("resource_id", sa.String(36), sa.ForeignKey("resources.id"), nullable=False, index=True),
        sa.Column("region", sa.String(64), nullable=False),
        sa.Column("state", sa.String(64), nullable=False),
        sa.Column("attributes", sa.JSON, nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "metric_samples",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("resource_id", sa.String(36), sa.ForeignKey("resources.id"), nullable=False, index=True),
        sa.Column("region", sa.String(64), nullable=False),
        sa.Column("metric_name", sa.String(64), nullable=False),
        sa.Column("stat_type", sa.String(32), nullable=False, server_default="Average"),
        sa.Column("value", sa.Float, nullable=True),
        sa.Column("unit", sa.String(32), nullable=False, server_default="None"),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("memory_available", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "billing_imports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("billing_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("billing_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
        sa.Column("raw_reference", sa.String(512), nullable=False, server_default=""),
        sa.Column("status", sa.String(32), nullable=False, server_default="completed"),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "cost_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("billing_import_id", sa.String(36), sa.ForeignKey("billing_imports.id"), nullable=False, index=True),
        sa.Column("billing_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("billing_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("service", sa.String(128), nullable=False),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("usage_type", sa.String(255), nullable=False, server_default=""),
        sa.Column("linked_account", sa.String(64), nullable=False, server_default=""),
        sa.Column("amount", sa.Float, nullable=False),
        sa.Column("currency", sa.String(16), nullable=False, server_default="USD"),
        sa.Column("cost_basis", sa.String(32), nullable=False, server_default="unblended"),
        sa.Column("tags", sa.JSON, nullable=False),
        sa.Column("allocation_quality", sa.String(32), nullable=False, server_default="attributed"),
        sa.Column("superseded_by", sa.String(36), nullable=True, index=True),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )
    op.create_index(
        "ix_cost_records_active_period",
        "cost_records",
        ["tenant_id", "cloud_account_id", "superseded_by", "billing_period_start"],
    )

    op.create_table(
        "pricing_catalog",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=True, index=True),
        sa.Column("sku", sa.String(128), nullable=False, index=True),
        sa.Column("provider", sa.String(32), nullable=False, server_default="aws"),
        sa.Column("region", sa.String(64), nullable=False, index=True),
        sa.Column("resource_class", sa.String(128), nullable=False),
        sa.Column("billing_period", sa.String(32), nullable=False, server_default="hourly"),
        sa.Column("unit_price", sa.Float, nullable=False),
        sa.Column("currency", sa.String(16), nullable=False, server_default="USD"),
        sa.Column("effective_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
        sa.Column("source_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "findings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("resource_id", sa.String(36), sa.ForeignKey("resources.id"), nullable=True, index=True),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("rule_id", sa.String(64), nullable=False, index=True),
        sa.Column("rule_version", sa.String(32), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="open", index=True),
        sa.Column("confidence_category", sa.String(32), nullable=False, server_default="medium"),
        sa.Column("estimated_monthly_cost", sa.Float, nullable=True),
        sa.Column("cost_basis_note", sa.String(255), nullable=False, server_default="not available"),
        sa.Column("explanation", sa.Text, nullable=False),
        sa.Column("recommended_investigation", sa.Text, nullable=False),
        sa.Column("caveats", sa.JSON, nullable=False),
        sa.Column("assigned_to", sa.String(255), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "finding_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("finding_id", sa.String(36), sa.ForeignKey("findings.id"), nullable=False, index=True),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("metric_name", sa.String(128), nullable=False),
        sa.Column("window", sa.String(64), nullable=False),
        sa.Column("threshold", sa.String(128), nullable=False),
        sa.Column("observed_value", sa.String(128), nullable=False),
        sa.Column("sample_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "finding_status_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("finding_id", sa.String(36), sa.ForeignKey("findings.id"), nullable=False, index=True),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("from_status", sa.String(32), nullable=True),
        sa.Column("to_status", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(64), nullable=True),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("actor", sa.String(255), nullable=False, server_default="system"),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "recommendations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("finding_id", sa.String(36), sa.ForeignKey("findings.id"), nullable=False, index=True),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("summary", sa.Text, nullable=False),
        sa.Column("caveats", sa.JSON, nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "scenarios",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("resource_id", sa.String(36), sa.ForeignKey("resources.id"), nullable=True, index=True),
        sa.Column("region", sa.String(64), nullable=False),
        sa.Column("scenario_type", sa.String(64), nullable=False),
        sa.Column("current_cost_estimate", sa.Float, nullable=True),
        sa.Column("scenario_cost_estimate", sa.Float, nullable=True),
        sa.Column("estimated_difference", sa.Float, nullable=True),
        sa.Column("limitations", sa.JSON, nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "scenario_assumptions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("scenario_id", sa.String(36), sa.ForeignKey("scenarios.id"), nullable=False, index=True),
        sa.Column("region", sa.String(64), nullable=False),
        sa.Column("operating_hours", sa.Integer, nullable=False, server_default="730"),
        sa.Column("pricing_version", sa.String(64), nullable=False),
        sa.Column("pricing_source_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("excluded_costs", sa.JSON, nullable=False),
        sa.Column("parameters", sa.JSON, nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "sync_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=False, index=True),
        sa.Column("idempotency_key", sa.String(128), nullable=False, index=True),
        sa.Column("collector_name", sa.String(64), nullable=False),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("api_calls_used", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=True, index=True),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("event_type", sa.String(64), nullable=False, index=True),
        sa.Column("actor", sa.String(255), nullable=False, server_default="system"),
        sa.Column("request_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("details", sa.JSON, nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "usage_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=True, index=True),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("event_name", sa.String(64), nullable=False, index=True),
        sa.Column("properties", sa.JSON, nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )

    op.create_table(
        "alert_preferences",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(64), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False, index=True),
        sa.Column("cloud_account_id", sa.String(36), sa.ForeignKey("cloud_accounts.id"), nullable=True, index=True),
        sa.Column("region", sa.String(64), nullable=False, server_default="global"),
        sa.Column("consent_granted", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("email_enabled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("slack_enabled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("email_target", sa.String(255), nullable=True),
        sa.Column("slack_webhook_encrypted", sa.Text, nullable=True),
        sa.Column("weekly_summary", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("high_priority_findings", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("cost_anomalies", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("sync_failures", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(128), nullable=False),
    )


def downgrade() -> None:
    for table in [
        "alert_preferences",
        "usage_events",
        "audit_events",
        "sync_jobs",
        "scenario_assumptions",
        "scenarios",
        "recommendations",
        "finding_status_events",
        "finding_evidence",
        "findings",
        "pricing_catalog",
        "cost_records",
        "billing_imports",
        "metric_samples",
        "resource_observations",
        "resource_relationships",
        "resources",
        "provider_permissions",
        "cloud_connections",
        "cloud_accounts",
        "workspaces",
        "users",
    ]:
        op.drop_table(table)
