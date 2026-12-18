# CloudLeak

**Read-only AWS (and Azure-ready) cloud cost and infrastructure intelligence platform.**

CloudLeak brings together cloud resource inventory, billing attribution, utilization telemetry, deterministic waste-review candidates, statistical cost anomalies, focused relationship graphs, and transparent what-if simulations—without mutating customer infrastructure or storing long-lived cloud keys.

---

## Core Guarantees

1. **Read-only by design:** Zero delete, stop, start, resize, modify, or IAM-mutation permissions or SDK calls.
2. **Short-lived credentials & strict redaction:** AWS cross-account IAM Role + server-generated External ID + temporary STS `AssumeRole` credentials (and Azure `Reader` / `Cost Management Reader` Service Principal); secrets are encrypted at rest with Fernet and scrubbed from logs and responses.
3. **Deterministic core:** Waste-review candidates and cost anomalies are driven by deterministic rules and statistical day-of-week baselines—never an LLM. Optional plain-language summaries (`AI_EXPLANATION_ENABLED=false` by default) are strictly contract-checked against invented numbers and forbidden verbs.
4. **Honest attribution & wording:** Outputs use *"review candidate"* and *"estimated difference"*—never *"waste confirmed"*, *"safe to delete"*, or *"guaranteed savings"*. Unallocated spend, missing memory metrics (`memory_available=false`), and incomplete billing periods are surfaced explicitly.
5. **Strict tenant isolation:** Every database table and query path enforces `tenant_id` (and `workspace_id`).

---

## Locked Tech Stack

- **Backend:** FastAPI (Python 3.11), SQLAlchemy 2.x, Alembic, Pydantic v2
- **Database:** PostgreSQL 15 (Supabase-compatible, RLS-ready); SQLite supported for fast local/CI test execution
- **Frontend:** Next.js 14 (App Router), TypeScript, Vitest + React Testing Library
- **Orchestration:** `docker-compose.yml` (`postgres`, `backend`, `frontend`)

---

## Repository Layout

| Path | Purpose |
|---|---|
| `backend/cloudleak/` | FastAPI app, API routes, AWS/Azure collectors, billing, rules, anomaly engine, pricing catalog, simulator, reports, retention, AI explainer |
| `backend/policies/` | Three separated, versioned read-only AWS IAM policies (`inventory.json`, `billing.json`, `metrics.json`) |
| `backend/tests/` | Sprint-by-sprint verification & security audit suite (`test_sprint0_foundation.py` .. `test_sprint19_azure_provider.py`) |
| `frontend/src/` | Next.js 14 UI (Inventory, Resource Detail + Graph, Cost Dashboard + Anomalies, Findings Review, What-If Simulator, Onboarding Wizard, Settings) |
| `migrations/` | Alembic schema migrations (`0001_initial_schema.py` covering all 22 tables) |
| `fixtures/` | Synthetic AWS, Azure, Demo, and Pricing reference JSON fixtures (never real account data) |
| `docs/` | `PRD.md`, `DECISIONS.md`, `SECURITY.md`, `API_SPEC.md`, `DATA_MODEL.md`, `PERF.md`, `RUNBOOK.md`, `PROVIDER_ABSTRACTION.md`, `BETA_ONBOARDING.md`, `BETA_REPORT.md`, `DOD_CHECKLIST.md` |

---

## Quick Start

### 1. Run with Docker Compose
```bash
cp .env.example .env
docker compose up --build
```
- Backend API: `http://localhost:8000` (`/health`, `/docs`)
- Frontend UI: `http://localhost:3000`

### 2. Run Locally Without Docker (Demo Mode)
**Backend:**
```powershell
backend/.venv/Scripts/python -m pip install -r backend/requirements.txt
$env:PYTHONPATH = "backend"
# Optional: seed full 40+ resource synthetic demo workspace
backend/.venv/Scripts/python -m cloudleak.cli.seed_demo --workspace demo --full
backend/.venv/Scripts/python -m uvicorn cloudleak.main:app --reload --port 8000
```

**Frontend:**
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000` to explore the **Demo Workspace** with zero AWS credentials.

---

## Deployment (Render + Vercel + Supabase)

CloudLeak separates the **Next.js frontend** (Vercel) from the **FastAPI Docker backend** (Render) and **PostgreSQL 15** (Supabase):

1. **Database (Supabase):** Create a Postgres 15 database and copy the direct connection URI (`postgresql+psycopg://postgres:<password>@db.<project>.supabase.co:5432/postgres?sslmode=require`).
2. **Generate a fresh Fernet key** (do not reuse `.env.example` in production):
   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
3. **Backend (Render via [`render.yaml`](render.yaml)):**
   - Connect `asg-7/CloudLeak` using Docker runtime (`dockerfilePath: ./backend/Dockerfile`, repo-root build context, health check `/health`).
   - On startup, `backend/Dockerfile` automatically runs `alembic -c migrations/alembic.ini upgrade head`, seeds the synthetic `--full` demo workspace, and starts `uvicorn` on `$PORT`.
   - Set env vars: `DATABASE_URL`, `CLOUDLEAK_FERNET_KEY`, `AI_EXPLANATION_ENABLED=false`, and `FRONTEND_ORIGINS` (updated in Step 5).
4. **Frontend (Vercel):**
   - Import `asg-7/CloudLeak` with **Root Directory** = `frontend`, **Framework** = `Next.js`.
   - Set `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com` and deploy.
5. **Close the CORS loop:** Set `FRONTEND_ORIGINS=https://<your-app>.vercel.app` on Render and redeploy.

> **Caveats for public demo hosting:** Render free instances spin down after ~15 minutes of inactivity and Supabase free databases pause after 1 week of inactivity. Additionally, the MVP uses workspace header context (`X-Tenant-Id` / `X-Workspace-Id`) without user login—keep public deployments scoped to the synthetic demo workspace until authentication is added before connecting real cloud accounts.

### 3. CLI Read-Only AWS Role Probe
```powershell
$env:PYTHONPATH = "backend"
backend/.venv/Scripts/python -m cloudleak.cli.probe `
  --role-arn arn:aws:iam::123456789012:role/CloudLeakReadOnlyRole `
  --external-id cl-ext-1234567890abcdef `
  --fixture-file fixtures/aws/sts_scenarios.json `
  --scenario success
```
*(Omit `--fixture-file` to probe a real AWS cross-account role via STS.)*

---

## Running Verification Suites

### Backend (`pytest`)
```powershell
backend/.venv/Scripts/python -m pytest -v
```
Covers all 20 sprints (`S-0` to `S-19`): schema migrations, IAM policy zero-mutation audit, tenant isolation across all endpoints, credential/log redaction, collector idempotency & 3-miss deletion, S3 metadata-only guarantee, billing append-and-supersede reconciliation, 5 detection rules + review workflow, statistical anomaly detection, pricing catalog, what-if simulator, AI determinism guard, focused neighborhood graph, filtered CSV/PDF exports, opt-in alerts, retention policy, beta metrics, and Azure cross-provider contract parity.

### Frontend (`vitest` & TypeScript)
```powershell
cd frontend
npx tsc --noEmit
npm test
```

---

## Documentation Index

- **Changelog:** [CHANGELOG.md](CHANGELOG.md)
- **Product Requirements:** [docs/PRD.md](docs/PRD.md)
- **Locked Decisions:** [docs/DECISIONS.md](docs/DECISIONS.md)
- **Security & Threat Model:** [docs/SECURITY.md](docs/SECURITY.md)
- **API Specification:** [docs/API_SPEC.md](docs/API_SPEC.md)
- **Data Model (22 Tables):** [docs/DATA_MODEL.md](docs/DATA_MODEL.md)
- **Performance Benchmarks:** [docs/PERF.md](docs/PERF.md)
- **Operational Runbook:** [docs/RUNBOOK.md](docs/RUNBOOK.md)
- **Provider Abstraction:** [docs/PROVIDER_ABSTRACTION.md](docs/PROVIDER_ABSTRACTION.md)
- **Beta Onboarding & Status:** [docs/BETA_ONBOARDING.md](docs/BETA_ONBOARDING.md), [docs/BETA_REPORT.md](docs/BETA_REPORT.md)
- **Definition of Done:** [docs/DOD_CHECKLIST.md](docs/DOD_CHECKLIST.md)
