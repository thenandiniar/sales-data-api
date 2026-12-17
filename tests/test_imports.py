from pathlib import Path

import pytest

from app.imports import parse_csv

SAMPLE = Path(__file__).parents[1].joinpath("examples", "sales.csv").read_bytes()
HEADER = b"line_id,sold_on,product,category,quantity,unit_price\n"


def test_sample_accepts_valid_rows_and_reports_bad_row():
    rows, errors = parse_csv(SAMPLE)
    assert len(rows) == 4
    assert errors == [(6, "sold_on must be a YYYY-MM-DD date")]


def test_duplicate_line_within_file_is_rejected():
    row = b"001,2026-12-01,Keyboard,Accessories,1,30.00\n"
    rows, errors = parse_csv(HEADER + row + row)
    assert len(rows) == 1
    assert errors == [(3, "Duplicate line_id in this file")]


@pytest.mark.parametrize("row", [
    b"001,20261201,Keyboard,Accessories,1,30.00",
    b"001,2026-12-01,Keyboard,Accessories,0,30.00",
    b"001,2026-12-01,Keyboard,Accessories,1,NaN",
    b"001,2026-12-01,Keyboard,Accessories,1,1.001",
    b"001,2026-12-01,Keyboard,Accessories,1",
])
def test_invalid_rows_are_rejected(row):
    assert len(parse_csv(HEADER + row)[1]) == 1


def test_missing_header_is_rejected():
    with pytest.raises(ValueError, match="CSV headers"):
        parse_csv(b"wrong,header\n")
