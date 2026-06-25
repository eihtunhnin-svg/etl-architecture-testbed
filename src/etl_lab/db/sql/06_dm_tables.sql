-- Star schema in the data mart layer. Refreshed wholesale by
-- etl.refresh_dm() (defined in 07_pipeline_functions.sql).

CREATE TABLE IF NOT EXISTS dm.dim_customer (
    customer_id       INT PRIMARY KEY,
    customer_name     TEXT,
    customer_segment  TEXT,
    country           TEXT,
    active_flag       BOOLEAN
);

CREATE TABLE IF NOT EXISTS dm.dim_product (
    product_id        INT PRIMARY KEY,
    product_name      TEXT,
    category          TEXT,
    active_flag       BOOLEAN
);

CREATE TABLE IF NOT EXISTS dm.dim_date (
    date_key          DATE PRIMARY KEY,
    year              INT,
    quarter           INT,
    month             INT,
    day_of_month      INT
);

CREATE TABLE IF NOT EXISTS dm.fact_orders (
    order_id          INT PRIMARY KEY,
    customer_id       INT REFERENCES dm.dim_customer (customer_id),
    product_id        INT REFERENCES dm.dim_product  (product_id),
    order_date        DATE REFERENCES dm.dim_date    (date_key),
    quantity          INT,
    unit_price        NUMERIC(12,2),
    revenue           NUMERIC(14,2),
    quality_flag      TEXT
);
ALTER TABLE dm.fact_orders ADD COLUMN IF NOT EXISTS quality_flag TEXT;
