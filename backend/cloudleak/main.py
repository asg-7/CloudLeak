"""CloudLeak FastAPI Application Entrypoint."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from cloudleak.api.routes_accounts import router as accounts_router
from cloudleak.api.routes_ai import router as ai_router
from cloudleak.api.routes_anomalies import router as anomalies_router
from cloudleak.api.routes_costs import router as costs_router
from cloudleak.api.routes_demo import router as demo_router
from cloudleak.api.routes_findings import router as findings_router
from cloudleak.api.routes_graph import router as graph_router
from cloudleak.api.routes_policies import router as policies_router
from cloudleak.api.routes_reports import router as reports_router
from cloudleak.api.routes_resources import router as resources_router
from cloudleak.api.routes_scenarios import router as scenarios_router
from cloudleak.api.routes_sync import router as sync_router
from cloudleak.db.base import make_engine, make_session_factory
from cloudleak.middleware.redact import install_log_redaction
from cloudleak.middleware.request_id import RequestIDMiddleware


def create_app(
    database_url: str | None = None,
    aws_probe_backend=None,
    collector_client_provider=None,
) -> FastAPI:
    """Create and configure the CloudLeak FastAPI app."""
    logging.basicConfig(level=logging.INFO)
    install_log_redaction()

    engine = make_engine(database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if not str(engine.url).endswith(":memory:"):
            from cloudleak.db.base import Base
            from cloudleak.db import models  # noqa: F401
            Base.metadata.create_all(bind=engine)
        yield

    app = FastAPI(title="CloudLeak API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestIDMiddleware)
    raw_origins = os.getenv("FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    allow_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    allow_creds = "*" not in allow_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=allow_creds,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.engine = engine
    app.state.session_factory = make_session_factory(database_url, engine=engine)
    app.state.aws_probe_backend = aws_probe_backend
    app.state.collector_client_provider = collector_client_provider

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(accounts_router)
    app.include_router(demo_router)
    app.include_router(sync_router)
    app.include_router(resources_router)
    app.include_router(costs_router)
    app.include_router(anomalies_router)
    app.include_router(findings_router)
    app.include_router(scenarios_router)
    app.include_router(ai_router)
    app.include_router(graph_router)
    app.include_router(reports_router)
    app.include_router(policies_router)
    return app


app = create_app()
