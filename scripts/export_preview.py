"""Export the dashboard preview from the running API using the sample CSV."""

import json
import shutil
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "app" / "web"
OUTPUT = ROOT / "build" / "preview"

with httpx.Client(base_url="http://127.0.0.1:8000", timeout=10) as client:
    def get(path, **kwargs):
        return client.get(path, **kwargs).raise_for_status().json()

    sample = client.get("/samples/sales.csv").raise_for_status().content
    response = client.post("/imports", files={"file": ("sales.csv", sample, "text/csv")})
    record = get(f"/imports/{response.raise_for_status().json()['id']}")
    period = {"start": "2026-11-01", "end": "2026-12-31"}
    monthly = get("/reports/monthly-revenue", params=period)
    products = get("/reports/top-products", params=period)

# Guard the public preview against publishing a snapshot from a non-demo database.
expected = [("2026-11-01", "61.00", 3), ("2026-12-01", "206.50", 4)]
actual = [(row["month"], row["revenue"], row["units"]) for row in monthly]
if (record["accepted"], record["rejected"]) != (4, 1) or actual != expected:
    raise RuntimeError("Preview export requires the sample data in an otherwise clean database")

assets = OUTPUT / "dashboard"
assets.mkdir(parents=True, exist_ok=True)
for name in ("styles.css", "dashboard.js"):
    shutil.copy2(WEB / name, assets / name)
page = (WEB / "index.html").read_text(encoding="utf-8").replace('data-mode="live"', 'data-mode="preview"')
(OUTPUT / "index.html").write_text(page, encoding="utf-8")
data = {"import": record, "monthly": monthly, "products": products}
(assets / "sample-results.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
