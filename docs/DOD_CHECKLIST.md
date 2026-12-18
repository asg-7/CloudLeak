# CloudLeak — Definition of Done Verification (`DOD_CHECKLIST.md`)

Verification against PRD §14 ("MVP is not done because a cost dashboard renders").

| PRD §14 Criterion | Status | Verification Evidence |
|---|---|---|
| User can follow documented steps to connect an AWS account | **Verified** | `OnboardingWizard` (`frontend/src/components/OnboardingWizard.tsx`), `test_sprint15_full_demo_onboarding.py`, `sprint15.test.tsx` |
| Role is read-only and verified | **Verified** | Split policies in `backend/policies/{inventory,billing,metrics}.json`, `test_iam_policies_are_split_versioned_and_read_only`, `test_zero_mutation_paths` |
| Inventory matches supported AWS API responses | **Verified (Fixtures)** | EC2, EBS, RDS, S3 metadata-only, LB collectors tested in `test_sprint2_collectors.py` and `test_sprint3_collectors_sync.py` |
| Cost totals are traceable to source and period | **Verified** | `billing_imports` + `cost_records` with `cost_basis`, `superseded_by`, and `unallocated` tracking in `test_sprint5_billing.py` |
| Missing permissions and incomplete data are visible | **Verified** | `GET /api/accounts/{id}/sync-status` (`partial_coverage`), `GET /unsupported-services`, `insufficient_history` & `partial` anomaly markers (`test_sprint3`, `test_sprint9`) |
| Findings show evidence and caveats | **Verified** | `finding_evidence` rows + `caveats` + zero forbidden phrases in `test_sprint7`, `test_sprint8`, `FindingDetailView` |
| No infrastructure mutation is possible through the MVP | **Verified** | `test_zero_mutation_paths` in `test_sprint18_dod_audits.py` |
| Tenant isolation and credential handling are tested | **Verified** | `test_tenant_isolation_all_endpoints` and `test_credential_handling_lifecycle` in `test_sprint18_dod_audits.py` |
| Sync failures are recoverable and observable | **Verified** | Exponential backoff + partial failure preservation + `GET /metrics/sync` + `docs/RUNBOOK.md` (`test_sprint2`, `test_sprint16`) |
| Demo mode works without cloud credentials | **Verified** | `python -m cloudleak.cli.seed_demo --workspace demo --full`, `test_sprint4_inventory_demo.py`, `test_sprint15_full_demo_onboarding.py` (boto3 blocked) |
| External users have completed real investigations | **Pending Operational Beta** | Instrumentation & onboarding guide complete (`docs/BETA_ONBOARDING.md`, `docs/BETA_REPORT.md`, `test_sprint17_beta_tuning.py`); live external AWS user recruitment not runnable in offline build |
| Limitations are documented honestly | **Verified** | `docs/DECISIONS.md`, `docs/SECURITY.md`, `docs/PROVIDER_ABSTRACTION.md`, `docs/BETA_REPORT.md` |
