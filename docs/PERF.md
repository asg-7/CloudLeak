# CloudLeak — Performance Measurements (`PERF.md`)

Target from PRD §6: **Dashboard & inventory API p95 < 2000 ms** for normal account sizes, with server-side aggregation and cursor-based pagination.

| Sprint | Endpoint / Workload | Fixture Size | Measured p95 | Status |
|---|---|---|---|---|
| S4 | `GET /api/accounts/{id}/resources?limit=25` | 12 resources (Demo) | 21.63 ms | Pass (< 2000 ms) |
