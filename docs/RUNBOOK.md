# CloudLeak — Operational Runbook (`RUNBOOK.md`)

## 1. When a Collector Fails (`status: "failed"` or `"partial"`)
1. Check `GET /api/accounts/{id}/sync-status` to identify the failing `collector_name` and exact `error`.
2. Verify read-only IAM permissions using `POST /api/cloud-accounts/{id}/test` or `python -m cloudleak.cli.probe --role-arn ... --external-id ...`.
3. If `AccessDenied` is reported, compare the attached IAM role policy against `backend/policies/{inventory,billing,metrics}.json`.
4. Confirm previously valid inventory remains intact (`is_deleted=false` — failed collectors never erase inventory).
5. Re-trigger sync with a fresh `Idempotency-Key` once permissions are restored.

## 2. When Sync API Budget is Hit (`status: "budget_exceeded"`)
1. Inspect `GET /api/accounts/{id}/metrics/sync` to see `total_api_calls` per collector.
2. Verify `SYNC_API_BUDGET` (or `workspaces.api_budget_limit`) and `SYNC_MAX_CONCURRENCY`.
3. Confirm stable metadata caching (`MetadataTTLCache`) is active and narrow `sync_regions` to regions actually in use.
4. Increase `sync_frequency_hours` for low-priority accounts to stay within free-tier quotas.

## 3. When Billing Data is Stale
1. Check `last_successful_billing_sync` on `GET /api/accounts/{id}/costs`.
2. Note that AWS Cost Explorer can delay final daily figures by 24–48 hours; CloudLeak marks current accruing periods as `data_completeness="partial"` and suppresses false anomaly alerts.
3. Re-run billing ingestion for the lagging window; late corrections automatically supersede old rows via `cost_records.superseded_by` without double-counting.
4. Run `enforce_retention_policies()` periodically to prune expired `metric_samples` (>30d), `resource_observations` (>90d), and superseded `cost_records` (>365d).
