# CloudLeak — Performance Measurements (`PERF.md`)

Target from PRD §6: **Dashboard & inventory API p95 < 2000 ms** for normal account sizes, with server-side aggregation and cursor-based pagination.

| Sprint | Endpoint / Workload | Fixture Size | Measured p95 | Status |
|---|---|---|---|---|
| S4 | `GET /api/accounts/{id}/resources?limit=25` | 12 resources (Demo) | 21.63 ms | Pass (< 2000 ms) |
| S6 | `GET /api/accounts/{id}/costs` | 7-day Demo Workspace | 26.89 ms | Pass (< 2000 ms) |
| S6 | `GET /api/accounts/{id}/costs` | 500 resources / 90 days (360 cost rows) | Verified < 2000 ms in `test_sprint6_cost_dashboard_perf.py` | Pass (< 2000 ms) |
| S16 | `GET /api/accounts/{id}/resources?limit=50` | 2,000 resources | Verified < 2000 ms in `test_sprint16_hardening.py` | Pass (< 2000 ms) |
