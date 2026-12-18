The user wants final, best prompts to create this project, using the critique from that file. They want the 13-sprint plan (or 20-sprint plan?) — the file references "20-sprint plan" and asks to use it to craft final prompts.

The user's uploaded file critiques the 20-sprint plan and suggests 3 tweaks:

1. Lock stack in S0  
2. Pull tenant isolation \+ secret redaction into S1 (not S17)  
3. Pull basic synthetic demo fixtures into S4

So the final plan is 20 sprints with those tweaks. But wait — the previous turn I proposed 13 sprints. The file says "Where that 20-sprint plan wins" — so they're referencing my 19/20-sprint plan from the earlier turn. Hmm, actually my original had 19 sprints (S0-S19). The file calls it 20-sprint. Either way.

The user wants "final and best prompts to create this". So they want actual copy-paste prompts for each sprint, ready to give to the AI agent.

I need to create per-sprint prompts. But 20 sprints is a lot. Let me think about scope. The user wants "prompts" — likely a structured prompt template \+ per-sprint briefs. Given length constraints, I should provide:

1. A master prompt template (global instructions \+ format)  
2. Per-sprint briefs — condensed but complete — for each sprint, with: scope, deliverables, constraints, exit criteria, and reference to PRD sections.

Given 20 sprints, this will be very long. But the user asked for "final and best prompts" — so completeness matters. Let me try to keep each sprint brief tight (5-8 lines each) but complete.

Actually, let me reconsider — the tweaks merge some things. Let me restructure into a coherent final sprint list applying the 3 tweaks:

Base: 19 sprints from my original (S0-S19). Apply tweaks:

* Stack lock → S0 addition  
* Tenant isolation \+ secret redaction → S1 (move from S17)  
* Demo fixtures → S4 (move from S16)

So S17 becomes: performance, load, cost-control tuning, observability, retention policy (no security tests).

S16 becomes: full demo mode polish \+ onboarding docs \+ beta readiness (basic fixtures already exist from S4).

Let me structure the final response as:

Part 1: Master prompt template — the boilerplate that wraps every sprint.  
Part 2: Sprint 0–19 briefs — each with the specific scope.

Actually, to make it truly useful, I should make each sprint prompt self-contained enough to copy-paste. That means each should include the standing rules (or a reference to them).

Let me structure:

* Master boilerplate (goes at top of every prompt)  
* Sprint 0 through Sprint 19, each with: Scope/Objective, Deliverables, Constraints (sprint-specific), Exit criteria, PRD refs

I should keep it tight. Let me plan content for each sprint carefully.

S0 — Foundation, Schema, Stack Lock, Open Decisions

* Stack: FastAPI \+ Supabase Postgres \+ Next.js \+ Docker local dev  
* Lock 7 decisions (defaults from earlier file)  
* Schema migrations for all 22 entities  
* Tenant isolation helper \+ test scaffold  
* Versioned IAM policy split (inventory/billing/metrics)  
* Threat model  
* DECISIONS.md, API\_SPEC.md, DATA\_MODEL.md skeleton  
* Exit: migrations clean, policy test 0 mutations, typed interfaces

S1 — AWS Read-Only Connection \+ Security Foundation

* Cross-account role \+ external ID (server-generated)  
* STS assume role, temporary creds  
* Connection endpoints (connect/test/list/delete)  
* Secret redaction middleware (log)  
* Encrypted connection metadata storage  
* Audit logging  
* Tenant isolation tests (enforced in queries)  
* Credential-handling test (no secrets in response/browser)  
* Input validation (account ID, role ARN)  
* CLI feasibility smoke test  
* Exit: connection pass/fail accurate per collector; revocation fails cleanly; no secrets leak; tenant isolation test passes

S2 — Collector framework \+ EC2 \+ EBS

* Collector interface \+ base class  
* resources/resource\_observations/sync\_jobs schema  
* Upsert idempotency, backoff/jitter, bounded concurrency, per-collector status  
* EC2 \+ EBS (volumes \+ snapshots)  
* Fixture tests  
* Exit: 2x sync produces identical state; partial failure leaves healthy intact

S3 — RDS, S3 metadata, LB collectors \+ sync endpoints

* 3 more collectors  
* POST /sync (idempotency key), GET /sync-status  
* Unsupported services endpoint/artifact  
* Exit: same idempotency rules; unsupported explicitly listed

S4 — Inventory API \+ resource detail \+ sync status UI \+ basic demo fixtures

* Paginated GET /accounts/{id}/resources  
* GET /resources/{id}  
* Sync-status banner  
* Basic synthetic demo fixtures (per tweak)  
* Exit: demo mode renders inventory without AWS creds

S5 — Billing ingestion

* Cost Explorer baseline (pluggable for CUR)  
* billing\_imports, cost\_records  
* Provenance: period, service, region, usage type, currency, cost basis  
* Late/correction idempotency  
* Unallocated spend tracking  
* Exit: totals reconcile; correction doesn't double count

S6 — Cost dashboard API \+ UI

* Server-side aggregation  
* Filters: date, account, region, service, tag  
* MoM when history allows  
* Unallocated callout  
* Performance p95 measurement  
* Uses S4 demo fixtures  
* Exit: p95 under 2s measured

S7 — Findings framework \+ metrics collector \+ 2 rules

* CloudWatch metrics (CPU, NetworkIn/Out; explicit memory-unavailable)  
* findings/finding\_evidence/finding\_status\_events schema  
* Rule harness (rule\_id, version, evidence window, thresholds, confidence, caveats)  
* Idle EC2 \+ Unattached EBS rules  
* Exit: fixture tests normal/edge/standby/missing-metric

S8 — Remaining 3 rules \+ review workflow

* Old snapshot, untagged, oversized compute  
* Review workflow: mark reviewed, dismiss with reason, assign owner, notes, reopen, status history  
* Endpoints: GET findings list, GET finding, POST review  
* Exit: no "waste confirmed" wording; dismissal doesn't mutate thresholds

S9 — Cost anomaly detection

* Day-of-week aware rolling baseline  
* Percentage \+ absolute thresholds  
* Service-level \+ account-level  
* Min data volume guard  
* Incomplete period suppression  
* Output: observed, expected range, deviation, period, completeness  
* Exit: incomplete periods suppressed cleanly

S10 — Pricing catalog

* pricing\_catalog with source/timestamp  
* AWS Price List API or versioned static  
* Region/resource class/billing period coverage  
* Exit: versioned, timestamped, traceable

S11 — What-if simulator

* scenarios \+ scenario\_assumptions  
* POST /scenarios, GET /scenarios/{id}  
* Instance family/size, scheduled stops, storage/retention, regional comparison  
* Current vs scenario, difference, assumptions  
* Exit: every output traces to pricing version; "estimate" not "savings"

S12 — AI explanation layer (optional)

* Summarize findings/anomalies/scenarios  
* No numbers invented, no threshold changes  
* Contract per PRD §9  
* Exit: determinism guard tests

S13 — Infrastructure graph

* Relationship collectors (EC2→EBS, LB→target group, RDS→subnet/SG, ECS→cluster/LB if enabled)  
* Focused neighborhood API  
* Every edge has source API \+ timestamp  
* Exit: no implied reachability; focused queries

S14 — Reports, alerts, exports, analytics

* Weekly summary, high-priority, anomaly, sync failure alerts  
* CSV/PDF exports  
* Opt-in email/Slack consent  
* usage\_events funnel  
* Exit: exports match filters; consent stored; events fire

S15 — Demo mode full \+ onboarding wizard

* Full synthetic demo workspace  
* Onboarding wizard (IAM policy copy-paste, role ARN, external ID, live permission checklist, disconnect)  
* Exit: demo works zero-creds; wizard complete

S16 — Beta hardening: performance, cost controls, observability

* Sync budgets, caching, retention policy, observability  
* Performance tuning (p95, pagination, aggregation)  
* Exit: measured targets met; observability in place

S17 — Beta validation \+ tuning

* Recruit 5-10 external AWS accounts  
* False-positive and "not enough evidence" tracking  
* Rule tuning (version bump)  
* Exit: 3 external users confirm useful investigation

S18 — DoD verification \+ Azure readiness

* DoD checklist (PRD §14)  
* Provider-neutral interface boundary  
* Final audits: zero mutation paths, tenant isolation, credential handling  
* Exit: all DoD items verified

S19 — Azure connector (deferred, only after Gate E)

* FR-13  
* Provider abstraction mapping  
* Exit: no forced equivalence

Wait, that's 20 (S0-S19). Good.

Actually the user's critique file mentions "20-sprint plan" and specific sprint numbers (S4, S6, S10, S14, S18 for gates). Let me make sure my gates line up:

* Gate A after S1 (data feasibility) — or they say S4  
* Hmm, they say gates after S4, S6, S10, S14, S18.

Let me align:

* Gate A after S3/S4 (inventory \+ feasibility)  
* Gate B after S6 (MVP visibility)  
* Gate C after S8 (findings trust)  
* Gate D after S13/S14 (intelligence)  
* Gate E after S17/S18 (beta)

But the critique file says S4, S6, S10, S14, S18. My numbering differs slightly. Let me not over-fixate on exact alignment — I'll set gates at logical points and note them.

Actually let me just present the 20 sprints cleanly with gates at meaningful points.

Now, formatting. This is a big document. I'll structure:

Part 0: Master boilerplate prompt (reused across every sprint)  
Part 1: Sprint 0–19 prompts (each copy-paste ready)  
Part 2: Gate checklist  
Part 3: Day-1 kickoff message

Each sprint prompt \= a fenced code block (or clear markdown section) with the standard structure. Actually, to keep it manageable and readable, I'll present each sprint as a section with clear headers rather than code blocks (code blocks for prompts are cleaner for copy-paste though).

Let me use code blocks for the prompts themselves so they're copy-pasteable. Each will include the standing rules reference rather than restating all 10 guardrails every time (that would bloat massively). Instead: a "MASTER\_PROMPT.md" that the user pastes at the start of the session, then a short per-sprint delta.

Actually — best format: one master prompt file the user keeps, and 20 short sprint briefs. The user combines them per session.

Let me write it that way:

* MASTER\_PROMPT.md — paste at start of every session  
* SPRINT\_N.md — paste after master prompt

I'll produce both compactly.

Let me draft the master prompt carefully — this carries the guardrails:

text

You are building CloudLeak, a read-only AWS cloud cost and infrastructure intelligence product.

STACK (locked): FastAPI (Python 3.11), PostgreSQL 15 (Supabase), Next.js 14 (App Router), Docker for local dev.

STANDING RULES (apply every sprint, no exceptions):  
1\. Read PRD sections named in the sprint before coding.  
2\. Never invent AWS APIs, IAM actions, pricing, or cost attribution. If unknown → add to DECISIONS.md under "Open" and STOP that sub-task. Do not guess.  
3\. Read-only only. No delete/stop/resize/IAM-mutation actions or permissions anywhere.  
4\. No long-lived access keys. Cross-account role \+ temporary STS creds only.  
5\. Every persistent record carries: workspace\_id, cloud\_account\_id, region, collected\_at, source.  
6\. Every collector is idempotent, retryable, reports own status.  
7\. Every endpoint: typed schema, workspace-authorised, request ID, paginated if list.  
8\. Secrets never in: browser storage, frontend logs, app logs, API responses after setup.  
9\. Every sprint updates: API\_SPEC.md, DATA\_MODEL.md, DECISIONS.md, fixtures/, tests/.  
10\. Exit criteria must be demonstrated with a passing test or command output. No "done" without evidence.  
11\. Never call estimated savings "realised savings." Wording is "review candidate" / "estimated" — never "waste confirmed" / "safe to delete."  
12\. If any deliverable depends on an unresolved decision in DECISIONS.md → stop and ask.

REPO LAYOUT:  
\- /backend (FastAPI app, collectors, rules, tests)  
\- /frontend (Next.js)  
\- /docs (PRD.md, API\_SPEC.md, DATA\_MODEL.md, DECISIONS.md, SECURITY.md)  
\- /fixtures (synthetic AWS responses, never real account data)  
\- /migrations (SQL)

AT END OF EVERY SPRINT, report:  
\- Files created/modified  
\- Acceptance evidence (test names \+ pass status, commands run \+ output)  
\- New DECISIONS.md entries

\- Open questions / blockers

Good. That's the master.

Now sprint briefs. Each follows their format: Scope & Objective, Deliverables, Constraints, Exit Criteria, PRD refs. Keep tight.

Let me write them.

S0:

text

SPRINT 0 — Foundation, Schema, Stack Lock, Open Decisions

PRD refs: §3, §6, §7, §13 (M0), §16.

Objective: Lock contracts so later sprints cannot drift.

Deliverables:  
\- DECISIONS.md resolving PRD §16 defaults:  
  \- Billing path: Cost Explorer API first (CUR/Data Export as future plug-in)  
  \- Inventory services: EC2, EBS (volumes \+ snapshots), RDS, S3 (metadata only), LB  
  \- CloudWatch metrics: CPUUtilization, NetworkIn, NetworkOut (memory explicitly unavailable unless agent present)  
  \- Connection: IAM Role ARN \+ server-generated random External ID  
  \- Free-tier limits \+ retention: configurable sync budget, cached metadata, bounded metric polling, raw vs aggregated retention split  
  \- Pricing: AWS Price List API, cached reference JSON per supported region/family  
\- SQL migrations for all 22 entities: users, workspaces, cloud\_accounts, cloud\_connections, provider\_permissions, resources, resource\_relationships, resource\_observations, metric\_samples, billing\_imports, cost\_records, pricing\_catalog, findings, finding\_evidence, finding\_status\_events, recommendations, scenarios, scenario\_assumptions, sync\_jobs, audit\_events, usage\_events (plus tenant\_id on every table)  
\- Tenant isolation query helper \+ unit test proving cross-tenant read fails  
\- Versioned read-only IAM policy JSON: 3 separate policies (inventory.json, billing.json, metrics.json) \+ automated test asserting 0 mutation actions (no Delete\*/Stop\*/Start\*/Modify\*/Put\*/Create\*/Attach\*/Detach\*)  
\- Threat model (SECURITY.md)  
\- Skeleton: API\_SPEC.md, DATA\_MODEL.md, README, docker-compose (Postgres \+ backend \+ frontend)  
\- Resource identity rule: (provider, account\_id, region, resource\_type, native\_id)

Constraints:  
\- No UI, no AWS calls in this sprint.  
\- Do not collapse the 3 IAM policies into 1\.

Exit:  
\- \`docker compose up\` starts all services  
\- \`pytest\` passes including tenant isolation test and IAM policy test

\- Typed shared interfaces exist in backend/types.py (or equivalent)

S1:

text

SPRINT 1 — AWS Read-Only Connection \+ Security Foundation

PRD refs: FR-01, FR-02, §4 (Release 0), §6 (Security).

Objective: Prove read-only cross-account access end-to-end before building features.

Deliverables:  
\- POST /api/cloud-accounts/aws/connect, POST /api/cloud-accounts/{id}/test, GET /api/cloud-accounts, DELETE /api/cloud-accounts/{id}  
\- Connection flow: workspace generates External ID → user provides Role ARN → backend assumes via STS → validates account identity \+ per-collector read permissions → returns identity, not secrets  
\- Connection metadata encrypted at rest (Fernet or KMS-equivalent; document choice)  
\- Secret redaction middleware: redact AKIA\*, ASIA\*, SecretAccessKey, SessionToken, Authorization headers, role session names from all logs  
\- Audit events: connection.created, connection.used, connection.revoked, connection.test\_failed  
\- Input validation: 12-digit AWS account ID regex; ARN format validation; external ID format  
\- Tenant isolation tests: two workspaces cannot see each other's connections  
\- Credential-handling tests: response after setup contains no secrets; frontend storage tests confirm no secrets stored  
\- CLI feasibility script: \`python \-m cloudleak.cli.probe \--role-arn ... \--external-id ...\` that assumes role, lists supported services, reports per-collector permission status, unsupported services, and confirms throttling backoff  
\- Fixtures for mocked STS \+ IAM responses

Constraints:  
\- Failed connection test must not create a "connected" account row.  
\- Revoking the role trust relationship must fail the next /test cleanly.  
\- Never accept root credentials. Never store access keys.

Exit:  
\- Connection test passes for a valid read-only role and fails with an actionable message when a permission is missing  
\- Revocation fails cleanly on next /test  
\- Secret redaction test: no secret patterns appear in logs after a connection attempt  
\- Tenant isolation test passes

\- CLI probe runs against mock and reports all required fields

Then S2-S19 in similar style. This is going to be long but that's what's asked.

Let me be efficient but complete. I'll write each sprint compactly.

Actually, I realize I should double check one thing: the user's critique file mentions specific numbers (20-sprint plan, gates at S4, S6, S10, S14, S18). It also says "pull tenant isolation \+ secret redaction into S1" and "pull basic synthetic demo fixtures into S4". So my numbering aligns with what they expect. Good.

Let me also add the gate checklist and the kickoff message at the end.

I need to be careful about length — this response will be very long but that's what the user wants ("final and best prompts"). Let me aim for completeness but tight prose.

One more consideration: should I mention that I'm applying the 3 tweaks explicitly? Yes, briefly at the top.

Let me write it.

# **CloudLeak — Final Sprint Prompt Pack**

Applies the 3 tweaks from your critique: stack locked in S0, tenant isolation \+ secret redaction moved into S1, synthetic demo fixtures moved into S4. 20 sprints (S0–S19), each copy-paste ready.

Use it as: paste MASTER\_PROMPT.md at the start of every agent session → paste one SPRINT\_N.md → agent executes → verify exit criteria → move on.

---

## **MASTER\_PROMPT.md (paste at the start of every session)**

text

You are building CloudLeak, a read-only AWS cloud cost and infrastructure intelligence product.

STACK (locked, do not change):  
\- Backend: FastAPI (Python 3.11), SQLAlchemy 2.x, Alembic migrations  
\- Database: PostgreSQL 15 via Supabase (RLS available); local Docker Postgres for dev  
\- Frontend: Next.js 14 (App Router), TypeScript  
\- Local orchestration: docker-compose (postgres \+ backend \+ frontend)  
\- Testing: pytest (backend), vitest (frontend), playwright optional

STANDING RULES (apply every sprint, no exceptions):  
1\. Read the PRD sections named in the sprint brief before writing code.  
2\. Never invent AWS APIs, IAM actions, pricing numbers, or cost attribution logic. If a fact is unknown, add an entry to docs/DECISIONS.md under "Open" and STOP that sub-task. Do not guess.  
3\. Read-only only. No delete/stop/resize/start/attach/detach/modify/IAM-mutation actions or permissions anywhere in code, policies, tests, or docs.  
4\. No long-lived access keys anywhere. Cross-account IAM role \+ temporary STS credentials only.  
5\. Every persistent record carries: workspace\_id, cloud\_account\_id, region, collected\_at, source.  
6\. Every collector is idempotent, retryable, and reports its own status. A failed collector never erases previously valid data.  
7\. Every endpoint: typed Pydantic schema, workspace-authorised, returns a request ID, paginated if it lists.  
8\. Secrets never appear in: browser storage, frontend logs, backend logs, or API responses after initial secure setup.  
9\. Every sprint updates: docs/API\_SPEC.md, docs/DATA\_MODEL.md, docs/DECISIONS.md, fixtures/, tests/. No exceptions.  
10\. Exit criteria must be demonstrated with a passing test, a command \+ its output, or a screenshot. "Done" without evidence is not done.  
11\. Wording rules: "review candidate" / "estimated" / "investigate" — never "waste confirmed", "safe to delete", "guaranteed savings", "realised savings". Only the user's measured bill change can be called realised savings.  
12\. If a deliverable depends on an unresolved entry in docs/DECISIONS.md, stop and ask. Do not silently choose.

REPO LAYOUT:  
/backend     FastAPI app, collectors, rules engine, tests  
/frontend    Next.js app  
/docs        PRD.md, API\_SPEC.md, DATA\_MODEL.md, DECISIONS.md, SECURITY.md  
/fixtures    Synthetic AWS responses only (never real account data)  
/migrations  Alembic revisions

AT THE END OF EVERY SPRINT, report in this exact order:  
1\. Files created / modified  
2\. Acceptance evidence (test names \+ pass/fail, commands \+ output)  
3\. New entries in docs/DECISIONS.md  
4\. New entries in docs/API\_SPEC.md and docs/DATA\_MODEL.md

5\. Open questions / blockers (do not hide them)

---

## **SPRINT\_0.md — Foundation, Schema, Stack Lock, Decisions**

text

SPRINT 0 — Foundation, Schema, Stack Lock, Open Decisions  
PRD refs: §3, §6, §7, §13 (Milestone 0), §16.

Objective: Lock every contract so later sprints cannot drift.

Deliverables:  
1\. docs/DECISIONS.md resolving PRD §16 with these defaults:  
   \- Billing path: AWS Cost Explorer API first; CUR / Data Export as a later plug-in behind a BillingSource interface  
   \- Initial inventory: EC2, EBS (volumes \+ snapshots), RDS, S3 (metadata only), Load Balancers (ALB/NLB/CLB). ECS deferred unless trivial.  
   \- CloudWatch metrics: CPUUtilization, NetworkIn, NetworkOut. Memory explicitly marked unavailable unless a CloudWatch agent metric is present.  
   \- Connection: IAM Role ARN \+ server-generated random External ID (16+ chars, uuid4-based)  
   \- Free-tier limits \+ retention: configurable sync budget per account, cached stable metadata, bounded metric polling window, separate raw vs aggregated retention policies  
   \- Pricing: AWS Price List API, cached reference JSON per supported region/instance family  
2\. Alembic migrations for all 22 entities with tenant\_id on every table:  
   users, workspaces, cloud\_accounts, cloud\_connections, provider\_permissions, resources,  
   resource\_relationships, resource\_observations, metric\_samples, billing\_imports, cost\_records,  
   pricing\_catalog, findings, finding\_evidence, finding\_status\_events, recommendations, scenarios,  
   scenario\_assumptions, sync\_jobs, audit\_events, usage\_events  
3\. Tenant isolation query helper (backend/db/tenant.py) \+ pytest test that a workspace A query cannot read workspace B rows  
4\. Versioned IAM policies in backend/policies/: inventory.json, billing.json, metrics.json  
   \+ pytest test asserting ZERO actions matching Delete\*, Stop\*, Start\*, Reboot\*, Modify\*, Put\*, Create\*, Attach\*, Detach\*, Terminate\*, Revoke\*, Authorize\*  
5\. docs/SECURITY.md threat model (STRIDE-lite): credential exposure, cross-tenant access, log leakage, replay, permission creep  
6\. Skeleton files: docs/API\_SPEC.md, docs/DATA\_MODEL.md, README.md, docker-compose.yml, .env.example  
7\. Resource identity rule documented: (provider, account\_id, region, resource\_type, native\_id)

Constraints:  
\- No UI in this sprint. No live AWS calls in this sprint.  
\- Do not merge the 3 IAM policies into 1\. Do not add any action to any policy without a written justification in SECURITY.md.

Exit criteria:  
\- \`docker compose up\` starts postgres \+ backend \+ frontend with no errors  
\- \`pytest\` passes, including tenant isolation test and IAM policy test

\- Typed interfaces exist for cloud\_account, resource, finding in backend/types.py

---

## **SPRINT\_1.md — AWS Read-Only Connection \+ Security Foundation**

text

SPRINT 1 — AWS Read-Only Connection \+ Security Foundation  
PRD refs: FR-01, FR-02, §4 (Release 0), §6 (Security).

Objective: Prove secure read-only cross-account access end-to-end and bake security tests in from day one.

Deliverables:  
1\. Endpoints:  
   \- POST /api/cloud-accounts/aws/connect (create workflow, returns external\_id, never returns secrets)  
   \- POST /api/cloud-accounts/{id}/test (assume role, validate identity \+ per-collector read perms)  
   \- GET  /api/cloud-accounts  
   \- DELETE /api/cloud-accounts/{id} (disconnect \+ revoke instructions)  
2\. Connection flow: workspace generates External ID → user supplies Role ARN → backend assumes via STS → validates account identity and per-collector permissions → persists connection with encrypted metadata (Fernet; key from env)  
3\. Secret redaction middleware (backend/middleware/redact.py): redacts AKIA\*, ASIA\*, SecretAccessKey, SessionToken, Authorization headers, X-Amz-Security-Token from ALL log records. Pytest proves it.  
4\. Credential-handling tests: after connect, response contains no secret; frontend test asserts no secret written to localStorage/sessionStorage  
5\. Tenant isolation tests: two workspaces cannot read each other's cloud\_accounts or connections  
6\. Audit events written to audit\_events: connection.created, connection.used, connection.test\_failed, connection.revoked  
7\. Input validation: 12-digit AWS account ID, ARN format regex, external\_id length/charset  
8\. CLI probe: \`python \-m cloudleak.cli.probe \--role-arn \<arn\> \--external-id \<id\>\` → prints assumed account ID, per-collector permission OK/MISSING, unsupported services list, and confirms exponential backoff on throttling (simulated)  
9\. Fixtures: mock STS AssumeRole (success, AccessDenied, expired), mock IAM GetRole

Constraints:  
\- Failed /test must NOT create a connected account row.  
\- Revoking the role trust relationship must fail the next /test with an actionable error.  
\- Never accept root credentials. Never store access keys. Never log role session credentials.  
\- Do not proceed to collectors in this sprint.

Exit criteria:  
\- /test passes for a valid read-only role against fixtures; fails cleanly on missing permission with the specific missing action named  
\- Revocation test: after delete \+ re-test, account is not connected  
\- Redaction test: after a full connect+test cycle, no secret pattern appears in captured logs  
\- Tenant isolation test passes

\- CLI probe prints all required fields from fixtures

---

## **SPRINT\_2.md — Collector framework \+ EC2 \+ EBS**

text

SPRINT 2 — Collector framework \+ EC2 \+ EBS collectors  
PRD refs: FR-03, §6 (Reliability), §6 (Cost controls).

Objective: Build the reusable collector framework and prove it with two collectors.

Deliverables:  
1\. Collector base class (backend/collectors/base.py):  
   \- interface: collect(account) \-\> list\[ResourceRecord\]  
   \- declares required\_permissions, supported\_regions, source\_api, idempotency\_key  
   \- emits per-collector status (ok / partial / failed \+ reason) to sync\_jobs  
2\. Schema activation: resources, resource\_observations, sync\_jobs (from S0 migrations, now used)  
3\. Upsert logic: deterministic upsert on (provider, account\_id, region, resource\_type, native\_id). Idempotent.  
4\. Deletion logic: a resource is marked missing only after N consecutive missed observations (default 3), never on a single transient API error. Configurable via env.  
5\. Sync runner (backend/collectors/runner.py): bounded concurrency (env SYNC\_MAX\_CONCURRENCY, default 4), exponential backoff \+ jitter on throttling, per-account API call budget (env SYNC\_API\_BUDGET), per-collector status written to sync\_jobs  
6\. EC2 collector: instances. Captures account\_id, region, ARN, instance\_id, type, name, tags, launch\_time, state, vpc\_id, subnet\_id, attached EBS volume IDs, collected\_at, source="ec2:DescribeInstances"  
7\. EBS collector: volumes \+ snapshots. Captures volume\_id/snapshot\_id, size, state, attachment, create\_time, tags, source="ec2:DescribeVolumes" / "ec2:DescribeSnapshots"  
8\. Fixture tests for each collector: happy path, empty response, throttling response, permission-denied response, transient error then success (must not mark deleted)

Constraints:  
\- A failed collector must never delete or overwrite previously valid inventory.  
\- Unsupported services must be listed explicitly; do not silently omit them from coverage.  
\- No UI in this sprint.

Exit criteria:  
\- Running sync twice against the same fixtures produces byte-identical DB state (no duplicate rows, no timestamp drift on stable fields)  
\- Partial failure test: 1 of 2 collectors fails → healthy collector's data intact, sync\_jobs shows exact error for the failed one  
\- Idempotency test passes; deletion-after-3-misses test passes

\- \`pytest backend/tests/collectors/\` green

---

## **SPRINT\_3.md — RDS, S3 metadata, Load Balancers \+ sync endpoints**

text

SPRINT 3 — RDS, S3 (metadata only), LB collectors \+ sync endpoints  
PRD refs: FR-03, API outline.

Objective: Complete MVP inventory coverage and expose sync controls.

Deliverables:  
1\. RDS collector: instances \+ clusters. source="rds:DescribeDBInstances" / "rds:DescribeDBClusters"  
2\. S3 collector: METADATA ONLY (bucket name, region, creation date, tags, versioning, public-access-block flags). NEVER list objects, NEVER read object contents. source="s3:ListAllMyBuckets" \+ "s3:GetBucketLocation" \+ "s3:GetBucketTagging"  
3\. Load Balancer collector: ALB/NLB/CLB. Captures arn, type, scheme, vpc, dns\_name, state, tags, source="elbv2:DescribeLoadBalancers" / "elb:DescribeLoadBalancers"  
4\. Endpoints:  
   \- POST /api/accounts/{id}/sync (idempotency key required; returns job\_id)  
   \- GET  /api/accounts/{id}/sync-status (per-collector status, last\_success\_at, error, partial\_coverage flag)  
   \- GET  /api/accounts/{id}/unsupported-services (explicit list, never silent)  
5\. Relationship stub rows for later graph sprint: write EC2→EBS edges when EC2 attaches EBS (from the same DescribeInstances response). Other edges deferred to S13.  
6\. Fixture tests for all 3 new collectors \+ the sync endpoints.

Constraints:  
\- S3 collector must be provably metadata-only (pytest asserts no object-content API is called and no object keys are read).  
\- Sync endpoint must not block on the job; it enqueues and returns job\_id.

Exit criteria:  
\- All 5 MVP services sync cleanly against fixtures  
\- Sync endpoint returns within 500ms (job is background)  
\- Unsupported-services endpoint returns an explicit list  
\- Two consecutive syncs produce identical state

\- \`pytest backend/tests/collectors/\` green

---

## **SPRINT\_4.md — Inventory API \+ resource detail \+ sync banner \+ basic demo fixtures**

text

SPRINT 4 — Inventory API, resource detail, sync banner, and basic synthetic demo fixtures  
PRD refs: FR-03, FR-06, API outline, §6 (Performance), Release 1 partial.

Objective: Make inventory visible end-to-end, and ship enough synthetic data to verify UI without touching AWS.

Deliverables:  
1\. GET /api/accounts/{id}/resources — paginated (cursor or offset), filterable by resource\_type, region, tag, state  
2\. GET /api/resources/{id} — identity, type, region, account, tags/ownership, state, related\_resource\_ids, available metrics summary, attributed/estimated cost placeholder with provenance fields (populated in later sprints), first\_observed, last\_observed  
3\. Frontend: inventory list page \+ resource detail page \+ sync-status banner (partial coverage, per-collector errors)  
4\. Basic synthetic demo fixtures in /fixtures/demo/:  
   \- 1 workspace, 1 connected account, 12 resources across EC2/EBS/RDS/S3/LB  
   \- Realistic tags (some missing owner/environment to set up S8 untagged rule)  
   \- 7 days of cost\_records (for S6 dashboard)  
   \- Basic metric\_samples (for S7 rules)  
   \- Fixture loader: \`python \-m cloudleak.cli.seed\_demo \--workspace demo\`  
5\. Demo mode toggle: workspace with \`is\_demo=true\` renders the same UI using fixture data, no AWS calls

Constraints:  
\- Demo fixtures live in /fixtures/demo/ only. Never seed into production workspace.  
\- Inventory endpoint must be paginated from day one (no full-table dumps).

Exit criteria:  
\- Inventory list renders 12 demo resources, paginated, filterable  
\- Resource detail renders all fields listed above  
\- Sync banner shows "partial coverage" when a fixture collector is marked failed  
\- Demo mode works with zero AWS credentials and zero network calls (assert in test)

\- Dashboard API p95 for the demo workspace measured and recorded in docs/PERF.md

---

## **SPRINT\_5.md — Billing ingestion**

text

SPRINT 5 — Billing ingestion (Cost Explorer baseline)  
PRD refs: FR-04, §9 (Cost estimation), §6 (Reliability).

Objective: Ingest billing data with full provenance and honest attribution gaps.

Deliverables:  
1\. BillingSource interface (backend/billing/base.py) so CUR/Data Export can plug in later without schema changes  
2\. CostExplorerSource implementation: pulls GetCostAndUsage by service/region/usage-type/linked-account; configurable period; backoff on throttling  
3\. Persist to billing\_imports (source, period, imported\_at, raw\_reference) and cost\_records (billing\_period, service, region, usage\_type, linked\_account, amount, currency, cost\_basis \[amortized\|unblended\|blended\], tags, source, imported\_at)  
4\. Late/correction handling: if a later import for the same period has different amounts, INSERT a new cost\_record row and supersede the old via \`superseded\_by\` column — never UPDATE in place, never double-count in aggregates (aggregates filter on superseded\_by IS NULL)  
5\. Unallocated spend tracking: cost\_records with no tags AND no linked\_account AND no usage\_type detail are flagged \`allocation\_quality='unattributed'\`; aggregates surface this as a separate "unallocated" line  
6\. GET /api/accounts/{id}/costs — server-side aggregation, filters: date\_from, date\_to, account, region, service, tag; returns total, by-service, by-region, daily series, unallocated amount, last\_successful\_billing\_sync  
7\. Fixture tests: happy path, late correction (idempotent), missing allocation data, currency consistency

Constraints:  
\- Never invent per-resource cost precision when allocation data is absent.  
\- Always return cost\_basis, billing\_period, last\_successful\_billing\_sync in the response.

Exit criteria:  
\- Reconciliation test: sum of /costs totals equals sum of fixture cost\_records for the same period  
\- Late-correction test: same period imported twice with a delta → aggregate unchanged, original row marked superseded, history preserved  
\- Unallocated-spend test: unallocated line appears in response and equals flagged rows

\- No double counting after 3 re-imports of same period

---

## **SPRINT\_6.md — Cost dashboard UI \+ API performance**

text

SPRINT 6 — Cost dashboard (API \+ UI) and performance validation  
PRD refs: FR-05, §6 (Performance).

Objective: Ship the Release 1 cost dashboard and prove the p95 target.

Deliverables:  
1\. Cost dashboard UI wired to GET /api/accounts/{id}/costs:  
   \- Total spend card, spend-by-service chart, spend-by-region chart, daily trend line  
   \- Month-over-month comparison (only when ≥60 days of history exist, otherwise "insufficient history" placeholder)  
   \- Unallocated spend callout with explanation text ("shared/service-level costs not attributable to a single resource")  
   \- Last successful billing sync timestamp  
   \- Filters: date range, account, region, service, tag  
2\. Server-side aggregation confirmed: no aggregation in the frontend; measure endpoint latency  
3\. docs/PERF.md: p95 latency recorded for demo workspace and for a 500-resource / 90-day fixture

Constraints:  
\- Do not move aggregation to the frontend to "make it faster".  
\- MoM comparison must show "insufficient history" instead of fabricating a number when data is thin.

Exit criteria:  
\- All dashboard widgets render from GET /costs (single request per filter change, verified in network tab)  
\- p95 latency for demo workspace measured \< 2s; recorded in docs/PERF.md  
\- MoM insufficient-history case renders the placeholder, not a number

\- Unallocated callout present when fixture has unattributed rows

---

## **SPRINT\_7.md — Findings framework \+ metrics collector \+ 2 rules**

text

SPRINT 7 — Findings framework, CloudWatch metrics collector, idle EC2 \+ unattached EBS rules  
PRD refs: FR-07, §9 (Detection pipeline).

Objective: Build the deterministic rule engine and prove it with two rules.

Deliverables:  
1\. CloudWatch metrics collector (backend/collectors/metrics.py):  
   \- Collects CPUUtilization, NetworkIn, NetworkOut for EC2; attachment state is already in inventory (no metric needed for EBS)  
   \- Memory: explicitly records \`memory\_available=false\` unless a CloudWatch agent metric namespace is present; the flag is stored on metric\_samples so rules can read it  
   \- Bounded polling window (env METRICS\_WINDOW\_DAYS, default 14); periodic, not continuous  
2\. Findings schema activation: findings, finding\_evidence, finding\_status\_events  
   \- finding: rule\_id, rule\_version, resource\_id, confidence\_category (low/medium/high), estimated\_monthly\_cost (nullable → "not available"), explanation, recommended\_investigation, caveats  
   \- finding\_evidence: separate rows with metric\_name, window, threshold, observed\_value, sample\_count, source  
   \- finding\_status\_events: initial insert \+ all review transitions  
3\. Rule harness (backend/rules/base.py): each rule declares rule\_id, version, observation\_window, thresholds (configurable), input metrics, caveats. Rules emit findings with full evidence.  
4\. Rule 1 — idle\_ec2: sustained low CPU (default p95 CPUUtilization \< 5% over window) AND low network; requires sustained evidence (not one sample); excludes resources tagged standby/do-not-touch; excludes missing-metric resources from positive classification (emits "not enough evidence" finding instead)  
5\. Rule 2 — unattached\_ebs: volume state='available' AND age \> threshold AND no recent snapshot implying intentional retention. Cost estimate populated only if pricing\_catalog has a matching entry (else "not available")  
6\. Fixture tests per rule: normal, edge, standby-tagged, missing-metric, throttled-metric

Constraints:  
\- No LLM in core detection.  
\- Wording is "review candidate" — never "waste confirmed" or "safe to delete".  
\- Rules never write findings with a cost number they can't trace to pricing\_catalog or a cost\_record.

Exit criteria:  
\- Both rules pass all fixture tests (normal, edge, standby, missing-metric)  
\- Every emitted finding has ≥1 finding\_evidence row and all required fields  
\- A missing-metric resource produces an "insufficient evidence" finding with the missing metric named

\- No cost number appears in a finding unless traceable to pricing\_catalog or cost\_records

---

## **SPRINT\_8.md — Remaining 3 rules \+ findings review workflow**

text

SPRINT 8 — Old snapshot, untagged, oversized compute rules \+ findings review workflow  
PRD refs: FR-07, FR-11.

Objective: Complete the 5-rule MVP set and ship the human review workflow.

Deliverables:  
1\. Rule 3 — old\_snapshot: age \> threshold, associated volume if known, retention context (recent snapshot activity, lifecycle policy presence). NEVER recommends blind deletion.  
2\. Rule 4 — untagged\_resource: missing owner / environment / cost\_center tags. Classified as "ownership hygiene" — never a savings claim.  
3\. Rule 5 — oversized\_compute: compares CPU/network/memory where memory exists; if memory\_available=false, the finding says so and suggests investigation only (no family recommendation). Family suggestions only when a valid mapping exists in pricing\_catalog.  
4\. Endpoints:  
   \- GET  /api/accounts/{id}/findings (filterable by rule\_id, status, confidence)  
   \- GET  /api/findings/{id} (full evidence \+ review history)  
   \- POST /api/findings/{id}/review (action: review \| dismiss \| assign \| note \| reopen)  
5\. Review workflow: mark reviewed, dismiss with reason enum (intentional\_standby \| compliance \| scheduled\_workload \| inaccurate\_cost \| false\_positive \| other), assign owner, add note, reopen. All transitions append to finding\_status\_events. Dismissal feedback is stored but does NOT mutate rule thresholds in this sprint.  
6\. Frontend: findings list \+ finding detail with full evidence window, caveats, and review controls

Constraints:  
\- Dismissal feedback must not silently change rule behaviour (assert in test).  
\- Every finding displays its evidence window and caveats, not just the summary.

Exit criteria:  
\- All 5 rules have fixture tests covering normal/edge/standby/missing-metric  
\- Review workflow test: review → dismiss → reopen produces a 3-row status history, no threshold change  
\- Finding detail UI renders evidence window \+ caveats visibly

\- Grep of finding explanation strings confirms zero occurrences of "waste confirmed", "safe to delete", "guaranteed"

---

## **SPRINT\_9.md — Cost anomaly detection**

text

SPRINT 9 — Cost anomaly detection (statistical, explainable)  
PRD refs: FR-08, §9.

Objective: Add explainable, deterministic cost anomalies.

Deliverables:  
1\. Anomaly engine (backend/anomaly/):  
   \- Day-of-week aware rolling baseline (7-day and 28-day windows) when ≥28 days of history exist; otherwise emits "insufficient history" (no anomaly)  
   \- Percentage threshold (default 25%) AND absolute-spend threshold (default \$10) — both must trigger  
   \- Service-level and account-level anomalies  
   \- Minimum data-volume guard (skip services with \< \$X spend in baseline window)  
   \- Incomplete billing period suppression (do not flag the current, still-accruing period)  
2\. Anomaly output record: observed\_amount, expected\_range\_low, expected\_range\_high, deviation\_pct, period\_start, period\_end, service, region, data\_completeness (complete \| partial \| insufficient\_history)  
3\. Stored as findings with rule\_id='cost\_anomaly\_v1' and evidence rows per baseline window  
4\. Frontend: anomaly badge on cost dashboard \+ anomaly list view

Constraints:  
\- No ML. No Isolation Forest, no Prophet, no ARIMA. Statistical baseline only.  
\- Incomplete billing periods must be suppressed with an explicit "data completeness" marker.

Exit criteria:  
\- Fixture test: synthetic 28-day series with one injected 40% spike produces exactly 1 anomaly  
\- Incomplete-period test: current accruing period is never flagged  
\- Insufficient-history test: \< 28 days → no anomaly, "insufficient\_history" marker emitted  
\- Threshold config is env-driven; changing thresholds changes output (test)

Note: S9 will ask if it can add "an AI explanation". Answer: no. AI is S12.

---

## **SPRINT\_10.md — Pricing catalog**

text

SPRINT 10 — Pricing catalog ingestion  
PRD refs: FR-10 (input), §9 (Cost estimation).

Objective: Establish a versioned, timestamped, traceable pricing source.

Deliverables:  
1\. pricing\_catalog table populated with rows: sku, provider, region, resource\_class (instance family/size, EBS type, snapshot), billing\_period (hourly/monthly), unit\_price, currency, effective\_date, source, source\_timestamp, version  
2\. Ingestion (backend/pricing/): AWS Price List API fetcher for supported regions and families; cached JSON in /fixtures/pricing/ for offline tests  
3\. Versioning rule: every ingestion creates a new \`version\`; queries return the version used  
4\. Query helper: get\_price(sku, region, timestamp) \-\> (price, version, source\_timestamp) or None  
5\. Fixture tests: price lookup hit, miss, currency mismatch, stale version

Constraints:  
\- No hardcoded prices in code or tests. All prices come from pricing\_catalog or fixture JSON.  
\- Every price row carries source \+ source\_timestamp \+ version.

Exit criteria:  
\- Query helper returns version \+ source\_timestamp on every hit  
\- Miss returns None; callers must handle None with "not available" wording (test)

\- Fixture test proves no price is hardcoded in backend code (grep for numeric price patterns)

---

## **SPRINT\_11.md — What-if simulator**

text

SPRINT 11 — What-if simulator (API \+ UI)  
PRD refs: FR-10, §9.

Objective: Let users model scenarios with fully visible assumptions.

Deliverables:  
1\. Schema activation: scenarios, scenario\_assumptions  
2\. Endpoints:  
   \- POST /api/scenarios (input: resource\_id, current\_config, proposed\_config, operating\_hours, pricing\_region)  
   \- GET  /api/scenarios/{id}  
3\. Scenario types:  
   \- instance\_family\_change (requires valid pricing\_catalog mapping)  
   \- scheduled\_stop (non-prod; operating\_hours visible)  
   \- storage\_capacity\_change (EBS/snapshot)  
   \- retention\_change (snapshot retention days)  
   \- regional\_price\_comparison (where supported)  
4\. Output object: current\_cost\_estimate, scenario\_cost\_estimate, estimated\_difference, assumptions {operating\_hours, pricing\_version, pricing\_source\_timestamp, excluded\_costs: \[data\_transfer, ancillary\]}, limitations  
5\. Frontend: scenario builder \+ scenario result view showing assumptions panel prominently

Constraints:  
\- Never label a scenario estimate "savings" or "guaranteed". Wording: "estimated difference".  
\- Assumptions panel must be visible in the UI without scrolling on the result page.  
\- Excluded costs (data transfer, ancillary) must be listed explicitly; never default to 0 without disclosure.

Exit criteria:  
\- Every scenario output traces to a stored pricing\_catalog version and an explicit assumptions row  
\- Fixture test: scenario with missing pricing entry returns "not available" instead of guessing  
\- UI test: assumptions panel present on all scenario result views

\- Grep confirms zero occurrences of "guaranteed savings" or "savings of" in scenario output

---

## **SPRINT\_12.md — AI explanation layer (optional, clearly scoped)**

text

SPRINT 12 — AI explanation layer (optional)  
PRD refs: §9 (AI role).

Objective: Plain-language summaries of deterministic findings/anomalies/scenarios. Optional — ship only if S0–S11 are stable.

Deliverables:  
1\. Explainer module (backend/ai/explain.py): accepts structured finding/anomaly/scenario JSON, returns a plain-language paragraph  
2\. Hard contract enforced by tests:  
   \- Number in output MUST appear in input JSON (no invented numbers)  
   \- No threshold mentions in output  
   \- No "safe to delete", "waste confirmed", "guaranteed" wording  
   \- No infrastructure action verbs (delete, stop, terminate, resize)  
3\. Feature flag AI\_EXPLANATION\_ENABLED (default false); when off, no AI call is made  
4\. Frontend: optional "explain" button on finding/anomaly/scenario detail  
5\. Prompt \+ response logged to audit\_events (redacted)

Constraints:  
\- AI NEVER runs in core detection. Rules and anomalies are deterministic.  
\- If AI\_EXPLANATION\_ENABLED=false, the system is fully functional without any LLM call.  
\- Prompt must instruct the model to refuse to invent numbers.

Exit criteria:  
\- Test: output of explain() contains no number absent from input JSON (regex \+ numeric diff test)  
\- Test: with flag off, zero LLM calls in an end-to-end flow  
\- Test: forbidden words list not present in output

\- Manual review: 5 sample explanations are accurate summaries, not extrapolations

---

## **SPRINT\_13.md — Infrastructure relationship graph**

text

SPRINT 13 — Infrastructure relationship graph  
PRD refs: FR-09.

Objective: Add focused-neighborhood topology with edge provenance.

Deliverables:  
1\. Relationship collectors (extend existing collectors, do not add a new sync path):  
   \- EC2 → EBS volume (already collected S3; formalize as resource\_relationships rows)  
   \- LB → target group  
   \- RDS → subnet, RDS → security group  
   \- ECS → cluster / LB (only if ECS collector exists; otherwise skip and document)  
2\. Every edge row: source\_resource\_id, target\_resource\_id, edge\_type, source\_api, collected\_at  
3\. GET /api/resources/{id}/graph?depth=2 — focused neighborhood, capped node count (env GRAPH\_MAX\_NODES, default 200\)  
4\. Frontend: graph view for a resource showing neighborhood with edge tooltips (source\_api \+ collected\_at)

Constraints:  
\- Graph queries return focused neighborhoods, NEVER full-account topology dumps.  
\- Edges must not imply network reachability or runtime dependency unless the API evidence supports it. Label every edge with its evidence source.

Exit criteria:  
\- Fixture test: EC2 with 2 attached EBS shows 2 edges with source\_api="ec2:DescribeInstances"  
\- Depth cap test: \>200 nodes returns capped result with a "truncated" marker  
\- No edge exists without source\_api \+ collected\_at

\- UI tooltip shows provenance for every edge

---

## **SPRINT\_14.md — Reports, alerts, exports, analytics**

text

SPRINT 14 — Reports, alerts, exports, and product analytics  
PRD refs: FR-12, §10.

Objective: Add reporting, opt-in alerts, exports, and the analytics funnel.

Deliverables:  
1\. Reports:  
   \- Weekly summary (new findings, cost delta, anomalies, sync health)  
   \- New high-priority findings notification  
   \- Cost anomaly notification  
   \- Sync failure alert  
2\. Exports: CSV \+ PDF for findings list and cost dashboard; exports match the current filter state  
3\. Alert preferences: opt-in only. Email/Slack only after explicit configuration \+ consent stored in workspace settings. No default-on alerts.  
4\. usage\_events tracking (per §10 funnel):  
   account\_connected, connection\_test\_pass, connection\_test\_fail, inventory\_sync\_completed,  
   billing\_import\_completed, finding\_generated, finding\_opened, finding\_reviewed, finding\_dismissed,  
   scenario\_created, report\_exported, user\_returned (session heuristic)  
5\. Frontend: settings page for alert preferences; export buttons on findings \+ cost dashboard

Constraints:  
\- No alert fires without explicit opt-in (test asserts opt-in default is false).  
\- Exports must match the dashboard's current filter state (test).

Exit criteria:  
\- Each usage\_event fires on the corresponding action (integration test)  
\- Export CSV for a filtered findings list matches the UI list exactly  
\- Opt-in test: with consent=false, zero emails/Slack calls made

\- Alert preference stored \+ retrieved per workspace

---

## **SPRINT\_15.md — Full demo mode \+ onboarding wizard**

text

SPRINT 15 — Full demo mode and onboarding wizard  
PRD refs: FR-01 (demo mode), §14 (DoD).

Objective: Make the product explorable without AWS and make onboarding frictionless.

Deliverables:  
1\. Full synthetic demo workspace (extends S4 fixtures):  
   \- 1 workspace, 2 cloud accounts (one "prod" one "dev"), 40+ resources, 30 days of cost\_records, 14 days of metrics  
   \- Pre-seeded findings across all 5 rules (including one "insufficient evidence" finding)  
   \- Pre-seeded 2 scenarios (one showing "not available" cost)  
   \- Pre-seeded 1 cost anomaly  
   \- Loadable via \`python \-m cloudleak.cli.seed\_demo \--workspace demo \--full\`  
2\. Onboarding wizard (frontend):  
   \- Step 1: copy-paste IAM policies (3 tabs: inventory, billing, metrics) with the exact JSON from S0  
   \- Step 2: enter Role ARN \+ External ID (external ID pre-filled from the workspace)  
   \- Step 3: live permission checklist (calls /test, shows per-collector OK/MISSING)  
   \- Step 4: disconnect instructions with trust-relationship removal guide  
3\. Demo mode entry: "Explore demo" button on landing page; no AWS creds needed

Constraints:  
\- Demo workspace is flagged is\_demo=true and cannot be connected to a real AWS account (test).  
\- Onboarding wizard never displays secrets after step 2\.

Exit criteria:  
\- Demo workspace loads fully with zero AWS network calls (test)  
\- Onboarding wizard completes against fixtures and shows per-collector permission status

\- Disconnect page displays revocation steps and confirms removal

---

## **SPRINT\_16.md — Beta hardening: performance, cost controls, observability**

text

SPRINT 16 — Beta hardening: performance, cost controls, observability  
PRD refs: §6 (Performance, Cost controls, Reliability).

Objective: Tune the system for real accounts and add observability.

Deliverables:  
1\. Performance:  
   \- p95 \< 2s verified on 500-resource and 2000-resource fixture accounts; record in docs/PERF.md  
   \- Inventory pagination cursor-based; cost aggregation uses indexed queries; graph focused queries capped  
   \- Background sync never blocks user requests (test: request during sync returns \< 500ms)  
2\. Cost controls:  
   \- Sync frequency configurable per account (env \+ per-account setting)  
   \- Per-account API call budget enforced; over-budget collector pauses with status  
   \- Stable resource metadata cached (e.g., S3 bucket region) with TTL  
   \- Metric polling bounded window; raw vs aggregated retention policies implemented and documented  
3\. Observability:  
   \- Structured logs with request ID propagation  
   \- Sync job metrics: duration, API calls, error count per collector  
   \- docs/RUNBOOK.md: what to check when a collector fails, when sync budget is hit, when billing is stale

Constraints:  
\- Do not raise the p95 target to pass; fix the query or index.  
\- Retention policy must be implemented, not just documented.

Exit criteria:  
\- p95 measurements documented for 3 fixture sizes  
\- Over-budget test: collector pauses and reports "budget\_exceeded"  
\- Retention job runs and deletes rows older than policy (test)

\- Runbook covers the 3 failure modes listed above

---

## **SPRINT\_17.md — Beta validation and rule tuning**

text

SPRINT 17 — Beta validation and deterministic rule tuning  
PRD refs: §10 (Analytics and success), §14 (DoD), §13 (M6).

Objective: Validate with real external AWS accounts and tune rules explicitly.

Deliverables:  
1\. Onboarding script for external users (docs/BETA\_ONBOARDING.md): setup steps, what to expect, how to report issues  
2\. Recruit 5–10 external AWS accounts; collect:  
   \- Onboarding friction notes (where they got stuck)  
   \- False-positive rate per rule (dismissed as false\_positive / total findings)  
   \- "Not enough evidence" rate per rule  
3\. Rule tuning: adjust thresholds only where data justifies it; every change bumps rule\_version and is recorded in DECISIONS.md with the reason  
4\. Track north-star candidate (weekly reviewed findings per connected account) and the quality guardrail (false-positive feedback rate)  
5\. docs/BETA\_REPORT.md: results, tuning decisions, remaining limitations

Constraints:  
\- No savings claims in any beta communication until a user confirms a real change and a measured bill impact.  
\- Rule tuning must be explicit (version bump \+ reason); never silent.

Exit criteria:  
\- ≥5 external accounts connected  
\- ≥3 users confirm a finding led to a useful investigation or decision  
\- False-positive and insufficient-evidence rates recorded per rule

\- Any tuned rule has a version bump \+ rationale in DECISIONS.md

---

## **SPRINT\_18.md — DoD verification \+ Azure readiness boundary**

text

SPRINT 18 — DoD verification and Azure-readiness interface boundary  
PRD refs: §14 (DoD), §4 (Release 4 prep).

Objective: Verify every Definition of Done item and define the provider-neutral boundary so Azure can plug in later without schema rewrites.

Deliverables:  
1\. docs/DOD\_CHECKLIST.md with each §14 item checked off and evidence linked (test name, command, screenshot)  
2\. Final audits, each as a runnable test:  
   \- zero\_mutation\_paths: grep \+ policy test confirming no mutation action anywhere  
   \- tenant\_isolation: cross-tenant read denied on every list/detail endpoint  
   \- credential\_handling: no secret in any response body or log after full lifecycle  
3\. Provider-neutral interface boundary (docs/PROVIDER\_ABSTRACTION.md \+ backend/providers/base.py):  
   \- interface: ProviderCollector, ProviderBillingSource, ProviderPricingSource, ProviderResourceMapper  
   \- note what is AWS-shaped today (resource native\_id format, ARN, region enums) and what the interface abstracts  
   \- explicit rule: provider-specific fields are preserved in \`native\_payload\`; no forced equivalence for incompatible concepts  
4\. No Azure code in this sprint. Boundary only.

Constraints:  
\- Do not start FR-13 implementation. Do not add Azure SDK. Boundary \+ docs only.  
\- Every DoD item must be verifiably checked, not assumed.

Exit criteria:  
\- All 3 final audit tests pass  
\- Every §14 DoD item has evidence linked

\- PROVIDER\_ABSTRACTION.md lists concrete mapping for at least: EC2→VM, EBS→Managed Disk, RDS→Azure SQL/Database for PostgreSQL, S3→Blob Storage, LB→Application Gateway/Load Balancer, with the "do not force equivalence" caveats

---

## **SPRINT\_19.md — Azure connector (deferred; start only after Gate E)**

text

SPRINT 19 — Azure connector (FR-13)  
PRD refs: FR-13, §4 (Release 4).

Gate: Do NOT start until Gate E passes (S17 exit criteria met: ≥3 external users confirmed useful investigation, no mutation paths, tenant isolation and credential handling audited).

Objective: Add Azure as a second provider without breaking the AWS model.

Deliverables:  
1\. Azure connection flow: service principal \+ read-only RBAC role assignment (Reader, Cost Management Reader); equivalent to S1 but for Azure  
2\. Azure collectors implementing ProviderCollector interface: VM, Managed Disk, snapshots, Azure SQL/Database for PostgreSQL, Blob Storage (metadata only), Load Balancer/Application Gateway  
3\. Azure billing source implementing ProviderBillingSource (Cost Management API)  
4\. Azure pricing source implementing ProviderPricingSource (Azure Retail Prices API)  
5\. Resource mapper implementing ProviderResourceMapper; native payload preserved; no forced equivalence  
6\. Frontend: provider selector on onboarding; provider badge on resources; provider filter on inventory and cost dashboard

Constraints:  
\- Read-only RBAC only. No Contributor, no Owner.  
\- Never force AWS-shaped fields onto Azure resources; preserve native\_payload.  
\- All S1 security foundations (secret redaction, encryption, audit, tenant isolation) apply to Azure identically.

Exit criteria:  
\- Azure connector passes all S1-equivalent security tests  
\- One Azure account synced end-to-end against fixtures  
\- Provider filter works on inventory and cost dashboard

\- No AWS-specific assumptions leak into the shared provider interface (test: run a shared contract test against both providers)

---

## **Release gates**

Add these checkpoints. Do not advance past a gate until its checklist is verified.

| Gate | After sprint | Checklist |
| :---- | :---- | :---- |
| A — Data feasibility | S4 | Read-only access proven; all 5 collectors sync against fixtures; inventory record has account/region/timestamp/source; unsupported services explicit; tenant isolation \+ redaction tests pass |
| B — MVP visibility | S6 | Demo mode renders inventory \+ cost dashboard with zero creds; p95 \< 2s recorded; unallocated spend visible; billing reconciliation test passes |
| C — Findings trust | S8 | 5 rules pass fixture tests; every finding has evidence \+ caveats; review workflow works; zero "waste confirmed" wording |
| D — Intelligence | S13 | Anomalies suppress on incomplete periods; scenarios trace to pricing version; graph edges have provenance; no "guaranteed savings" wording |
| E — Beta | S17 | ≥5 external accounts; ≥3 confirmed useful investigations; false-positive rate recorded; DoD checklist ready for S18 |

---

## **Day-1 kickoff message (paste into a fresh agent session)**

text

Paste MASTER\_PROMPT.md, then paste SPRINT\_0.md.

Before you write a single line of code:  
1\. Confirm you have read PRD §3, §6, §7, §13, §16 and that the standing rules are clear.  
2\. List the 7 open decisions from PRD §16 and state the defaults you will lock.  
3\. Confirm the locked stack: FastAPI \+ SQLAlchemy \+ Alembic \+ PostgreSQL (Supabase) \+ Next.js 14 \+ docker-compose.  
4\. Confirm you will not create UI, make live AWS calls, or merge the 3 IAM policies in this sprint.  
5\. Then proceed with Sprint 0 deliverables.

If anything in the PRD conflicts with a standing rule, stop and ask before proceeding.

---

## **Practical notes**

1. One sprint per session, one session per sprint. Do not let the agent "continue" into the next sprint without you explicitly pasting the next brief.  
2. Verify exit criteria yourself before advancing. If the agent reports "done", check the acceptance evidence line-by-line. No evidence → not done.  
3. Keep DECISIONS.md open beside you. Every new "open" entry is a signal to stop and decide before the next sprint.  
4. If an agent starts drifting (adding a UI early, hardcoding prices, skipping fixtures), paste the relevant standing rule back into the session and ask it to re-read.  
5. S9 is the trap. The agent will want to add ML or an AI explanation "while we're here". Rule 12 says stop. AI is S12 only.  
6. S12 is optional. If you are time-constrained, skip it. The product is fully functional without an LLM — that is a stated PRD principle.  
7. S17 → S18 is the only place you may claim "real" savings, and only after a user confirms a measured bill change. Everything before is "estimated".

