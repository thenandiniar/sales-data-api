# Sales Data API

A Python and PostgreSQL backend for importing sales CSV files and serving revenue reports. Built with FastAPI, psycopg, and plain SQL.

## Open the project

- [Public sample dashboard](https://thenandiniar.github.io/sales-data-api/) displays a real API run on the bundled sample dataset.
- The full app runs locally with PostgreSQL and supports CSV upload and report filters.

## Run the full app

With Docker Desktop or Docker Engine with Compose running:

```sh
docker compose up --build -d --wait
```

Open the [dashboard](http://127.0.0.1:8000/) and select **Try sample data**. The sample contains four accepted rows and one rejected row. The dashboard shows 267.50 in revenue across 7 units, split between November and December 2026. Select the sample again to check that the report totals remain the same. Use [Swagger UI](http://127.0.0.1:8000/docs) to call the same API directly.

For development with Python 3.11+ on Windows, start just the database and run the API in a virtual environment:

```powershell
docker compose up -d --wait db
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
.venv/Scripts/python.exe -m uvicorn app.main:app --reload
```

Set `DATABASE_URL` to use an existing PostgreSQL instance. Both Compose ports bind to loopback. The main application creates its tables on startup.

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
