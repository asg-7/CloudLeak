"""Sprint 10 Pricing Catalog Tests (Hit, Miss, Currency Mismatch, Stale Version, No Hardcoded Prices)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cloudleak.db.base import Base, make_engine, make_session_factory
from cloudleak.db.models import Workspace
from cloudleak.db.tenant import TenantContext
from cloudleak.pricing.catalog import get_price, ingest_pricing_fixture

ROOT = Path(__file__).resolve().parents[2]
PRICING_FIXTURE = ROOT / "fixtures" / "pricing" / "aws_reference_v1.json"


def test_pricing_lookup_hit_miss_currency_and_stale(tmp_path: Path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path / 's10_price.db'}"
    engine = make_engine(db_url)
    Base.metadata.create_all(engine)
    SessionLocal = make_session_factory(db_url)
    ctx = TenantContext(tenant_id="t-1", workspace_id="ws-1")

    with SessionLocal() as session:
        session.add(Workspace(id="ws-1", tenant_id="t-1", name="Pricing"))
        session.commit()

        ingest_pricing_fixture(session, ctx, PRICING_FIXTURE)
        ingest_pricing_fixture(session, ctx, PRICING_FIXTURE, version_override="2026.12.02")

        # Hit returns latest version + source_timestamp
        quote = get_price(session, ctx, "t3.medium", "us-east-1")
        assert quote is not None
        assert quote.version == "2026.12.02"
        assert quote.source_timestamp is not None

        # Miss returns None
        assert get_price(session, ctx, "p4d.24xlarge", "us-east-1") is None

        # Currency mismatch returns None
        assert get_price(session, ctx, "t3.medium", "us-east-1", expected_currency="EUR") is None

        # Stale version check (> 5 days older than ref timestamp)
        future_ts = datetime(2027, 1, 15, tzinfo=timezone.utc)
        assert get_price(session, ctx, "t3.medium", "us-east-1", timestamp=future_ts, max_age_days=5) is None


def test_no_hardcoded_price_tables_in_backend_code() -> None:
    # Ensure no backend pricing/rule/simulator module defines hardcoded SKU->price dicts
    sku_price_dict_re = re.compile(r"""["'](t3\.|m5\.|ebs:|gp3|gp2)[^"']*["']\s*:\s*0\.\d+""")
    backend_pkg = ROOT / "backend" / "cloudleak"
    for py_file in backend_pkg.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        assert not sku_price_dict_re.search(content), f"Hardcoded price found in {py_file}"
