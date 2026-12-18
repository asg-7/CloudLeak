# CloudLeak — API Specification (`API_SPEC.md`)

All endpoints require workspace authorization (`X-Tenant-Id` / `X-Workspace-Id` or authenticated workspace context), return `X-Request-Id`, and use typed Pydantic schemas. Secrets are never returned after initial setup.

## Planned & Implemented Endpoints

| Sprint | Method & Path | Summary | Status |
|---|---|---|---|
| S1 | `POST /api/cloud-accounts/aws/connect` | Start AWS cross-account connection workflow (generates `external_id`) | Implemented (S1) |
| S19 | `POST /api/cloud-accounts/azure/connect` | Start read-only Azure Service Principal connection (Reader RBAC only) | Implemented (S19) |
| S1 | `POST /api/cloud-accounts/{id}/test` | Assume role via STS, verify identity & per-collector read permissions | Implemented (S1) |
| S1 | `GET /api/cloud-accounts` | List workspace cloud accounts (paginated) | Implemented (S1) |
| S1 | `DELETE /api/cloud-accounts/{id}` | Disconnect account & return IAM revocation steps | Implemented (S1) |
| S3 | `POST /api/accounts/{id}/sync` | Enqueue background inventory/metrics sync (`Idempotency-Key` required) | Implemented (S3) |
| S3 | `GET /api/accounts/{id}/sync-status` | Per-collector health, `last_success_at`, `partial_coverage` | Implemented (S3) |
| S3 | `GET /api/accounts/{id}/unsupported-services` | Explicit list of unsupported AWS services | Implemented (S3) |
| S4 | `GET /api/accounts/{id}/resources` | Paginated inventory with type/region/tag/state filters | Implemented (S4) |
| S4 | `GET /api/resources/{id}` | Resource detail with identity, tags, relations, metrics, cost provenance | Implemented (S4) |
| S5 | `GET /api/accounts/{id}/costs` | Server-side cost aggregates, daily series, unallocated spend | Implemented (S5) |
| S8 | `GET /api/accounts/{id}/findings` | Filterable list of findings (`rule_id`, `status`, `confidence`) | Implemented (S8) |
| S8 | `GET /api/findings/{id}` | Finding detail with evidence rows, caveats, status history | Implemented (S8) |
| S8 | `POST /api/findings/{id}/review` | Review workflow (`review`, `dismiss`, `assign`, `note`, `reopen`) | Implemented (S8) |
| S11 | `POST /api/scenarios` | Create what-if cost scenario | Implemented (S11) |
| S11 | `GET /api/scenarios/{id}` | Retrieve scenario estimate & explicit assumptions | Implemented (S11) |
| S12 | `POST /api/ai/explain` | Optional deterministic-grounded explanation (gated by `AI_EXPLANATION_ENABLED`) | Implemented (S12) |
| S13 | `GET /api/resources/{id}/graph` | Focused neighborhood relationship graph (`depth`, `GRAPH_MAX_NODES`) | Implemented (S13) |
| S14 | `GET/PUT /api/workspaces/{id}/alerts` | Opt-in alert preferences (`consent=false` default) | Implemented (S14) |
| S14 | `GET /api/accounts/{id}/exports/findings` | Filtered CSV/PDF findings export | Implemented (S14) |
| S14 | `GET /api/accounts/{id}/exports/costs` | Filtered CSV/PDF cost export | Implemented (S14) |
