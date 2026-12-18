# CloudLeak — Provider Abstraction & Azure-Readiness Boundary (`PROVIDER_ABSTRACTION.md`)

## 1. Interface Contracts (`backend/cloudleak/providers/base.py`)
- `ProviderCollector`: Read-only discovery returning `CollectedResource` records with `native_payload` preserved intact.
- `ProviderBillingSource`: Normalized `BillingLineItem` ingestion preserving `currency`, `cost_basis`, and `allocation_quality`.
- `ProviderPricingSource`: Versioned, timestamped SKU pricing entries for `pricing_catalog`.
- `ProviderResourceMapper`: Explicit mapping from provider native schemas to normalized types without hiding provider-specific details.

## 2. What Is AWS-Shaped Today vs. Abstracted
| Concept | AWS-Specific Today | Provider-Neutral Abstraction |
|---|---|---|
| Account Identifier | 12-digit AWS Account ID (`^\d{12}$`) | `cloud_accounts.account_id` (`String(64)` — supports Azure Subscription UUID) |
| Resource Identity | ARN (`arn:aws:...`) | `(provider, account_id, region, resource_type, native_id)` with optional `arn` / Azure Resource URI in `native_payload` |
| Auth Flow | Cross-account IAM Role + External ID + STS | `cloud_connections` encrypted metadata (`auth_mode` in `metadata_encrypted`) |
| Regions | AWS regions (`us-east-1`, `us-west-2`) | Provider location strings (`eastus`, `westeurope`, `us-east-1`) |

## 3. Provider Mapping & "Do Not Force Equivalence" Caveats

| AWS Service | Azure Equivalent | Normalized `resource_type` | Explicit "Do Not Force Equivalence" Caveat |
|---|---|---|---|
| EC2 Instance | Azure Virtual Machine | `ec2_instance` / `azure_vm` (or `compute_vm` with `provider="azure"`) | Azure VM sizes, spot eviction, and Resource Group scope differ from AWS VPC/subnet placement; preserve `vmSize`, `resourceGroup`, and `location` in `native_payload`. |
| EBS Volume & Snapshot | Azure Managed Disk & Snapshot | `ebs_volume` / `azure_managed_disk`, `ebs_snapshot` / `azure_disk_snapshot` | Azure Managed Disks use SKU tiers (`Standard_LRS`, `Premium_LRS`) and `diskState` (`Unattached` vs AWS `available`), not EBS IOPS burst credits. |
| RDS Instance / Cluster | Azure SQL Database / Azure Database for PostgreSQL | `rds_instance` / `azure_sql_db` | Azure SQL DTU/vCore serverless models and Elastic Pools do not map 1:1 to RDS Multi-AZ instance classes; preserve native tier in `native_payload`. |
| S3 Bucket (metadata only) | Azure Blob Storage Account / Container (metadata only) | `s3_bucket` / `azure_blob_storage` | Azure Storage Accounts contain multiple containers and access tiers (`Hot`/`Cool`/`Archive`) at account/blob level; never inspect blob contents. |
| ALB / NLB / CLB | Azure Application Gateway / Azure Load Balancer | `load_balancer` | Azure distinguishes L7 Application Gateway (WAF/SKU v2) from L4 Load Balancer (Basic/Standard); preserve `sku` and `frontendIPConfigurations` in `native_payload`. |
