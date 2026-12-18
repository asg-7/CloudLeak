# CloudLeak

Read-only AWS (and Azure-ready) cloud cost and infrastructure intelligence platform.

CloudLeak helps engineering teams understand what is running in their cloud accounts, what it costs, which resources deserve investigation, and how proposed changes compare—without mutating infrastructure or storing long-lived credentials.

## Stack (Locked)
- **Backend:** FastAPI (Python 3.11), SQLAlchemy 2.x, Alembic
- **Database:** PostgreSQL 15 (Supabase-compatible, RLS-ready)
- **Frontend:** Next.js 14 (App Router), TypeScript
- **Orchestration:** `docker-compose.yml`

## Repository Layout
- `/backend` — FastAPI application, collectors, billing, rules, anomaly engine, pricing, simulator, tests
- `/frontend` — Next.js 14 dashboard, onboarding wizard, demo explorer
- `/docs` — PRD, `API_SPEC.md`, `DATA_MODEL.md`, `DECISIONS.md`, `SECURITY.md`, `PERF.md`, `RUNBOOK.md`, `DOD_CHECKLIST.md`
- `/fixtures` — Synthetic AWS/Azure/demo/pricing fixtures (never real customer data)
- `/migrations` — Alembic database migrations

## Quick Start (Docker)
```bash
cp .env.example .env
docker compose up --build
```

## Quick Start (Local Python Tests)
```bash
backend/.venv/Scripts/python -m pytest backend/tests
```
