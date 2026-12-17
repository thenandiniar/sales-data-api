CREATE TABLE IF NOT EXISTS imports (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    accepted integer NOT NULL CHECK (accepted >= 0),
    rejected integer NOT NULL CHECK (rejected >= 0)
);

CREATE TABLE IF NOT EXISTS import_errors (
    import_id bigint NOT NULL REFERENCES imports(id) ON DELETE CASCADE,
    row_number integer NOT NULL,
    reason text NOT NULL,
    PRIMARY KEY (import_id, row_number)
);

CREATE TABLE IF NOT EXISTS sales_lines (
    line_id text PRIMARY KEY,
    sold_on date NOT NULL,
    product text NOT NULL,
    category text NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(10, 2) NOT NULL CHECK (unit_price >= 0)
);

CREATE INDEX IF NOT EXISTS sales_lines_sold_on_idx ON sales_lines(sold_on);
