# CloudLeak — Threat Model & Security Architecture (`SECURITY.md`)

**Scope:** Read-only AWS (and later Azure) cloud cost & infrastructure intelligence platform.

---

## 1. Security Invariants
1. **Read-only only:** Zero delete, stop, start, reboot, modify, put, create, attach, detach, terminate, revoke, or authorize permissions in any IAM policy or SDK call.
2. **No long-lived cloud keys:** Cross-account IAM Role + External ID + temporary STS credentials (`AssumeRole`) only.
3. **Zero secret persistence in browser or logs:** No temporary STS `AccessKeyId`, `SecretAccessKey`, `SessionToken`, or `Authorization` headers in API responses, browser storage (`localStorage`/`sessionStorage`), or application logs.
4. **Strict tenant isolation:** `tenant_id` (and `workspace_id`) is enforced on every database model and query path via `backend/db/tenant.py`.
5. **No arbitrary script execution:** User-supplied expressions/scripts are never evaluated in the backend.

---

## 2. STRIDE-Lite Threat Model

| Threat Category | Attack / Failure Vector | Mitigation | Verification |
|---|---|---|---|
| **Spoofing / Confused Deputy** | Attacker supplies another customer's AWS Role ARN to hijack read access into a third-party AWS account. | Server-generated random `external_id` bound to the CloudLeak workspace and required in the IAM Role trust policy `sts:ExternalId` condition. | Unit/integration tests verifying `ExternalId` generation, format validation, and STS `AssumeRole` passing `ExternalId`. |
| **Tampering / Permission Creep** | Accidental or malicious addition of mutating AWS actions (`ec2:TerminateInstances`, `iam:PutRolePolicy`, `s3:GetObject`) to CloudLeak IAM policies. | Three separate, versioned minimal read-only JSON policies (`inventory.json`, `billing.json`, `metrics.json`) with documented justification for every action. | Automated `pytest` audit (`test_iam_policies.py`) asserting zero mutating or object-read actions across all policy files. |
| **Repudiation** | Unaudited connection creation, permission checks, AI explanation prompts, or revocation events. | Immutable `audit_events` table logging `connection.created`, `connection.used`, `connection.test_failed`, `connection.revoked`, and redacted AI prompts/responses with `request_id` and `tenant_id`. | Integration tests asserting `audit_events` rows on every connection lifecycle event. |
| **Information Disclosure (Logs & Responses)** | Temporary STS credentials (`ASIA...`, `SecretAccessKey`, `SessionToken`) or bearer tokens leak into structured logs or API JSON responses. | Log redaction filter/middleware (`backend/middleware/redact.py`) scrubbing `AKIA*`, `ASIA*`, `SecretAccessKey`, `SessionToken`, `Authorization`, `X-Amz-Security-Token`; Fernet encryption at rest for connection metadata. | Automated redaction & credential-handling tests inspecting captured logs and HTTP responses. |
| **Information Disclosure (Cross-Tenant)** | Workspace A queries `resources`, `cost_records`, `findings`, or `cloud_accounts` belonging to Workspace B via ID enumeration. | Mandatory `TenantContext` helper (`backend/db/tenant.py`) scoping every SQLAlchemy query by `tenant_id` (and Postgres RLS compatibility). | Cross-tenant isolation tests across every endpoint verifying 404/empty isolation across workspaces. |
| **Denial of Service / Cost Exhaustion** | Runaway collector loops trigger AWS throttling or exhaust free-tier compute/DB quotas. | Bounded concurrency (`SYNC_MAX_CONCURRENCY`), exponential backoff with jitter, per-account API call budgets (`SYNC_API_BUDGET`), cursor pagination, and non-blocking background sync. | Collector throttling, budget-exceeded, and non-blocking sync tests. |
| **Replay / Duplicate Mutations** | Repeated `POST /sync` or billing re-imports corrupt inventory or double-count spend. | Required `Idempotency-Key` on sync endpoints; deterministic upsert key on resources; append-and-supersede (`superseded_by`) for billing corrections. | 2x/3x idempotency tests for collectors and billing imports. |

---

## 3. IAM Policy Action Justification

Policies are intentionally split into three separate files in `backend/policies/` (never collapsed into one):

### `inventory.json` (v1.0.0)
- `ec2:DescribeInstances`: Discover EC2 compute instances, tags, VPC/subnet, attached EBS volume IDs.
- `ec2:DescribeVolumes`: Discover EBS volume state, size, attachment metadata.
- `ec2:DescribeSnapshots`: Discover EBS snapshots owned by the account (`OwnerIds=['self']`) and age/volume lineage.
- `ec2:DescribeRegions`: Discover enabled AWS regions for scoped collection.
- `rds:DescribeDBInstances`, `rds:DescribeDBClusters`: Discover RDS databases and clusters.
- `s3:ListAllMyBuckets`, `s3:GetBucketLocation`, `s3:GetBucketTagging`, `s3:GetBucketVersioning`, `s3:GetPublicAccessBlock`: Discover S3 bucket **metadata only** (never `s3:GetObject` or `s3:ListBucket` objects).
- `elasticloadbalancing:DescribeLoadBalancers`, `elasticloadbalancing:DescribeTargetGroups`, `elasticloadbalancing:DescribeTags`: Discover ALB/NLB/CLB metadata and target-group relationships.
- `sts:GetCallerIdentity`: Verify assumed AWS account identity.
- `iam:GetRole`: Optional verification of role metadata when checking setup.

### `billing.json` (v1.0.0)
- `ce:GetCostAndUsage`: Retrieve Cost Explorer spend grouped by service, region, usage type, linked account, and allocation tags.
- `ce:GetCostAndUsageWithResources`: Optional resource-level Cost Explorer lookup where enabled by account owner.
- `pricing:GetProducts`: Query AWS Price List catalog for simulator/cost reference estimates.

### `metrics.json` (v1.0.0)
- `cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics`, `cloudwatch:ListMetrics`: Read `CPUUtilization`, `NetworkIn`, `NetworkOut`, and check whether `CWAgent` memory metrics exist.

---

## 4. Disconnection & Data Deletion
Users may call `DELETE /api/cloud-accounts/{id}` to mark the connection disconnected, delete encrypted connection metadata, emit a `connection.revoked` audit event, and receive explicit AWS IAM instructions to remove CloudLeak's trust relationship from their cross-account role.
