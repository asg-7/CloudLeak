"""Deployment configuration tests (env-driven CORS, Docker/Alembic/demo root paths)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from cloudleak.cli.seed_demo import _find_repo_root
from cloudleak.db.base import Base
from cloudleak.main import create_app


def test_cors_allows_configured_frontend_origins(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("FRONTEND_ORIGINS", "https://cloudleak-demo.vercel.app, https://preview.vercel.app")
    app = create_app(database_url=f"sqlite+pysqlite:///{tmp_path / 'cors.db'}")
    Base.metadata.create_all(app.state.engine)
    client = TestClient(app)

    resp = client.options(
        "/health",
        headers={
            "Origin": "https://cloudleak-demo.vercel.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "https://cloudleak-demo.vercel.app"

    blocked = client.options(
        "/health",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None


def test_repo_root_resolves_fixtures_and_render_yaml_exists() -> None:
    root = _find_repo_root()
    assert (root / "fixtures" / "demo" / "basic_demo.json").exists()
    assert (root / "render.yaml").exists()
