import csv
import os
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import FastAPI, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row

from app.imports import parse_csv

DEFAULT_DATABASE_URL = "postgresql://sales:sales@127.0.0.1:55432/sales"
MAX_UPLOAD_BYTES = 1_000_000
WEB_ROOT = Path(__file__).with_name("web")
SAMPLE_CSV = Path(__file__).resolve().parents[1] / "examples" / "sales.csv"
SCHEMA = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8-sig")

UPSERT = """
    INSERT INTO sales_lines (line_id, sold_on, product, category, quantity, unit_price)
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT (line_id) DO UPDATE
    SET sold_on = EXCLUDED.sold_on, product = EXCLUDED.product,
        category = EXCLUDED.category, quantity = EXCLUDED.quantity,
        unit_price = EXCLUDED.unit_price
"""

MONTHLY_REVENUE = """
    SELECT date_trunc('month', sold_on)::date AS month,
           SUM(quantity::numeric * unit_price)::text AS revenue,
           SUM(quantity) AS units
    FROM sales_lines
    WHERE sold_on BETWEEN %s AND %s
    GROUP BY 1
    ORDER BY 1
"""

TOP_PRODUCTS = """
    WITH product_totals AS (
        SELECT category, product, SUM(quantity::numeric * unit_price) AS revenue
        FROM sales_lines
        WHERE sold_on BETWEEN %s AND %s
        GROUP BY category, product
    ), ranked AS (
        SELECT category, product, revenue,
               ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC, product) AS rank
        FROM product_totals
    )
    SELECT category, product, revenue::text, rank
    FROM ranked
    WHERE rank <= %s
    ORDER BY category, rank
"""


def create_app(database_url=None):
    dsn = database_url or os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)

    def connect():
        return psycopg.connect(dsn, row_factory=dict_row)

    @asynccontextmanager
    async def lifespan(app):
        with connect() as conn:
            conn.execute(SCHEMA)
        yield

    app = FastAPI(title="Sales Data API", lifespan=lifespan)

    app.mount("/dashboard", StaticFiles(directory=WEB_ROOT), name="dashboard")

    @app.get("/", include_in_schema=False)
    def dashboard():
        return FileResponse(WEB_ROOT / "index.html")

    @app.get("/samples/sales.csv", include_in_schema=False)
    def sample_csv():
        return FileResponse(SAMPLE_CSV, media_type="text/csv", filename="sales.csv")

    @app.get("/health")
    def health():
        with connect() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok"}

    @app.post("/imports", status_code=201)
    def import_sales(file: UploadFile):
        content = file.file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "CSV exceeds 1 MB")
        try:
            rows, errors = parse_csv(content)
        except (UnicodeError, csv.Error, ValueError) as exc:
            raise HTTPException(422, f"Invalid CSV: {exc}") from exc
        if not rows and not errors:
            raise HTTPException(422, "CSV contains no data rows")

        with connect() as conn, conn.cursor() as cursor:
            summary = cursor.execute(
                "INSERT INTO imports (accepted, rejected) VALUES (%s, %s) "
                "RETURNING id, created_at, accepted, rejected",
                (len(rows), len(errors)),
            ).fetchone()
            # Acquire locks in the same order for imports with overlapping line IDs.
            cursor.executemany(UPSERT, sorted(rows))
            cursor.executemany(
                "INSERT INTO import_errors VALUES (%s, %s, %s)",
                [(summary["id"], row, reason) for row, reason in errors],
            )
        return summary

    @app.get("/imports/{import_id}")
    def get_import(import_id: int):
        with connect() as conn:
            summary = conn.execute(
                "SELECT * FROM imports WHERE id = %s", (import_id,)
            ).fetchone()
            if summary is None:
                raise HTTPException(404, "Import not found")
            summary["errors"] = conn.execute(
                "SELECT row_number, reason FROM import_errors "
                "WHERE import_id = %s ORDER BY row_number", (import_id,)
            ).fetchall()
        return summary

    def report(query, start, end, *parameters):
        if start > end:
            raise HTTPException(422, "start must be on or before end")
        with connect() as conn:
            return conn.execute(query, (start, end, *parameters)).fetchall()

    @app.get("/reports/monthly-revenue")
    def monthly_revenue(start: date, end: date):
        return report(MONTHLY_REVENUE, start, end)

    @app.get("/reports/top-products")
    def top_products(start: date, end: date, limit: Annotated[int, Query(ge=1, le=50)] = 5):
        return report(TOP_PRODUCTS, start, end, limit)

    return app


app = create_app()
