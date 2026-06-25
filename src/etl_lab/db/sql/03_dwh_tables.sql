-- DWH carries validated, typed data. order_date is DATE here -- conversion
-- from TEXT happens in etl.load_to_dwh via etl.safe_to_date().

CREATE TABLE IF NOT EXISTS dwh.customers (
    customer_id       INT PRIMARY KEY,
    customer_name     TEXT,
    customer_segment  TEXT,
    country           TEXT,
    active_flag       BOOLEAN
);

CREATE TABLE IF NOT EXISTS dwh.products (
    product_id        INT PRIMARY KEY,
    product_name      TEXT,
    category          TEXT,
    active_flag       BOOLEAN
);

CREATE TABLE IF NOT EXISTS dwh.orders (
    order_id          INT PRIMARY KEY,
    customer_id       INT REFERENCES dwh.customers (customer_id),
    product_id        INT REFERENCES dwh.products  (product_id),
    quantity          INT,
    unit_price        NUMERIC(12,2),
    order_date        DATE,
    delivery_date     DATE,
    -- Flagged propagation: under allow_through, admitted quality-defective
    -- rows carry the DQ dimension of the failed predicate; NULL otherwise.
    quality_flag      TEXT
);
-- Idempotent upgrade for databases created before the flag existed.
ALTER TABLE dwh.orders ADD COLUMN IF NOT EXISTS quality_flag TEXT;

-- Partition-overwrite target. Composite PK lets the same order_id coexist
-- across batches; only the partition_overwrite load mode writes here.
CREATE TABLE IF NOT EXISTS dwh.orders_partition (
    batch_id          INT NOT NULL,
    order_id          INT NOT NULL,
    customer_id       INT REFERENCES dwh.customers (customer_id),
    product_id        INT REFERENCES dwh.products  (product_id),
    quantity          INT,
    unit_price        NUMERIC(12,2),
    order_date        DATE,
    delivery_date     DATE,
    quality_flag      TEXT,
    PRIMARY KEY (batch_id, order_id)
);
ALTER TABLE dwh.orders_partition ADD COLUMN IF NOT EXISTS quality_flag TEXT;

CREATE INDEX IF NOT EXISTS orders_partition_order_idx ON dwh.orders_partition (order_id);
CREATE INDEX IF NOT EXISTS orders_partition_batch_idx ON dwh.orders_partition (batch_id);
