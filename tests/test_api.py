import os
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.main import create_app
from test_imports import SAMPLE


@pytest.fixture
def client():
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set TEST_DATABASE_URL to run PostgreSQL integration tests")
    schema = "test_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            with TestClient(create_app(make_conninfo(dsn, options=f"-c search_path={schema}"))) as api:
                yield api
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def upload(client, content):
    return client.post("/imports", files={"file": ("sales.csv", content, "text/csv")})


def test_safe_rerun_reporting_and_row_errors(client):
    first = upload(client, SAMPLE)
    second = upload(client, SAMPLE)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    record = client.get(f"/imports/{first.json()['id']}").json()
    assert record["accepted"] == 4
    assert record["rejected"] == 1
    assert record["errors"][0]["row_number"] == 6

    params = {"start": "2026-11-01", "end": "2026-12-31"}
    assert client.get("/reports/monthly-revenue", params=params).json() == [
        {"month": "2026-11-01", "revenue": "61.00", "units": 3},
        {"month": "2026-12-01", "revenue": "206.50", "units": 4},
    ]
    products = client.get("/reports/top-products", params={**params, "limit": 1}).json()
    assert products == [
        {"category": "Accessories", "product": "Mouse", "revenue": "77.50", "rank": 1},
        {"category": "Displays", "product": "Monitor", "revenue": "160.00", "rank": 1},
    ]
    changed = SAMPLE.replace(b"S-001,2026-11-02,Mouse,Accessories,2", b"S-001,2026-11-02,Mouse,Accessories,1")
    assert upload(client, changed).status_code == 201
    assert client.get("/reports/monthly-revenue", params=params).json()[0]["revenue"] == "45.50"


def test_bad_requests(client):
    assert upload(client, b"bad header\n").status_code == 422
    assert upload(client, b"x" * 1_000_001).status_code == 413
    assert client.get("/imports/999").status_code == 404
    assert client.get("/reports/monthly-revenue?start=2026-12-31&end=2026-01-01").status_code == 422


def test_dashboard_and_sample_share_the_live_api(client):
    assert client.get("/health").json() == {"status": "ok"}
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert 'data-mode="live"' in dashboard.text
    assert client.get("/dashboard/dashboard.js").status_code == 200
    sample = client.get("/samples/sales.csv")
    assert sample.status_code == 200
    assert sample.content == SAMPLE
    assert upload(client, sample.content).json()["accepted"] == 4
