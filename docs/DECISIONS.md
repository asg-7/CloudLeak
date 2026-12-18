# CloudLeak — Architecture & Product Decisions (`DECISIONS.md`)

This file records locked product, security, and technical decisions per PRD §16 and Standing Rules 2 & 12.

## Locked Stack (Sprint 0)

- **Backend:** FastAPI (Python 3.11), SQLAlchemy 2.x, Alembic migrations
- **Database:** PostgreSQL 15 via Supabase (RLS-ready); local Docker Postgres for dev; SQLite in-memory/file supported strictly as a fast test-harness driver alongside PostgreSQL migrations
- **Frontend:** Next.js 14 (App Router), TypeScript
- **Local Orchestration:** `docker-compose.yml` (`postgres`, `backend`, `frontend`)
- **Testing:** `pytest` (backend), `vitest` (frontend)

---

## Resolved PRD §16 Open Decisions

### 1. AWS Billing Path
- **Decision:** Use **AWS Cost Explorer API** (`ce:GetCostAndUsage`) first, wrapped behind a `BillingSource` interface so Cost and Usage Report (CUR) / AWS Data Exports can plug in later without schema changes.
- **Rationale:** Small teams and indie developers rarely have CUR/S3 exports configured on day one; Cost Explorer provides immediate read-only access with explicit `cost_basis` (`UnblendedCost` / `AmortizedCost` / `BlendedCost`) and `allocation_quality` tracking.

### 2. Initial Inventory Services (MVP)
- **Decision:** Support **EC2 instances**, **EBS volumes and snapshots**, **RDS instances and clusters**, **S3 buckets (metadata only)**, and **Load Balancers (ALB/NLB/CLB)**. ECS is deferred unless explicitly added later; unsupported services are returned explicitly by `GET /api/accounts/{id}/unsupported-services`. Because ECS collection is deferred, ECS-to-cluster/LB graph edges are intentionally skipped and documented (S13).
- **Resource Identity Rule:** Every normalized resource is uniquely keyed by `(provider, account_id, region, resource_type, native_id)`.

### 3. Minimum CloudWatch Metric Set
- **Decision:** Collect **`CPUUtilization`**, **`NetworkIn`**, and **`NetworkOut`** for compute (EC2).
- **Memory Caveat:** Memory utilization is **explicitly marked unavailable (`memory_available=false`)** unless a CloudWatch Agent metric (`CWAgent` / `mem_used_percent`) is present. Rules must never guess or assume memory headroom when `memory_available=false`.

### 4. Cross-Account Role Setup & External ID
- **Decision:** Cross-account IAM Role ARN + server-generated cryptographically random **External ID** (`uuid4`-based, 16+ characters, prefixed `cl-ext-`).
- **Security:** Never accept root credentials or long-lived IAM access keys. Backend assumes roles via AWS STS `AssumeRole` using short-lived temporary session credentials only.

### 5. Free-Tier Limits & Resource/Account Guardrails
- **Decision:** Configurable per-account sync frequency, per-account API call budget (`SYNC_API_BUDGET`), bounded concurrency (`SYNC_MAX_CONCURRENCY=4`), cached stable resource metadata (e.g., S3 bucket region), bounded CloudWatch metric polling window (`METRICS_WINDOW_DAYS=14`), and user-triggered syncs.

### 6. Pricing Source for What-If Simulator
- **Decision:** AWS Price List Query API / bulk reference catalog cached as versioned JSON per supported region and resource class (`pricing_catalog` table + `/fixtures/pricing/` for deterministic offline tests). Every lookup returns `(unit_price, version, source_timestamp)` or `None` ("not available").

### 7. Retention Policies (Raw Metrics & Billing Records)
- **Decision:** Separate raw vs. aggregated retention policies:
  - `metric_samples` (raw): default 30 days (`RETENTION_RAW_METRICS_DAYS=30`)
  - `resource_observations` (raw snapshots): default 90 days (`RETENTION_OBSERVATIONS_DAYS=90`)
  - `cost_records` (superseded historical corrections): retained 365 days (`RETENTION_COST_RECORDS_DAYS=365`); active (`superseded_by IS NULL`) billing summaries retained per workspace policy.

---

## Open Decisions

*None at Sprint 0 baseline. Any future unknown AWS API behavior, pricing rule, or attribution edge case must be logged here under "Open" before implementation.*
