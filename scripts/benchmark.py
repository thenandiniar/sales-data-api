import json
import os
from datetime import date
from statistics import median

import psycopg

from app.main import DEFAULT_DATABASE_URL, MONTHLY_REVENUE

# Use a temporary table so the benchmark leaves application data and indexes intact.
with psycopg.connect(os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)) as conn:
    conn.execute("""
        CREATE TEMP TABLE sales_lines AS
        SELECT date '2020-01-01' + (i % 3650) AS sold_on,
               1 + (i % 10) AS quantity, 9.99::numeric AS unit_price
        FROM generate_series(1, 500000) AS i
    """)
    conn.execute("ANALYZE sales_lines")
    for label in ("Before", "After"):
        if label == "After":
            conn.execute("CREATE INDEX ON sales_lines(sold_on)")
            conn.execute("ANALYZE sales_lines")
        timings = []
        for _ in range(6):
            result = conn.execute(
                "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + MONTHLY_REVENUE,
                (date(2026, 12, 1), date(2026, 12, 7)),
            ).fetchone()[0][0]
            timings.append(result["Execution Time"])
        print(f"{label}: median {median(timings[1:]):.3f} ms")
        print(json.dumps(result["Plan"], indent=2))
