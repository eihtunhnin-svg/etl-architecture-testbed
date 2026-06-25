-- PSA source-like tables. order_date / delivery_date are TEXT (not DATE) on
-- purpose: malformed date strings are a documented defect category and must
-- be admittable to PSA under "late" validation placement. The DWH load (Stage 4)
-- converts to DATE via etl.safe_to_date(), and unparseable values are caught
-- there as a Conformity/Accuracy defect.

CREATE TABLE IF NOT EXISTS psa.orders_src (
    batch_id          INT  NOT NULL,
    order_id          INT  NOT NULL,
    customer_id       INT,
    product_id        INT,
    quantity          INT,
    unit_price        NUMERIC(12,2),
    order_date        TEXT,
    delivery_date     TEXT,
    ingestion_ts      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS psa.customers_src (
    batch_id          INT  NOT NULL,
    customer_id       INT  NOT NULL,
    customer_name     TEXT,
    customer_segment  TEXT,
    country           TEXT,
    active_flag       BOOLEAN,
    ingestion_ts      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS psa.products_src (
    batch_id          INT  NOT NULL,
    product_id        INT  NOT NULL,
    product_name      TEXT,
    category          TEXT,
    active_flag       BOOLEAN,
    ingestion_ts      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS orders_src_batch_idx    ON psa.orders_src    (batch_id);
CREATE INDEX IF NOT EXISTS customers_src_batch_idx ON psa.customers_src (batch_id);
CREATE INDEX IF NOT EXISTS products_src_batch_idx  ON psa.products_src  (batch_id);
