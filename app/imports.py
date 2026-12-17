import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

COLUMNS = {"line_id", "sold_on", "product", "category", "quantity", "unit_price"}


def parse_csv(content):
    reader = csv.DictReader(
        io.StringIO(content.decode("utf-8-sig"), newline=""), strict=True
    )
    fields = reader.fieldnames or []
    if set(fields) != COLUMNS or len(fields) != len(COLUMNS):
        raise ValueError("Use these CSV headers: " + ", ".join(sorted(COLUMNS)))

    rows = []
    errors = []
    seen = set()
    while True:
        row_number = reader.line_num + 1
        row = next(reader, None)
        if row is None:
            return rows, errors
        try:
            if None in row or None in row.values():
                raise ValueError("Row does not match the header column count")
            line_id, sold_on, product, category, quantity, price = parse_row(row)
            if line_id in seen:
                raise ValueError("Duplicate line_id in this file")
            seen.add(line_id)
            rows.append((line_id, sold_on, product, category, quantity, price))
        except ValueError as exc:
            errors.append((row_number, str(exc)))


def parse_row(row):
    line_id, product, category = (
        row[field].strip() for field in ("line_id", "product", "category")
    )
    if any(not value or len(value) > 200 or "\x00" in value
           for value in (line_id, product, category)):
        raise ValueError("Line ID, product and category must contain 1–200 valid characters")
    try:
        date_text = row["sold_on"].strip()
        sold_on = date.fromisoformat(date_text)
        if sold_on.isoformat() != date_text:
            raise ValueError
    except ValueError:
        raise ValueError("sold_on must be a YYYY-MM-DD date") from None
    try:
        quantity = int(row["quantity"])
        if not 0 < quantity <= 2_147_483_647:
            raise ValueError
    except ValueError:
        raise ValueError("quantity must be an integer between 1 and 2147483647") from None
    try:
        price = Decimal(row["unit_price"].strip())
        if not price.is_finite() or not 0 <= price <= Decimal("99999999.99"):
            raise ValueError
        if price != price.quantize(Decimal("0.01")):
            raise ValueError
    except (InvalidOperation, ValueError):
        raise ValueError("unit_price must be nonnegative with at most two decimal places") from None
    return line_id, sold_on, product, category, quantity, price
