# CloudLeak Changelog

Detailed sprint-by-sprint record of every implemented change across **S-0 through S-19**, specifying **what** was implemented, **where** it lives in the codebase, and **how** it is verified.

---

## [Deployment Readiness] — Render, Vercel & Supabase Configuration
- **What was done:**
  - Replaced hardcoded localhost CORS origins in `backend/cloudleak/main.py` with env-driven `FRONTEND_ORIGINS` (`http://localhost:3000,http://127.0.0.1:3000` default).
  - Updated `backend/Dockerfile` to use repo-root build context (copying `backend/`, `fixtures/`, and `migrations/`), run `alembic -c migrations/alembic.ini upgrade head` and `python -m cloudleak.cli.seed_demo --workspace demo --full` before `uvicorn` on `${PORT:-8000}`.
  - Updated `docker-compose.yml` (`context: .`, `dockerfile: backend/Dockerfile`, `FRONTEND_ORIGINS`) and `migrations/env.py` + `seed_demo.py` (`_find_repo_root()`) so both local Docker Compose and `/app` container layouts resolve `fixtures/` and `migrations/` cleanly.
  - Removed `|| true` from `RUN npm run build` in `frontend/Dockerfile` so broken Next.js builds fail fast.
  - Added `render.yaml` blueprint at repo root and documented Render + Vercel + Supabase deployment steps and free-tier/auth caveats in `README.md` and `.env.example`.
- **Where:** `backend/cloudleak/main.py`, `backend/cloudleak/cli/seed_demo.py`, `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `migrations/env.py`, `render.yaml`, `.env.example`, `README.md`.
- **Tests:** `backend/tests/test_deployment_config.py` (2 tests), `docker compose config --quiet`, and `npm run build` in `frontend/`.

## [S-19] — Azure Connector (FR-13) & Multi-Provider UI
- **What was done:**
  - Added read-only Azure Service Principal connection endpoint enforcing `Reader` / `Cost Management Reader` RBAC roles and explicitly rejecting `Contributor`, `Owner`, and `User Access Administrator`.
  - Extended log redaction middleware to scrub Azure `client_secret`, `ClientSecret`, and `access_token` values alongside AWS credentials.
  - Implemented Azure provider adapters (`AzureResourceMapper`, `AzureCollector`, `AzureCostManagementSource`, `AzureRetailPricesSource`) preserving provider-native fields in `native_payload` without forcing AWS-shaped fields (`arn=None`, Azure ARM Resource IDs preserved).
  - Implemented `AWSResourceMapper` and `AWSContractCollector` to run a shared cross-provider contract test proving zero AWS-specific leakage in the provider interface.
  - Added `provider` query filter on `GET /api/accounts/{id}/resources`, provider selector on the Onboarding Wizard (`AWS` vs `Azure`), and provider badges/filter on the Inventory UI.
- **Where:**
  - `backend/cloudleak/providers/azure_provider.py` (`validate_azure_rbac_roles`, `AzureResourceMapper`, `AzureCollector`, `AzureCostManagementSource`, `AzureRetailPricesSource`)
  - `backend/cloudleak/providers/aws_provider.py` (`AWSResourceMapper`, `AWSContractCollector`)
  - `backend/cloudleak/api/routes_accounts.py` (`POST /api/cloud-accounts/azure/connect`, Azure branch in `/test`)
  - `backend/cloudleak/api/routes_resources.py` (`provider` filter)
  - `backend/cloudleak/middleware/redact.py`
  - `fixtures/azure/azure_happy.json`
  - `frontend/src/components/OnboardingWizard.tsx`, `frontend/src/components/InventoryView.tsx`
- **Tests:** `backend/tests/test_sprint19_azure_provider.py` (2 tests), `frontend/src/__tests__/sprint19.test.tsx` (1 test).

## [S-18] — Definition of Done Verification & Provider-Neutral Boundary
- **What was done:**
  - Created the provider-neutral interface layer (`ProviderCollector`, `ProviderBillingSource`, `ProviderPricingSource`, `ProviderResourceMapper`) and documented AWS-to-Azure mapping with explicit "do not force equivalence" caveats.
  - Documented every PRD §14 Definition of Done item with linked test/command evidence (explicitly marking external user beta recruitment as pending operational onboarding).
  - Implemented runnable final security audit tests covering zero mutation paths across policies and SDK calls, cross-tenant isolation across every API endpoint, and zero secret exposure across the full connection/sync/revocation lifecycle.
- **Where:**
  - `backend/cloudleak/providers/base.py`, `backend/cloudleak/providers/__init__.py`
  - `docs/PROVIDER_ABSTRACTION.md`, `docs/DOD_CHECKLIST.md`
- **Tests:** `backend/tests/test_sprint18_dod_audits.py` (3 tests: `test_zero_mutation_paths`, `test_tenant_isolation_all_endpoints`, `test_credential_handling_lifecycle`).

## [S-17] — Beta Validation Tooling & Explicit Rule Tuning
- **What was done:**
  - Authored external beta onboarding instructions and beta validation report documenting current operational status (pending external AWS account recruitment).
  - Built beta quality analytics computing per-rule false-positive rates (`dismissed` with `reason='false_positive'`), insufficient-evidence rates, and the north-star KPI (`weekly_reviewed_findings_per_account`).
  - Added `tune_rule_thresholds()` enforcing explicit `rule_version` bumps and documented rationale on any threshold update (blocking silent mutations).
- **Where:**
  - `backend/cloudleak/analytics/beta_metrics.py` (`compute_beta_quality_metrics`)
  - `backend/cloudleak/rules/tuning.py` (`tune_rule_thresholds`, `RuleTuningRecord`)
  - `docs/BETA_ONBOARDING.md`, `docs/BETA_REPORT.md`
- **Tests:** `backend/tests/test_sprint17_beta_tuning.py` (1 test).

## [S-16] — Beta Hardening: Performance, Cost Controls & Observability
- **What was done:**
  - Verified `< 2000 ms` p95 response latency on 2,000-resource fixture accounts and updated `docs/PERF.md`.
  - Implemented per-collector API call budget enforcement (`budget_exceeded` pause status), `MetadataTTLCache` for stable metadata, and `enforce_retention_policies()` deleting expired `metric_samples` (>30d), `resource_observations` (>90d), and superseded `cost_records` (>365d).
  - Added `GET /api/accounts/{id}/metrics/sync` observability endpoint and `docs/RUNBOOK.md` covering collector failures, sync budget exhaustion, and stale billing data.
- **Where:**
  - `backend/cloudleak/collectors/cache.py` (`MetadataTTLCache`)
  - `backend/cloudleak/maintenance/retention.py` (`enforce_retention_policies`)
  - `backend/cloudleak/api/routes_sync.py` (`get_sync_observability_metrics`)
  - `docs/RUNBOOK.md`, `docs/PERF.md`
- **Tests:** `backend/tests/test_sprint16_hardening.py` (3 tests).

## [S-15] — Full Synthetic Demo Mode & Onboarding Wizard
- **What was done:**
  - Extended `seed_demo_workspace` with `--full` mode (`POST /api/demo/bootstrap?full=true`): 2 demo accounts (`prod` + `dev`), 40+ resources, 30 days of cost records, 14 days of metrics, findings across all 5 rules plus an insufficient-evidence finding, 1 cost anomaly, and 2 scenarios (one `"not available"`).
  - Added `GET /api/policies` serving the exact S-0 split IAM policy JSON files.
  - Built the 4-step `OnboardingWizard` UI (3 IAM policy tabs, Role ARN + External ID entry, live permission checklist, and disconnect/trust-removal instructions) and verified `is_demo=true` workspaces cannot connect to real cloud accounts.
- **Where:**
  - `backend/cloudleak/cli/seed_demo.py`, `backend/cloudleak/api/routes_demo.py`, `backend/cloudleak/api/routes_policies.py`
  - `frontend/src/components/OnboardingWizard.tsx`, `frontend/src/app/onboarding/page.tsx`
- **Tests:** `backend/tests/test_sprint15_full_demo_onboarding.py` (1 test), `frontend/src/__tests__/sprint15.test.tsx` (1 test).

## [S-14] — Reports, Opt-In Alerts, Exports & Analytics Funnel
- **What was done:**
  - Implemented weekly summary report (`GET /api/accounts/{id}/reports/weekly`), filtered CSV and pure-Python PDF exports (`GET /api/accounts/{id}/exports/findings`, `/exports/costs`), and export buttons on Findings & Cost Dashboard UIs.
  - Implemented workspace opt-in alert preferences (`GET/PUT /api/workspaces/{id}/alerts`) defaulting `consent_granted=false`, encrypting Slack webhooks at rest, and blocking dispatch unless explicit consent is granted.
  - Wired all 12 PRD §10 `usage_events` funnel events (`account_connected`, `connection_test_pass`, `connection_test_fail`, `inventory_sync_completed`, `billing_import_completed`, `finding_generated`, `finding_opened`, `finding_reviewed`, `finding_dismissed`, `scenario_created`, `report_exported`, `user_returned`).
  - Added `/settings` UI page for opt-in alert configuration.
- **Where:**
  - `backend/cloudleak/reports/service.py` (`build_simple_pdf`, `findings_to_csv`, `costs_to_csv`, `generate_weekly_summary`, `dispatch_alert_if_consented`)
  - `backend/cloudleak/api/routes_reports.py`, `backend/cloudleak/api/routes_accounts.py`
  - `frontend/src/app/settings/page.tsx`, `frontend/src/components/FindingsView.tsx`, `frontend/src/components/CostDashboardView.tsx`
- **Tests:** `backend/tests/test_sprint14_reports_alerts_exports.py` (1 test covering all 12 funnel events, filtered CSV/PDF exports, and zero-consent alert suppression).

## [S-13] — Infrastructure Relationship Graph
- **What was done:**
  - Extended `RDSCollector` to emit `vpc_subnet` (`uses_subnet`) and `security_group` (`uses_security_group`) edges alongside existing EC2→EBS and LB→TargetGroup edges (with ECS explicitly documented as deferred in `docs/DECISIONS.md`).
  - Implemented focused BFS neighborhood endpoint `GET /api/resources/{id}/graph?depth=2` capped by `GRAPH_MAX_NODES` (default 200) with explicit `truncated` marker and edge provenance (`source_api`, `collected_at`, non-reachability disclaimer).
  - Built `ResourceGraphView` UI with edge provenance tooltips and mounted it on `/resources/[id]`.
- **Where:**
  - `backend/cloudleak/collectors/rds.py`, `backend/cloudleak/api/routes_graph.py`
  - `frontend/src/components/ResourceGraphView.tsx`, `frontend/src/app/resources/[id]/page.tsx`
  - `docs/DECISIONS.md`
- **Tests:** `backend/tests/test_sprint13_graph.py` (2 tests), `frontend/src/__tests__/sprint13.test.tsx` (1 test).

## [S-12] — Optional AI Explanation Layer (Gated)
- **What was done:**
  - Built `explain_record()` gated behind `AI_EXPLANATION_ENABLED` (default `false`; zero LLM calls when off).
  - Implemented strict runtime contract validation (`validate_explanation_contract`) rejecting any number absent from input JSON, any threshold mention, forbidden phrases (`safe to delete`, `waste confirmed`, `guaranteed`), and infrastructure action verbs (`delete`, `stop`, `terminate`, `resize`).
  - Logged redacted prompts and responses to `audit_events` (`ai.explanation_generated`) and wired an optional `"Explain in plain language"` button on `FindingDetailView`.
- **Where:**
  - `backend/cloudleak/ai/explain.py`, `backend/cloudleak/api/routes_ai.py`
  - `frontend/src/components/FindingDetailView.tsx`, `frontend/src/app/findings/[id]/page.tsx`
- **Tests:** `backend/tests/test_sprint12_ai_explain.py` (3 tests).

## [S-11] — What-If Cost Simulator (API & UI)
- **What was done:**
  - Activated `scenarios` and `scenario_assumptions` models across 5 scenario types: `instance_family_change`, `scheduled_stop`, `storage_capacity_change`, `retention_change`, and `regional_price_comparison`.
  - Enforced `"estimated difference"` wording (never `"guaranteed savings"`), explicit `excluded_costs: ["data_transfer", "ancillary"]`, pricing catalog version traceability, and `"not available"` fallback when pricing entries are missing.
  - Built `/scenarios` UI and `ScenarioSimulatorView` displaying the Assumptions panel prominently alongside results.
- **Where:**
  - `backend/cloudleak/api/routes_scenarios.py` (`POST /api/scenarios`, `GET /api/scenarios/{id}`)
  - `frontend/src/components/ScenarioSimulatorView.tsx`, `frontend/src/app/scenarios/page.tsx`
- **Tests:** `backend/tests/test_sprint11_simulator.py` (1 test), `frontend/src/__tests__/sprint11.test.tsx` (1 test).

## [S-10] — Versioned Pricing Catalog
- **What was done:**
  - Created offline AWS reference pricing fixture (`aws_reference_v1.json`) and ingestion/query module (`ingest_pricing_fixture`, `get_price`) tracking `version`, `source`, `source_timestamp`, `currency`, and `effective_date`.
  - Handled lookup misses, currency mismatches, and stale versions by returning `None` so callers render `"not available"` instead of hardcoded prices.
- **Where:**
  - `backend/cloudleak/pricing/catalog.py`, `fixtures/pricing/aws_reference_v1.json`
- **Tests:** `backend/tests/test_sprint10_pricing.py` (2 tests, including static scan asserting zero hardcoded SKU price dicts in `backend/cloudleak/`).

## [S-9] — Statistical Cost Anomaly Detection
- **What was done:**
  - Built deterministic day-of-week aware rolling 7d/28d baseline anomaly engine (no ML) requiring both percentage (`ANOMALY_PCT_THRESHOLD=25%`) and absolute (`ANOMALY_ABS_THRESHOLD_USD=$10`) thresholds plus minimum baseline volume (`ANOMALY_MIN_BASELINE_USD=$5`).
  - Suppressed incomplete/accruing periods (`data_completeness="partial"`) and `< 28` day histories (`data_completeness="insufficient_history"`), persisting confirmed anomalies as `findings` (`rule_id='cost_anomaly_v1'`) with 7d/28d `finding_evidence` rows.
  - Exposed `GET /api/accounts/{id}/anomalies` and wired anomaly badge/list onto `CostDashboardView`.
- **Where:**
  - `backend/cloudleak/anomaly/detector.py` (`evaluate_series_anomalies`, `detect_and_store_anomalies`)
  - `backend/cloudleak/api/routes_anomalies.py`
  - `frontend/src/components/CostDashboardView.tsx`, `frontend/src/app/costs/page.tsx`
- **Tests:** `backend/tests/test_sprint9_anomaly.py` (3 tests).

## [S-8] — Remaining 3 Detection Rules & Findings Review Workflow
- **What was done:**
  - Implemented `OldSnapshotRule` (`old_snapshot`), `UntaggedResourceRule` (`untagged_resource`, explicitly flagged as ownership hygiene with no savings claim), and `OversizedComputeRule` (`oversized_compute`, refusing instance-family recommendations when `memory_available=false` and requiring `pricing_catalog` entries when suggesting smaller families).
  - Implemented `GET /api/accounts/{id}/findings`, `GET /api/findings/{id}`, and `POST /api/findings/{id}/review` (`review`, `dismiss` with reason enum, `assign`, `note`, `reopen`) appending immutable rows to `finding_status_events` without mutating rule thresholds.
  - Built `/findings` and `/findings/[id]` UI pages (`FindingsView`, `FindingDetailView`) displaying evidence windows, caveats, and review controls.
- **Where:**
  - `backend/cloudleak/rules/old_snapshot.py`, `backend/cloudleak/rules/untagged_resource.py`, `backend/cloudleak/rules/oversized_compute.py`
  - `backend/cloudleak/api/routes_findings.py`
  - `frontend/src/components/FindingsView.tsx`, `frontend/src/components/FindingDetailView.tsx`, `frontend/src/app/findings/page.tsx`, `frontend/src/app/findings/[id]/page.tsx`
- **Tests:** `backend/tests/test_sprint8_rules345_workflow.py` (1 test), `frontend/src/__tests__/sprint8.test.tsx` (1 test).

## [S-7] — Findings Framework, CloudWatch Metrics Collector & Rules 1–2
- **What was done:**
  - Implemented bounded CloudWatch metrics collector (`CPUUtilization`, `NetworkIn`, `NetworkOut`, and explicit `CWAgent` `mem_used_percent` discovery setting `memory_available=false` when absent).
  - Built deterministic rule harness (`BaseDetectionRule`, `run_rules_engine`) enforcing evidence attachment, wording guard (`FORBIDDEN_PHRASES`), and traceable `pricing_catalog` cost lookups.
  - Implemented `IdleEC2Rule` (standby tag exclusion + `"insufficient evidence"` emission on missing metrics) and `UnattachedEBSRule` (age + recent-snapshot retention check).
- **Where:**
  - `backend/cloudleak/collectors/metrics.py` (`collect_ec2_metrics`)
  - `backend/cloudleak/rules/base.py`, `backend/cloudleak/rules/idle_ec2.py`, `backend/cloudleak/rules/unattached_ebs.py`
- **Tests:** `backend/tests/test_sprint7_findings_rules12.py` (1 test).

## [S-6] — Cost Dashboard UI & Scale Performance Validation
- **What was done:**
  - Built server-aggregated Cost Dashboard UI (`CostDashboardView`, `/costs`) with total spend, spend by service/region, daily trend chart, unallocated spend callout, last sync timestamp, filters, and `"Insufficient history"` Month-over-Month guard when `< 60` days exist.
  - Benchmarked 500-resource / 90-day fixture account (`< 2000 ms` p95) and recorded demo costs p95 (`26.89 ms`) in `docs/PERF.md`.
- **Where:**
  - `frontend/src/components/CostDashboardView.tsx`, `frontend/src/app/costs/page.tsx`, `docs/PERF.md`
- **Tests:** `backend/tests/test_sprint6_cost_dashboard_perf.py` (1 test), `frontend/src/__tests__/sprint6.test.tsx` (1 test).

## [S-5] — Billing Ingestion (Cost Explorer Baseline)
- **What was done:**
  - Implemented `BillingSource` interface, `CostExplorerSource` with throttling backoff, append-and-supersede late billing correction logic (`superseded_by` without in-place mutation or double-counting), `allocation_quality='unattributed'` flagging, mixed-currency guard, and `GET /api/accounts/{id}/costs`.
- **Where:**
  - `backend/cloudleak/billing/base.py`, `backend/cloudleak/billing/cost_explorer.py`, `backend/cloudleak/api/routes_costs.py`, `fixtures/aws/billing_scenarios.json`
- **Tests:** `backend/tests/test_sprint5_billing.py` (2 tests).

## [S-4] — Inventory API, Resource Detail, Sync Banner & Basic Demo Fixtures
- **What was done:**
  - Implemented cursor-paginated `GET /api/accounts/{id}/resources` (type/region/state/tag filters), `GET /api/resources/{id}` (ownership, relationships, metrics, service-level cost provenance), `POST /api/demo/bootstrap`, and `cloudleak.cli.seed_demo` loading 12 demo resources + 7d costs + metrics from `/fixtures/demo/basic_demo.json`.
  - Built Next.js 14 App Router UI (`AppShell`, `SyncStatusBanner`, `InventoryView`, `ResourceDetailView`, `/`, `/resources/[id]`) with `Public Sans` + `IBM Plex Mono` typography and verified zero AWS network calls & demo p95 (`21.63 ms`).
- **Where:**
  - `backend/cloudleak/api/routes_resources.py`, `backend/cloudleak/api/routes_demo.py`, `backend/cloudleak/cli/seed_demo.py`, `fixtures/demo/basic_demo.json`
  - `frontend/src/app/page.tsx`, `frontend/src/app/resources/[id]/page.tsx`, `frontend/src/components/{AppShell,InventoryView,ResourceDetailView,SyncStatusBanner}.tsx`
- **Tests:** `backend/tests/test_sprint4_inventory_demo.py` (1 test), `frontend/src/__tests__/sprint4.test.tsx` (3 tests).

## [S-3] — RDS, S3 Metadata-Only, Load Balancer Collectors & Sync Endpoints
- **What was done:**
  - Implemented `RDSCollector` (instances + clusters), `S3MetadataCollector` (bucket metadata only — never `ListObjects` or `GetObject`), and `LoadBalancerCollector` (ALB/NLB/CLB + Target Groups).
  - Implemented non-blocking `POST /api/accounts/{id}/sync` (requiring `Idempotency-Key`), `GET /api/accounts/{id}/sync-status` (`partial_coverage` + per-collector status), and `GET /api/accounts/{id}/unsupported-services`.
- **Where:**
  - `backend/cloudleak/collectors/rds.py`, `backend/cloudleak/collectors/s3.py`, `backend/cloudleak/collectors/lb.py`, `backend/cloudleak/api/routes_sync.py`, `fixtures/aws/mvp_all_services.json`
- **Tests:** `backend/tests/test_sprint3_collectors_sync.py` (2 tests, including spy proving S3 never invokes object APIs).

## [S-2] — Reusable Collector Framework, EC2 & EBS Collectors
- **What was done:**
  - Implemented `BaseCollector`, `FixtureCollectorClientProvider`, bounded-concurrency `run_sync()` with exponential backoff + jitter, deterministic resource upsert on `(provider, account_id, region, resource_type, native_id)`, N-consecutive-miss deletion (`SYNC_MISSING_THRESHOLD=3`), and failure preservation (failed collectors never erase valid inventory).
  - Implemented `EC2Collector` (`ec2:DescribeInstances`) and `EBSCollector` (`ec2:DescribeVolumes`, `ec2:DescribeSnapshots`).
- **Where:**
  - `backend/cloudleak/collectors/{base,runner,ec2,ebs}.py`, `fixtures/aws/ec2_ebs_happy.json`
- **Tests:** `backend/tests/test_sprint2_collectors.py` (4 tests).

## [S-1] — AWS Read-Only Connection & Security Foundation
- **What was done:**
  - Implemented `POST /api/cloud-accounts/aws/connect`, `POST /api/cloud-accounts/{id}/test`, `GET /api/cloud-accounts`, and `DELETE /api/cloud-accounts/{id}` with STS `AssumeRole` + server-generated `ExternalId`.
  - Added Fernet encryption at rest (`crypto.py`), strict input validation (`validation.py` rejecting root ARNs and malformed IDs), `SecretRedactionFilter` (`redact.py`), `RequestIDMiddleware` (`request_id.py`), `audit_events` logging, and CLI probe (`python -m cloudleak.cli.probe`).
- **Where:**
  - `backend/cloudleak/api/routes_accounts.py`, `backend/cloudleak/aws/sts_client.py`, `backend/cloudleak/security/{crypto,validation}.py`, `backend/cloudleak/middleware/{redact,request_id}.py`, `backend/cloudleak/cli/probe.py`, `fixtures/aws/sts_scenarios.json`
- **Tests:** `backend/tests/test_sprint1_connection_security.py` (4 tests).

## [S-0] — Foundation, Schema, Stack Lock & Open Decisions
- **What was done:**
  - Locked stack, resolved PRD §16 open decisions (`docs/DECISIONS.md`), authored threat model (`docs/SECURITY.md`), created initial Alembic migration for all 22 `tenant_id`-scoped tables, built tenant isolation query helpers (`tenant.py`), authored 3 split read-only IAM policy files (`inventory.json`, `billing.json`, `metrics.json`), defined typed interfaces (`types.py`), and configured `docker-compose.yml`.
- **Where:**
  - `backend/cloudleak/db/{base,models,tenant}.py`, `backend/cloudleak/types.py`, `backend/policies/{inventory,billing,metrics}.json`, `migrations/versions/0001_initial_schema.py`, `docs/{DECISIONS,SECURITY,API_SPEC,DATA_MODEL,PRD}.md`, `docker-compose.yml`, `.env.example`
- **Tests:** `backend/tests/test_sprint0_foundation.py` (4 tests).
