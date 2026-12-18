# CloudLeak — Logical & Physical Data Model (`DATA_MODEL.md`)

All 22 core tables enforce multi-tenant isolation via `tenant_id` (and `workspace_id` / `cloud_account_id` / `region` / `collected_at` / `source` where applicable per Standing Rule 5 and PRD §7).

## Resource Identity Rule
Every normalized infrastructure resource uses the composite natural identity:
`(provider, account_id, region, resource_type, native_id)`

## Core Entities (22 Tables)
1. `users` — Authenticated operators (`tenant_id`, `email`, `full_name`)
2. `workspaces` — Logical tenant boundary (`tenant_id`, `name`, `is_demo`, `sync_frequency_hours`, `api_budget_limit`)
3. `cloud_accounts` — Connected cloud accounts (`tenant_id`, `workspace_id`, `provider`, `account_id`, `display_name`, `status`, `is_demo`)
4. `cloud_connections` — Encrypted connection metadata (`tenant_id`, `cloud_account_id`, `role_arn_encrypted`, `external_id`, `last_tested_at`, `revoked_at`)
5. `provider_permissions` — Per-collector permission status (`tenant_id`, `cloud_account_id`, `collector_name`, `status`, `missing_actions`, `checked_at`)
6. `resources` — Normalized cloud resources (`tenant_id`, `workspace_id`, `cloud_account_id`, `provider`, `account_id`, `region`, `resource_type`, `native_id`, `arn`, `name`, `state`, `tags`, `native_payload`, `missed_observations`, `is_deleted`, `first_observed_at`, `last_observed_at`, `collected_at`, `source`)
7. `resource_relationships` — Provenance-attributed edges (`tenant_id`, `workspace_id`, `cloud_account_id`, `source_resource_id`, `target_resource_id`, `edge_type`, `source_api`, `region`, `collected_at`, `source`)
8. `resource_observations` — Timestamped observation snapshots (`tenant_id`, `workspace_id`, `cloud_account_id`, `resource_id`, `region`, `state`, `attributes`, `collected_at`, `source`)
9. `metric_samples` — Bounded CloudWatch/telemetry samples (`tenant_id`, `workspace_id`, `cloud_account_id`, `resource_id`, `region`, `metric_name`, `stat_type`, `value`, `unit`, `window_start`, `window_end`, `memory_available`, `collected_at`, `source`)
10. `billing_imports` — Import provenance (`tenant_id`, `workspace_id`, `cloud_account_id`, `region`, `billing_period_start`, `billing_period_end`, `source`, `raw_reference`, `status`, `imported_at`, `collected_at`)
11. `cost_records` — Immutable append-and-supersede cost rows (`tenant_id`, `workspace_id`, `cloud_account_id`, `billing_import_id`, `billing_period_start`, `billing_period_end`, `service`, `region`, `usage_type`, `linked_account`, `amount`, `currency`, `cost_basis`, `tags`, `allocation_quality`, `superseded_by`, `collected_at`, `source`)
12. `pricing_catalog` — Versioned pricing entries (`tenant_id`, `workspace_id`, `cloud_account_id`, `sku`, `provider`, `region`, `resource_class`, `billing_period`, `unit_price`, `currency`, `effective_date`, `version`, `source`, `source_timestamp`, `collected_at`)
13. `findings` — Deterministic review candidates (`tenant_id`, `workspace_id`, `cloud_account_id`, `resource_id`, `region`, `rule_id`, `rule_version`, `title`, `status`, `confidence_category`, `estimated_monthly_cost`, `cost_basis_note`, `explanation`, `recommended_investigation`, `caveats`, `assigned_to`, `collected_at`, `source`)
14. `finding_evidence` — Structured evidence rows (`tenant_id`, `workspace_id`, `cloud_account_id`, `finding_id`, `region`, `metric_name`, `window`, `threshold`, `observed_value`, `sample_count`, `collected_at`, `source`)
15. `finding_status_events` — Append-only review & dismissal audit trail (`tenant_id`, `workspace_id`, `cloud_account_id`, `finding_id`, `region`, `from_status`, `to_status`, `reason`, `note`, `actor`, `collected_at`, `source`)
16. `recommendations` — Structured investigation notes linked to findings (`tenant_id`, `workspace_id`, `cloud_account_id`, `finding_id`, `region`, `summary`, `caveats`, `collected_at`, `source`)
17. `scenarios` — What-if cost simulation runs (`tenant_id`, `workspace_id`, `cloud_account_id`, `resource_id`, `region`, `scenario_type`, `current_cost_estimate`, `scenario_cost_estimate`, `estimated_difference`, `limitations`, `collected_at`, `source`)
18. `scenario_assumptions` — Explicit scenario inputs & pricing versions (`tenant_id`, `workspace_id`, `cloud_account_id`, `scenario_id`, `region`, `operating_hours`, `pricing_version`, `pricing_source_timestamp`, `excluded_costs`, `parameters`, `collected_at`, `source`)
19. `sync_jobs` — Per-collector sync execution status (`tenant_id`, `workspace_id`, `cloud_account_id`, `idempotency_key`, `collector_name`, `region`, `status`, `api_calls_used`, `error_message`, `started_at`, `finished_at`, `collected_at`, `source`)
20. `audit_events` — Security & AI audit log (`tenant_id`, `workspace_id`, `cloud_account_id`, `region`, `event_type`, `actor`, `request_id`, `details`, `collected_at`, `source`)
21. `usage_events` — Product analytics funnel events (`tenant_id`, `workspace_id`, `cloud_account_id`, `region`, `event_name`, `properties`, `collected_at`, `source`)
22. `alert_preferences` — Opt-in workspace notification preferences (`tenant_id`, `workspace_id`, `cloud_account_id`, `region`, `consent_granted`, `email_enabled`, `slack_enabled`, `email_target`, `slack_webhook_encrypted`, `weekly_summary`, `high_priority_findings`, `cost_anomalies`, `sync_failures`, `collected_at`, `source`)
