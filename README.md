# Sales Data API

A Python and PostgreSQL backend for importing sales CSV files and serving revenue reports. Built with FastAPI, psycopg, and plain SQL.

## Run locally

Requires Python 3.11+ and Docker with Compose, or a running PostgreSQL instance.

```powershell
docker compose up -d --wait
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
.venv/Scripts/python.exe -m uvicorn app.main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs) and upload [the sample CSV](examples/sales.csv) to `POST /imports`. The sample contains four valid rows and one rejected row. With a fresh database, November revenue is 61.00 and December revenue is 206.50. Override the local Compose connection with `DATABASE_URL` if you already run PostgreSQL.

## API

| Method and path | Inputs | Output |
| --- | --- | --- |
| `POST /imports` | Multipart field `file`, UTF-8 CSV up to 1 MB | Import ID and counts of accepted and rejected rows |
| `GET /imports/{import_id}` | Import ID | Counts, timestamp, and rejected row numbers with reasons |
| `GET /reports/monthly-revenue` | `start` and `end` as YYYY-MM-DD | Monthly revenue and units within the inclusive range |
| `GET /reports/top-products` | Same dates and optional `limit` per category | Products ranked by revenue in each category |

Use the headers `line_id,sold_on,product,category,quantity,unit_price`. Each `line_id` identifies one sales line across uploads. A later valid entry for that ID updates its data. Within one file, the first valid entry wins and subsequent duplicates are recorded as errors. Each upload creates a separate audit record, and reimporting the same file leaves report totals unchanged.

The database commits a file's accepted rows and rejection log together in one transaction. Reports use PostgreSQL numeric arithmetic and return money as decimal strings. The sample assumes one currency. The application is designed for local portfolio use and defaults to listening on loopback.

## Test with PostgreSQL

```powershell
$env:TEST_DATABASE_URL = 'postgresql://sales:sales@127.0.0.1:55432/sales'
.venv/Scripts/python.exe -m pytest -q
```

The integration tests use a fresh schema for each test. They verify safe reruns, updates, error details, and both reports. Set the URL to a test database where the role can create schemas. Without it, only the CSV parser tests run.

## Measure the reporting query

```powershell
.venv/Scripts/python.exe -m scripts.benchmark
```

The benchmark generates 500,000 sales rows in a temporary table. It runs the monthly revenue query for the same seven-day range before and after adding an index on `sold_on`. It prints both query plans and median execution times from five runs after one warm-up. The measurements apply to this generated dataset and date range.

Example run on local PostgreSQL 16.16 with the generated 500,000-row dataset:

| Date filter index | Scan | Median execution |
| --- | --- | ---: |
| No index | Sequential scan | 22.970 ms |
| Index on `sold_on` | Bitmap index scan | 0.560 ms |
