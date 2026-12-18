# CloudLeak --- Product Requirements Document

**Document status:** Proposed / implementation-ready baseline\
**Version:** 1.0\
**Product type:** Cloud cost and infrastructure intelligence\
**Primary users:** Indie developers, startups, small engineering teams,
cloud engineers\
**Initial cloud provider:** AWS\
**Expansion provider:** Microsoft Azure, after AWS validation\
**Initial access model:** Read-only cloud connection

------------------------------------------------------------------------

## 0. Executive summary

CloudLeak helps small engineering teams understand what is running in
their cloud accounts, what it costs, which resources may be wasteful,
and what they should investigate next.

Cloud consoles expose large amounts of infrastructure and billing data,
but users still have to connect resource inventory, utilisation metrics,
ownership tags and cost information. CloudLeak brings these signals
together into an evidence-backed investigation workflow.

The product is not an autonomous cloud cleanup bot. It must never
delete, stop, resize or modify customer infrastructure in the MVP. Its
purpose is to discover, explain, estimate and recommend. Human operators
remain responsible for decisions.

### Product thesis

A developer should be able to connect a read-only AWS account and
quickly obtain: - A clear resource inventory. - A cost breakdown. -
Evidence-backed potential waste findings. - Cost anomaly alerts. -
Transparent savings estimates. - A safe what-if simulator.

### Resume alignment

The product extends demonstrated strengths:

-   End-to-end Python pipelines, ingestion and feature engineering from
    Tata Steel.
-   Operational dashboards and KPI reporting from Tata Steel and Elevate
    Labs.
-   Data cleaning, deduplication and validation across 50K+ records at
    Elevate Labs.
-   Statistical/ML model benchmarking from the KIIT ML internship.
-   Anomaly detection experience using Isolation Forest on EV
    battery-cycle data.
-   Cloud learning and AI/cloud certifications, while providing a
    practical opportunity to deepen IAM, APIs, telemetry and deployment
    knowledge.

The project should be framed as a cloud engineering and data product,
not merely an anomaly-detection dashboard.

------------------------------------------------------------------------

## 1. Problem definition

### 1.1 User problem

Small teams often create cloud resources faster than they document and
review them. Over time: - Resources lose clear ownership. - Development
environments remain running. - Disks and snapshots accumulate. -
Workloads are oversized. - Usage patterns change. - Costs rise without a
clear explanation. - Billing data and infrastructure inventory live in
separate places.

Users need to answer: - What do we have? - What is costing money? - What
changed? - What appears idle or oversized? - Which findings are safe to
investigate? - How much might an optimisation save? - What assumptions
support that estimate?

### 1.2 Target outcomes

CloudLeak should reduce the time needed to investigate cloud spending
and surface high-value review candidates.

It must not promise guaranteed savings. It reports evidence and
estimates, not certainty.

### 1.3 Non-goals

Initial product will not: - Automatically stop or delete resources. -
Modify IAM policies. - Replace AWS Cost Explorer or billing systems. -
Guarantee exact resource-level costs when allocation data is
unavailable. - Call every low-utilisation resource waste. - Support
every AWS service in the first release. - Require an LLM for core
detection. - Store long-lived cloud access keys. - Treat estimated
savings as realised savings.

------------------------------------------------------------------------

## 2. Personas and jobs to be done

### Persona A --- Indie developer

**Context:** Runs a few production and experimental workloads.

**Jobs:** - Find forgotten resources. - Understand monthly spending. -
Get notified about unusual increases. - Avoid accidentally deleting
production dependencies.

**Success:** Quickly identifies what deserves investigation.

### Persona B --- Startup engineering lead

**Context:** Several engineers deploy services and create
infrastructure.

**Jobs:** - Understand resource ownership. - Identify spend growth. -
Find untagged resources. - Prioritise optimisation work. - Share
findings with the team.

**Success:** A repeatable monthly infrastructure review.

### Persona C --- Cloud engineer

**Context:** Responsible for account hygiene and operational efficiency.

**Jobs:** - Inspect resource inventory. - Correlate costs and metrics. -
Review idle/oversized candidates. - Understand resource relationships. -
Validate recommendations.

**Success:** Less manual console hopping and more evidence per
investigation.

### Persona D --- Technical founder

**Context:** Wants to understand cloud burn without a dedicated FinOps
team.

**Jobs:** - See major cost drivers. - Understand changes in spend. -
Estimate the impact of proposed changes. - Receive concise weekly
reports.

**Success:** Better cost visibility without hiring a specialist.

------------------------------------------------------------------------

## 3. Product principles

1.  **Read-only first:** No infrastructure mutation in MVP.
2.  **Evidence before recommendation:** Every finding shows the data and
    observation window behind it.
3.  **Cost is not always attributable:** Mark estimates and shared costs
    honestly.
4.  **Low utilisation is not proof of waste:** Account for standby,
    burst, scheduled and critical workloads.
5.  **Provider abstraction:** Normalise common concepts without hiding
    provider-specific detail.
6.  **Deterministic core:** Rules and statistical methods power
    findings; AI explains, it does not invent.
7.  **Security is a feature:** Least privilege, short-lived credentials
    and clear revocation instructions.
8.  **Free-tier aware:** Avoid architecture that requires expensive
    always-on infrastructure.

------------------------------------------------------------------------

## 4. Scope and release strategy

### Release 0 --- AWS data feasibility spike

Before building a full dashboard, prove that the required data can be
collected accurately.

Deliverables: - AWS read-only role setup guide. - Resource inventory for
a limited set of services. - Cost and usage import. - CloudWatch metric
retrieval for supported resource types. - Normalised internal resource
schema. - Fixture account data and tests. - Clear list of missing
permissions and unsupported services.

Exit criteria: - No write permissions required. - Every collected record
has account, region, timestamp and source. - Missing data is represented
explicitly. - Cost figures can be traced to their source and time
window.

### Release 1 --- AWS inventory and cost visibility (MVP)

Must include: - Account connection using cross-account role / temporary
credentials. - Resource inventory for selected services. - Cost
ingestion using AWS billing APIs/data exports as available. - Cost
breakdown by service, region and tag where available. - Basic resource
detail pages. - Collection health and last-sync timestamp. - Demo mode
with synthetic data.

### Release 2 --- Waste findings and anomaly detection

Add: - Idle compute candidates. - Unattached storage candidates. -
Snapshot age/retention review candidates. - Missing ownership tags. -
Cost anomalies. - Evidence and confidence labels. - Notifications and
reports.

### Release 3 --- Infrastructure graph and what-if simulator

Add: - Resource relationship graph for supported services. - Cost
scenario calculator. - Workload scheduling estimates. - Recommendation
history and review status. - Team sharing.

### Release 4 --- Azure and integrations

Only after AWS product usage is validated: - Azure connector. -
Provider-neutral resource model expansion. - CLI. - Slack/email
alerts. - Team and organisation features.

------------------------------------------------------------------------

## 5. Functional requirements

Priority definitions: **P0** required for MVP; **P1** important after
MVP; **P2** later.

### FR-01 --- Account onboarding \[P0\]

-   User creates a CloudLeak workspace.
-   UI provides an AWS setup guide.
-   User creates a cross-account IAM role with read-only permissions.
-   User supplies role ARN and external ID / connection details required
    by the chosen secure flow.
-   Backend assumes role using temporary credentials.
-   Connection test verifies account identity and required read
    permissions.
-   User can disconnect/revoke the connection.

**Acceptance criteria** - CloudLeak never asks users to paste root
credentials. - No long-lived access key is required for the recommended
integration. - The UI lists missing permissions without exposing
secrets. - The account identity shown matches the connected AWS
account. - Failed connection does not create a falsely connected
account.

### FR-02 --- Least-privilege permission model \[P0\]

-   Define a documented policy for each collector.
-   Separate inventory, billing and metrics permissions.
-   Do not request write, delete, stop, resize or policy-modification
    permissions.
-   Version the policy document.
-   Explain why each permission is needed.
-   Detect permission failures per collector.

**Acceptance criteria** - Automated test or policy review confirms no
mutation actions are included in the MVP policy. - Permission failures
are visible and actionable. - A user can remove the role trust
relationship to revoke access.

### FR-03 --- Resource discovery \[P0\]

Initial AWS service coverage should be intentionally limited and
documented. Suggested first services: - EC2 instances. - EBS volumes and
snapshots. - RDS instances. - S3 buckets (metadata only; do not inspect
object contents). - Load balancers. - ECS services only if collection
complexity is manageable.

Capture where available: - Account ID. - Region. - Resource ARN/ID. -
Resource type. - Name and tags. - Creation time. - State. - Related
resource IDs. - Collection timestamp. - Source API.

**Acceptance criteria** - Each supported collector has fixture tests. -
Unsupported services are not silently omitted from a claim of complete
inventory. - Resource records are upserted idempotently. -
Deleted/missing resources are marked based on repeated observations, not
a single transient API failure.

### FR-04 --- Cost ingestion \[P0\]

Use the appropriate AWS billing source, such as Cost Explorer or a
configured Cost and Usage Report / Data Export, depending on access and
account setup.

Capture: - Billing period. - Service. - Region. - Usage type where
available. - Linked account where available. - Cost amount and
currency. - Amortisation/charge type where available. - Tags or
allocation dimensions where configured. - Source and import timestamp.

Requirements: - Never assume resource-level cost attribution exists. -
Explain that shared service costs may not map cleanly to a single
resource. - Store raw import references or reproducible source
metadata. - Handle delayed billing updates and corrections.

### FR-05 --- Cost dashboard \[P0\]

Display: - Total spend for selected period. - Spend by service. - Spend
by region. - Daily trend. - Month-over-month comparison where enough
data exists. - Unallocated/unattributed spend. - Last successful billing
sync.

Filters: - Date range. - Account. - Region. - Service. - Tags where
allocation data is available.

### FR-06 --- Resource detail \[P0\]

Each resource page should show: - Identity and type. - Region and
account. - Tags and ownership indicators. - State. - Related
resources. - Available utilisation metrics. - Attributed or estimated
cost with provenance. - Findings linked to this resource. - First/last
observed timestamps.

### FR-07 --- Waste detection rules \[P1\]

Initial candidate rules:

**Idle EC2 candidate** - Evaluate CPU and network metrics over a
configurable observation window. - Account for missing metrics,
scheduled use, known standby tags and workload role. - Require sustained
evidence rather than one low-usage period. - Output as "review
candidate," not "waste confirmed."

**Unattached EBS volume** - Check attachment state and age. - Check
whether recent snapshots or operational policies suggest intentional
retention. - Estimate storage cost only when pricing inputs are
available.

**Old snapshot candidate** - Show age, associated volume if known and
retention context. - Do not recommend deletion without a retention
policy and explicit review.

**Untagged resource** - Detect missing owner, environment or cost-centre
tags. - This is an ownership hygiene finding, not a direct savings
claim.

**Oversized compute candidate** - Compare CPU, network and memory where
memory metrics are actually available. - If memory metrics are
unavailable, say so. - Suggest candidate instance families only when a
valid mapping exists.

Each finding must contain: - Rule ID and version. - Resource ID. -
Evidence window. - Metrics used. - Thresholds. - Confidence category. -
Estimated monthly cost or "not available." - Explanation. - Recommended
investigation. - Known caveats.

### FR-08 --- Cost anomaly detection \[P1\]

Start with explainable statistical baselines: - Day-of-week aware
rolling baseline where sufficient history exists. - Percentage and
absolute-spend thresholds. - Service-level and account-level
anomalies. - Minimum data-volume threshold. - Suppression for incomplete
billing periods.

Output: - Observed amount. - Expected range. - Deviation. - Period. -
Affected service/region. - Data completeness indicator.

Machine learning should be introduced only after enough historical data
exists to validate it.

### FR-09 --- Infrastructure relationship graph \[P1\]

Show known relationships for supported services, such as: - EC2 to EBS
volume. - Load balancer to target group. - RDS to subnet/security group
where available. - ECS service to cluster and load balancer where
supported.

Every edge must carry its source API and collection time.

The graph should not imply network reachability or runtime dependency
unless the collected evidence supports it.

### FR-10 --- What-if cost simulator \[P1\]

Allow users to model scenarios such as: - Change instance family/size. -
Stop a non-production instance on a schedule. - Change storage capacity
or retention assumptions. - Compare regional or service pricing where
supported.

Inputs and assumptions must be visible: - Current configuration. -
Proposed configuration. - Pricing source and timestamp. - Usage
assumptions. - Operating hours. - Data transfer and ancillary costs
excluded, if any.

Output: - Estimated current cost. - Estimated scenario cost. - Estimated
difference. - Assumptions and exclusions.

Do not label a scenario estimate as guaranteed savings.

### FR-11 --- Findings workflow \[P1\]

Users can: - Mark finding as reviewed. - Dismiss with a reason. - Assign
an owner. - Add notes. - Reopen after new evidence. - Track status
history.

Dismissal reasons can include: - Intentional standby. - Required for
compliance. - Scheduled workload. - Cost estimate inaccurate. - False
positive. - Other.

This feedback can later improve rules, but must not silently change rule
behaviour.

### FR-12 --- Reports and alerts \[P1/P2\]

-   Weekly summary.
-   New high-priority findings.
-   Cost anomaly notification.
-   Sync failure alert.
-   Export CSV/PDF.
-   Email or Slack delivery only after user configuration and consent.

### FR-13 --- Azure connector \[P2\]

Implement only after AWS normalisation is stable.

Map provider concepts into a common model while preserving native
identifiers and provider-specific fields. Do not force incompatible
services into misleading equivalence.

------------------------------------------------------------------------

## 6. Non-functional requirements

### Security

-   Read-only permissions for all MVP cloud operations.
-   Prefer cross-account role assumption and temporary credentials.
-   Never store plaintext access keys.
-   Encrypt tokens and connection metadata.
-   Strict tenant isolation.
-   No cloud credentials in browser storage or frontend logs.
-   Redact secrets from application logs.
-   Audit connection creation, use and revocation.
-   Rate-limit collectors.
-   Validate account IDs and role ARNs.
-   Do not execute user-supplied scripts in the backend.
-   Provide a documented disconnection and data deletion process.

### Reliability

-   Collectors are idempotent and retryable.
-   Each collector reports its own status.
-   Partial account coverage is visible.
-   API throttling uses exponential backoff and jitter.
-   Sync jobs have bounded concurrency.
-   A failed collector does not erase previously valid inventory.
-   Billing corrections and late-arriving data are handled.

### Performance targets (initial, to be measured)

-   Dashboard API p95 under 2 seconds for normal account sizes.
-   Inventory pages paginated.
-   Cost aggregation performed server-side.
-   Background collection does not block user requests.
-   Graph queries return focused neighbourhoods rather than full account
    topology.

### Cost controls

-   Configurable sync frequency.
-   Per-account API call budgets.
-   Cache stable resource metadata.
-   Avoid high-frequency metric polling.
-   Store only metrics needed for supported rules.
-   Retention policies for raw and aggregated metrics.
-   Demo mode uses static synthetic data.

------------------------------------------------------------------------

## 7. Data model (logical)

Core entities: - `users` - `workspaces` - `cloud_accounts` -
`cloud_connections` - `provider_permissions` - `resources` -
`resource_relationships` - `resource_observations` - `metric_samples` -
`billing_imports` - `cost_records` - `pricing_catalog` - `findings` -
`finding_evidence` - `finding_status_events` - `recommendations` -
`scenarios` - `scenario_assumptions` - `sync_jobs` - `audit_events` -
`usage_events`

Important modelling rules: - Every record belongs to a workspace and
cloud account. - Resource identity includes provider, account, region,
resource type and native ID. - Observations are timestamped and
source-attributed. - Cost records preserve currency, billing period and
cost basis. - Findings are versioned by rule ID/version. - Evidence is
stored separately from recommendation prose. - Scenario calculations
preserve all assumptions and pricing versions. - Tenant ID is enforced
in every query path.

------------------------------------------------------------------------

## 8. API outline

Representative endpoints; final schemas belong in `API_SPEC.md`.

-   `POST /api/cloud-accounts/aws/connect` --- create connection
    workflow.
-   `POST /api/cloud-accounts/{id}/test` --- validate access.
-   `GET /api/cloud-accounts` --- list connected accounts.
-   `DELETE /api/cloud-accounts/{id}` --- disconnect.
-   `GET /api/accounts/{id}/resources` --- paginated inventory.
-   `GET /api/resources/{id}` --- resource detail.
-   `GET /api/accounts/{id}/costs` --- cost aggregates.
-   `GET /api/accounts/{id}/findings` --- findings list.
-   `GET /api/findings/{id}` --- finding evidence and details.
-   `POST /api/findings/{id}/review` --- update review status.
-   `POST /api/accounts/{id}/sync` --- request collection.
-   `POST /api/scenarios` --- create what-if scenario.
-   `GET /api/scenarios/{id}` --- retrieve scenario result.
-   `GET /api/accounts/{id}/sync-status` --- collector health.

API requirements: - Typed schemas and validation. - Pagination. -
Request IDs. - Workspace-level authorisation. - Idempotency keys for
connection/sync requests. - No secrets returned after initial secure
setup.

------------------------------------------------------------------------

## 9. Detection and cost methodology

### Detection pipeline

1.  Collect inventory.
2.  Collect billing data.
3.  Collect relevant metrics.
4.  Normalise units and timestamps.
5.  Validate data completeness.
6.  Run deterministic detection rules.
7.  Attach evidence.
8.  Calculate cost estimate only when inputs are available.
9.  Store finding and rule version.
10. Present review workflow.

### Cost estimation

A cost estimate should identify: - Pricing source. - Region. - Resource
class. - Billing period. - Usage assumptions. - Discounts/credits
excluded or included. - Shared costs not allocated. - Currency
conversion, if used.

When exact attribution is impossible, show account/service-level context
instead of inventing per-resource precision.

### AI role

AI may: - Summarise a finding in plain language. - Explain technical
implications. - Help users compare scenarios. - Generate a weekly
narrative from structured findings.

AI must not: - Invent cost numbers. - Change thresholds. - classify
resources as safe to delete without evidence. - perform infrastructure
actions. - override deterministic evidence.

------------------------------------------------------------------------

## 10. Analytics and product success

Track: - Account connected. - Connection test success/failure. -
Inventory sync completed. - Billing import completed. - Finding
generated. - Finding opened. - Finding reviewed/dismissed. - Scenario
created. - Report exported. - User returned.

North-star candidate: **weekly reviewed findings per connected
account**, with a quality guardrail based on false-positive feedback.

Initial validation targets: - 5--10 external AWS accounts connected. -
Users review at least one finding. - At least three users confirm that a
finding led to a useful investigation or operational decision. - Track
false-positive and "not enough evidence" rates. - No savings claims
until a user confirms a real change and measured bill impact.

These are validation goals, not achieved results.

------------------------------------------------------------------------

## 11. Risks and mitigations

  -----------------------------------------------------------------------
  Risk                                Mitigation
  ----------------------------------- -----------------------------------
  Cloud permissions are intimidating  Clear setup wizard, read-only
                                      policy, demo mode

  Billing data is delayed or          Completeness indicators and source
  incomplete                          timestamps

  False positive labels critical      Review candidate wording,
  resource as waste                   contextual exclusions

  Resource-level cost unavailable     Show service-level cost and explain
                                      attribution gap

  Cloud API throttling                Backoff, caching and bounded
                                      collectors

  Security breach                     Temporary credentials, encryption,
                                      tenant isolation, audit

  Scope becomes too broad             AWS + selected services first

  Free hosting becomes expensive      Sync budgets, quotas, retention and
                                      user-triggered refresh

  Savings estimate is misleading      Show formulas, pricing source and
                                      assumptions
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 12. Monetisation hypothesis

Do not implement billing during MVP.

Potential later tiers: - Free: one account, limited resource count and
scheduled sync. - Pro: multiple accounts, longer history, advanced
findings and reports. - Team: shared workspaces, ownership workflow,
alerts and audit. - Consultant: multiple client accounts with strict
tenant separation.

Validate willingness to pay with small startups and independent
developers before implementing subscriptions.

------------------------------------------------------------------------

## 13. Recommended implementation plan

### Milestone 0 --- Cloud data and IAM spike

-   Write threat model.
-   Define read-only role.
-   Build a minimal collector for one service.
-   Validate temporary role assumption.
-   Test permission-denied and throttling behaviour.
-   Create synthetic fixtures.
-   Document data coverage.

### Milestone 1 --- Normalised inventory

-   AWS account connection.
-   EC2 and EBS collectors.
-   Resource schema.
-   Sync jobs and status.
-   Resource inventory UI.
-   Tenant isolation tests.

### Milestone 2 --- Billing intelligence

-   Cost source integration.
-   Service/region breakdown.
-   Time-series cost view.
-   Missing allocation indicators.
-   Billing import idempotency and reconciliation.

### Milestone 3 --- Findings engine

-   Idle compute candidate.
-   Unattached volume candidate.
-   Untagged resource finding.
-   Evidence schema.
-   Rule tests and finding review workflow.

### Milestone 4 --- Anomaly and scenario engine

-   Statistical cost baseline.
-   Anomaly explanation.
-   Pricing catalogue.
-   What-if scenario calculations.
-   Explicit assumptions and limitations.

### Milestone 5 --- Graph and reports

-   Resource relationship collectors.
-   Focused topology view.
-   Weekly report.
-   Export.
-   Alert preferences.

### Milestone 6 --- Beta and adoption

-   Synthetic demo account.
-   Setup documentation.
-   Recruit 5--10 external AWS users.
-   Observe onboarding friction.
-   Measure false positives.
-   Fix data quality and trust issues before Azure expansion.

------------------------------------------------------------------------

## 14. Definition of done

MVP is not done because a cost dashboard renders.

It is done when: - A user can follow documented steps to connect an AWS
account. - The role is read-only and verified. - Inventory matches the
supported AWS API responses. - Cost totals are traceable to their source
and period. - Missing permissions and incomplete data are visible. -
Findings show evidence and caveats. - No infrastructure mutation is
possible through the MVP. - Tenant isolation and credential handling are
tested. - Sync failures are recoverable and observable. - A demo mode
works without cloud credentials. - External users have completed real
investigations. - Limitations are documented honestly.

------------------------------------------------------------------------

## 15. Portfolio narrative

The strongest truthful narrative connects the project to prior work:

-   **Operational analytics:** Apply the KPI dashboard experience from
    Tata Steel and Elevate Labs to cloud infrastructure.
-   **Pipeline engineering:** Extend the ingestion, transformation,
    validation and reporting work from both internships.
-   **Anomaly detection:** Apply the evaluation mindset from the EV
    battery anomaly detector, but use transparent statistical baselines
    before complex ML.
-   **Data quality:** Use the deduplication and metric-integrity lesson
    from Elevate Labs to prevent misleading cloud cost reports.
-   **Production discipline:** Demonstrate least privilege, retries,
    observability, tenant isolation and safe failure handling.

Avoid claiming "saved ₹X" until a user confirms a real optimisation and
the resulting bill change is measured. Distinguish estimated opportunity
from realised savings.

------------------------------------------------------------------------

## 16. Open decisions to resolve before coding

1.  Which AWS billing path will be supported first: Cost Explorer API or
    Cost and Usage Report/Data Export?
2.  Which AWS services are included in the first inventory release?
3.  What is the minimum CloudWatch metric set required for idle compute
    analysis?
4.  How will the cross-account role setup and external ID be generated
    and validated?
5.  What resource and account limits fit the free deployment?
6.  Which pricing source will power the first what-if calculator?
7.  How long will raw metrics and billing records be retained?

**Recommended default:** Prove secure read-only AWS access and data
correctness with a CLI collector before building the dashboard. If
collection and attribution are unreliable, a polished UI will only make
unreliable numbers look convincing.
