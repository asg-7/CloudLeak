# CloudLeak — Beta Validation Report (`BETA_REPORT.md`)

## Status
- **Operational validation status:** **Pending live external user recruitment**.
- Local synthetic verification and beta telemetry instrumentation (`compute_beta_quality_metrics`, `tune_rule_thresholds`) are implemented and verified by `test_sprint17_beta_tuning.py`.
- No live external AWS accounts (target: 5–10 external accounts, ≥ 3 confirmed useful investigations) have been onboarded inside this local build environment; therefore, no real savings or external beta adoption claims are made here.

## Implemented Beta Quality Guardrails
1. **North-star KPI:** Weekly reviewed findings per connected account (`weekly_reviewed_findings_per_account`).
2. **Quality Guardrail:** Per-rule false-positive rate (`dismissed` with `reason='false_positive'`) and insufficient-evidence rate.
3. **Explicit Rule Tuning:** Any threshold adjustment requires an explicit `rule_version` bump via `tune_rule_thresholds()` and an accompanying `DECISIONS.md` entry.
