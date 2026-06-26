-- Supabase setup for the ETL testbed.
-- Paste this whole file into the Supabase SQL Editor and Run.
-- Creates the four schemas, tables, helper + pipeline functions, and views.

-- ============================================================
-- 01_schemas.sql
-- ============================================================
-- Four-schema separation: source (psa), warehouse (dwh), data mart (dm),
-- operational/metadata (etl). Pipeline data flows psa -> dwh -> dm; etl
-- carries the run log, stage audit, and helper functions.
CREATE SCHEMA IF NOT EXISTS psa;
CREATE SCHEMA IF NOT EXISTS dwh;
CREATE SCHEMA IF NOT EXISTS dm;
CREATE SCHEMA IF NOT EXISTS etl;

-- ============================================================
-- 02_source_tables.sql
-- ============================================================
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

-- ============================================================
-- 03_dwh_tables.sql
-- ============================================================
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

-- ============================================================
-- 04_instrumentation.sql
-- ============================================================
-- Six instrumentation artefacts (thesis Section 4.5):
--
--   1. etl.run_log              one row per pipeline invocation
--   2. etl.stage_audit          one row per stage transition
--   3. psa.load_errors          records rejected at Stage 2 (early validation)
--   4. dwh.load_errors          records rejected at Stage 4 (DWH load)
--   5. dm.defect_summary        aggregating view by validation rule (defined in 08_views.sql)
--   6. dm.dq_dimension_summary  aggregating view by DQ dimension   (defined in 08_views.sql)
--
-- All linked through run_id to form a three-level audit hierarchy:
-- invocation (run_log) -> stage (stage_audit) -> record (load_errors).

CREATE TABLE IF NOT EXISTS etl.run_log (
    run_id            SERIAL PRIMARY KEY,
    batch_id          INT,
    scenario          TEXT,
    started_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at       TIMESTAMPTZ,
    outcome           TEXT,
    rows_psa          INT DEFAULT 0,
    rows_dwh          INT DEFAULT 0,
    errors_count      INT DEFAULT 0,
    error_message     TEXT
);

CREATE TABLE IF NOT EXISTS etl.stage_audit (
    audit_id          SERIAL PRIMARY KEY,
    run_id            INT,
    batch_id          INT,
    stage_name        TEXT NOT NULL,
    rows_in           INT,
    rows_out          INT,
    rows_rejected     INT,
    captured_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS stage_audit_run_idx   ON etl.stage_audit (run_id);
CREATE INDEX IF NOT EXISTS stage_audit_batch_idx ON etl.stage_audit (batch_id);
CREATE INDEX IF NOT EXISTS stage_audit_stage_idx ON etl.stage_audit (stage_name);

CREATE TABLE IF NOT EXISTS psa.load_errors (
    batch_id          INT  NOT NULL,
    run_id            INT,
    entity            TEXT NOT NULL,
    row_identifier    JSONB,
    error_message     TEXT,
    validation_rule   TEXT,
    dq_dimension      TEXT,
    record_payload    JSONB,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS dwh.load_errors (
    batch_id          INT  NOT NULL,
    run_id            INT,
    entity            TEXT NOT NULL,
    row_identifier    JSONB,
    error_message     TEXT,
    validation_rule   TEXT,
    dq_dimension      TEXT,
    record_payload    JSONB,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS psa_load_errors_run_idx ON psa.load_errors (run_id);
CREATE INDEX IF NOT EXISTS psa_load_errors_dq_idx  ON psa.load_errors (dq_dimension);
CREATE INDEX IF NOT EXISTS dwh_load_errors_run_idx ON dwh.load_errors (run_id);
CREATE INDEX IF NOT EXISTS dwh_load_errors_dq_idx  ON dwh.load_errors (dq_dimension);

-- ============================================================
-- 05_helper_functions.sql
-- ============================================================
-- Helper functions. All use CREATE OR REPLACE so a fresh DDL apply
-- updates an existing live function in-place.

-- Type-conversion helper. Returns NULL if the text cannot be parsed as a
-- date instead of raising, so rows with malformed dates can be filtered
-- declaratively in the load_to_dwh predicate.
CREATE OR REPLACE FUNCTION etl.safe_to_date(p_text TEXT)
RETURNS DATE LANGUAGE plpgsql STABLE AS $$
BEGIN
    IF p_text IS NULL OR btrim(p_text) = '' THEN
        RETURN NULL;
    END IF;
    BEGIN
        RETURN p_text::DATE;
    EXCEPTION WHEN OTHERS THEN
        RETURN NULL;
    END;
END; $$;

-- Run-lifecycle helpers. start_run inserts a new run_log row and returns
-- the new run_id; finish_run stamps the outcome.
CREATE OR REPLACE FUNCTION etl.start_run(
    p_batch_id INT,
    p_scenario TEXT DEFAULT 'manual'
) RETURNS INT LANGUAGE plpgsql AS $$
DECLARE v_run_id INT;
BEGIN
    INSERT INTO etl.run_log (batch_id, scenario, outcome)
    VALUES (p_batch_id, p_scenario, 'running')
    RETURNING run_id INTO v_run_id;
    RETURN v_run_id;
END; $$;

CREATE OR REPLACE FUNCTION etl.finish_run(
    p_run_id        INT,
    p_outcome       TEXT DEFAULT 'success',
    p_error_message TEXT DEFAULT NULL
) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    UPDATE etl.run_log
       SET finished_at = now(),
           outcome = p_outcome,
           error_message = p_error_message
     WHERE run_id = p_run_id;
END; $$;

-- Single-shot stage-audit insertion. Both Python loaders and PL/pgSQL
-- functions call this so stage_audit has a uniform shape.
CREATE OR REPLACE FUNCTION etl.log_stage(
    p_run_id         INT,
    p_batch_id       INT,
    p_stage_name     TEXT,
    p_rows_in        INT,
    p_rows_out       INT,
    p_rows_rejected  INT
) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO etl.stage_audit (run_id, batch_id, stage_name, rows_in, rows_out, rows_rejected)
    VALUES (p_run_id, p_batch_id, p_stage_name, p_rows_in, p_rows_out, p_rows_rejected);
END; $$;

-- Reset helpers. reset_all clears every data + audit table; reset_psa
-- truncates only the staging layer.
CREATE OR REPLACE FUNCTION etl.reset_all() RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    TRUNCATE TABLE psa.orders_src, psa.customers_src, psa.products_src;
    TRUNCATE TABLE psa.load_errors;
    TRUNCATE TABLE dwh.orders, dwh.customers, dwh.products CASCADE;
    TRUNCATE TABLE dwh.orders_partition;
    TRUNCATE TABLE dwh.load_errors;
    TRUNCATE TABLE etl.run_log RESTART IDENTITY CASCADE;
    TRUNCATE TABLE etl.stage_audit RESTART IDENTITY;
    -- dm tables may not yet exist on partial DDL applies.
    IF to_regclass('dm.fact_orders') IS NOT NULL THEN
        EXECUTE 'TRUNCATE TABLE dm.fact_orders, dm.dim_customer, dm.dim_product, dm.dim_date CASCADE';
    END IF;
END; $$;

CREATE OR REPLACE FUNCTION etl.reset_psa() RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    TRUNCATE TABLE psa.orders_src, psa.customers_src, psa.products_src;
    TRUNCATE TABLE psa.load_errors;
END; $$;

-- ============================================================
-- 06_dm_tables.sql
-- ============================================================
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

-- ============================================================
-- 07_pipeline_functions.sql
-- ============================================================
-- Stage 4 (PSA -> DWH) and the orchestrating etl.run_pipeline().
--
-- Quality predicate (a row is "quality-valid" iff):
--   * the customer and product references exist in dwh.customers/dwh.products
--   * customer.active_flag and product.active_flag are not explicitly false
--   * quantity > 0
--   * unit_price >= 0
--   * etl.safe_to_date(order_date) IS NOT NULL  (date parseable)
--   * delivery_date IS NULL OR parsed_delivery >= parsed_order
--
-- Error handling:
--   contain        defective rows excluded from DWH AND logged in dwh.load_errors
--   drop           defective rows excluded from DWH with NO log entry
--   allow_through  defective rows admitted to DWH (subject to FK constraints);
--                  no quality-rule rejection log entries are emitted, but each
--                  admitted row carries its failed DQ dimension in
--                  dwh.orders.quality_flag (NULL = quality-valid) -- the
--                  flagged-propagation pattern of seminar deck slide 16
--
-- Load mode:
--   upsert                 INSERT ... ON CONFLICT (order_id) DO UPDATE  into dwh.orders
--   delete_insert          DELETE rows whose order_id is in the incoming batch,
--                          then INSERT the validated subset.  into dwh.orders
--   partition_overwrite    DELETE WHERE batch_id = current, then INSERT for that
--                          partition only, into dwh.orders_partition. The mart refresh
--                          deduplicates the retained partitions to the latest batch per
--                          order_id, so its KPI matches upsert (storage differs, not the KPI).

DROP FUNCTION IF EXISTS etl.load_to_dwh(INT, TEXT, TEXT, INT);
CREATE FUNCTION etl.load_to_dwh(
    p_batch_id       INT,
    p_error_handling TEXT DEFAULT 'contain',
    p_load_mode      TEXT DEFAULT 'upsert',
    p_run_id         INT  DEFAULT NULL
) RETURNS TABLE(entity TEXT, rows_affected BIGINT)
LANGUAGE plpgsql AS $$
DECLARE
    v_count        BIGINT := 0;
    v_psa_in       INT    := 0;
    v_inserted     INT    := 0;
BEGIN
    p_error_handling := COALESCE(NULLIF(lower(btrim(p_error_handling)), ''), 'contain');
    p_load_mode      := COALESCE(NULLIF(lower(btrim(p_load_mode))     , ''), 'upsert');
    IF p_error_handling NOT IN ('contain','drop','allow_through') THEN
        RAISE EXCEPTION 'Unsupported error_handling value: %', p_error_handling;
    END IF;
    IF p_load_mode NOT IN ('upsert','delete_insert','partition_overwrite') THEN
        RAISE EXCEPTION 'Unsupported load_mode value: %', p_load_mode;
    END IF;

    SELECT COUNT(*) INTO v_psa_in FROM psa.orders_src WHERE batch_id = p_batch_id;

    -- --- Dim loads (always upsert; load_mode applies only to the fact table). ---
    INSERT INTO dwh.customers (customer_id, customer_name, customer_segment, country, active_flag)
    SELECT DISTINCT ON (customer_id)
           customer_id, customer_name, customer_segment, country, COALESCE(active_flag, true)
    FROM psa.customers_src
    WHERE batch_id = p_batch_id
    ORDER BY customer_id, ingestion_ts DESC
    ON CONFLICT (customer_id) DO UPDATE SET
        customer_name    = EXCLUDED.customer_name,
        customer_segment = EXCLUDED.customer_segment,
        country          = EXCLUDED.country,
        active_flag      = EXCLUDED.active_flag;
    GET DIAGNOSTICS v_count = ROW_COUNT;
    entity := 'customers'; rows_affected := v_count; RETURN NEXT;
    PERFORM etl.log_stage(p_run_id, p_batch_id, 'dwh_dim_customers',
        (SELECT COUNT(*)::INT FROM psa.customers_src WHERE batch_id = p_batch_id),
        v_count::INT, 0);

    INSERT INTO dwh.products (product_id, product_name, category, active_flag)
    SELECT DISTINCT ON (product_id)
           product_id, product_name, category, COALESCE(active_flag, true)
    FROM psa.products_src
    WHERE batch_id = p_batch_id
    ORDER BY product_id, ingestion_ts DESC
    ON CONFLICT (product_id) DO UPDATE SET
        product_name = EXCLUDED.product_name,
        category     = EXCLUDED.category,
        active_flag  = EXCLUDED.active_flag;
    GET DIAGNOSTICS v_count = ROW_COUNT;
    entity := 'products'; rows_affected := v_count; RETURN NEXT;
    PERFORM etl.log_stage(p_run_id, p_batch_id, 'dwh_dim_products',
        (SELECT COUNT(*)::INT FROM psa.products_src WHERE batch_id = p_batch_id),
        v_count::INT, 0);

    -- --- Build a typed, deduplicated candidate view of orders for this batch. ---
    -- Distinct on order_id keeps the most recently ingested row. order_date and
    -- delivery_date are converted to DATE via etl.safe_to_date(), which returns
    -- NULL for unparseable text so quality predicates can handle the rejection.
    DROP TABLE IF EXISTS pg_temp._orders_typed;
    CREATE TEMP TABLE _orders_typed ON COMMIT DROP AS
    SELECT
        o.batch_id, o.order_id, o.customer_id, o.product_id,
        o.quantity, o.unit_price,
        etl.safe_to_date(o.order_date)    AS order_date,
        etl.safe_to_date(o.delivery_date) AS delivery_date,
        o.ingestion_ts
    FROM (
        SELECT DISTINCT ON (order_id)
               batch_id, order_id, customer_id, product_id, quantity, unit_price,
               order_date, delivery_date, ingestion_ts
        FROM psa.orders_src
        WHERE batch_id = p_batch_id AND order_id IS NOT NULL
        ORDER BY order_id, ingestion_ts DESC
    ) o;

    -- Within-batch uniqueness predicate (DQ dimension: uniqueness). The
    -- candidate set below keeps the most recently ingested copy per
    -- order_id; under "contain" the superseded copies are logged as
    -- duplicates. The synthetic generator never produces within-batch
    -- duplicates, so this never fires in the sweep -- it is the gate-level
    -- operationalisation of the sixth DQ dimension, exercised by test.
    -- Cross-batch collisions (corrections) are deliberately not rejected
    -- here; their semantics belong to the load mode.
    IF p_error_handling = 'contain' THEN
        INSERT INTO dwh.load_errors (batch_id, run_id, entity, row_identifier,
                                     error_message, validation_rule, dq_dimension, record_payload)
        SELECT
            p_batch_id, p_run_id, 'orders',
            jsonb_build_object('order_id', s.order_id),
            'duplicate order_id in batch',
            'within_batch_unique',
            'uniqueness',
            to_jsonb(s) - 'rn'
        FROM (
            SELECT batch_id, order_id, customer_id, product_id, quantity, unit_price,
                   order_date, delivery_date, ingestion_ts,
                   ROW_NUMBER() OVER (PARTITION BY order_id
                                      ORDER BY ingestion_ts DESC) AS rn
            FROM psa.orders_src
            WHERE batch_id = p_batch_id AND order_id IS NOT NULL
        ) s
        WHERE s.rn > 1;
    END IF;

    -- Quality-rule rejection logging. Only emitted under "contain". Each
    -- rejected row carries its full payload + the rule that failed.
    IF p_error_handling = 'contain' THEN
        INSERT INTO dwh.load_errors (batch_id, run_id, entity, row_identifier,
                                     error_message, validation_rule, dq_dimension, record_payload)
        SELECT
            p_batch_id, p_run_id, 'orders',
            jsonb_build_object('order_id', t.order_id),
            CASE
                WHEN t.customer_id IS NULL OR c.customer_id IS NULL THEN 'customer not in dwh.customers'
                WHEN t.product_id  IS NULL OR p.product_id  IS NULL THEN 'product not in dwh.products'
                WHEN c.active_flag = false                           THEN 'inactive customer'
                WHEN p.active_flag = false                           THEN 'inactive product'
                WHEN t.quantity   IS NULL OR t.quantity   <= 0       THEN 'quantity not > 0'
                WHEN t.unit_price IS NULL OR t.unit_price <  0       THEN 'unit_price negative'
                WHEN t.order_date IS NULL                            THEN 'missing or malformed order_date'
                WHEN t.delivery_date IS NOT NULL AND t.delivery_date < t.order_date
                                                                     THEN 'delivery_date before order_date'
                ELSE 'invalid order'
            END,
            CASE
                WHEN t.customer_id IS NULL OR c.customer_id IS NULL THEN 'customer_exists'
                WHEN t.product_id  IS NULL OR p.product_id  IS NULL THEN 'product_exists'
                WHEN c.active_flag = false                           THEN 'customer_active'
                WHEN p.active_flag = false                           THEN 'product_active'
                WHEN t.quantity   IS NULL OR t.quantity   <= 0       THEN 'quantity_positive'
                WHEN t.unit_price IS NULL OR t.unit_price <  0       THEN 'unit_price_non_negative'
                WHEN t.order_date IS NULL                            THEN 'order_date_parseable'
                WHEN t.delivery_date IS NOT NULL AND t.delivery_date < t.order_date
                                                                     THEN 'delivery_after_order'
                ELSE 'unknown'
            END,
            CASE
                WHEN t.customer_id IS NULL OR c.customer_id IS NULL  THEN 'consistency'
                WHEN t.product_id  IS NULL OR p.product_id  IS NULL  THEN 'consistency'
                WHEN c.active_flag = false OR p.active_flag = false  THEN 'consistency'
                -- NULL = missing required value (completeness); a present but
                -- out-of-range value is an accuracy violation. Mirrors the
                -- Stage 2 gate so both gates attribute dimensions identically.
                WHEN t.quantity   IS NULL                            THEN 'completeness'
                WHEN t.quantity   <= 0                               THEN 'accuracy'
                WHEN t.unit_price IS NULL                            THEN 'completeness'
                WHEN t.unit_price <  0                               THEN 'accuracy'
                WHEN t.order_date IS NULL                            THEN 'conformity'
                WHEN t.delivery_date IS NOT NULL AND t.delivery_date < t.order_date
                                                                     THEN 'timeliness'
                ELSE 'accuracy'
            END,
            to_jsonb(t.*)
        FROM _orders_typed t
        LEFT JOIN dwh.customers c ON c.customer_id = t.customer_id
        LEFT JOIN dwh.products  p ON p.product_id  = t.product_id
        WHERE NOT (
            t.customer_id IS NOT NULL AND c.customer_id IS NOT NULL
            AND t.product_id IS NOT NULL AND p.product_id IS NOT NULL
            AND (c.active_flag IS DISTINCT FROM false)
            AND (p.active_flag IS DISTINCT FROM false)
            AND t.quantity IS NOT NULL AND t.quantity > 0
            AND t.unit_price IS NOT NULL AND t.unit_price >= 0
            AND t.order_date IS NOT NULL
            AND (t.delivery_date IS NULL OR t.delivery_date >= t.order_date)
        );
    END IF;

    -- --- Build the admission set per error_handling policy. ---
    --   contain / drop     -> only quality-valid AND FK-valid rows
    --   allow_through      -> any row whose FKs resolve (quality predicate bypassed)
    DROP TABLE IF EXISTS pg_temp._admit;
    CREATE TEMP TABLE _admit ON COMMIT DROP AS
    SELECT t.order_id, t.customer_id, t.product_id, t.quantity, t.unit_price,
           t.order_date, t.delivery_date,
           -- Quality flag for flagged propagation: NULL when the row passes
           -- every quality predicate; otherwise the DQ dimension of the first
           -- failing predicate. Always NULL under contain/drop because their
           -- admission set is quality-valid by construction.
           CASE
               WHEN c.active_flag = false OR p.active_flag = false  THEN 'consistency'
               WHEN t.quantity   IS NULL                            THEN 'completeness'
               WHEN t.quantity   <= 0                               THEN 'accuracy'
               WHEN t.unit_price IS NULL                            THEN 'completeness'
               WHEN t.unit_price <  0                               THEN 'accuracy'
               WHEN t.order_date IS NULL                            THEN 'conformity'
               WHEN t.delivery_date IS NOT NULL AND t.delivery_date < t.order_date
                                                                    THEN 'timeliness'
               ELSE NULL
           END AS quality_flag
    FROM _orders_typed t
    JOIN dwh.customers c ON c.customer_id = t.customer_id
    JOIN dwh.products  p ON p.product_id  = t.product_id
    WHERE
        p_error_handling = 'allow_through'
        OR (
            (c.active_flag IS DISTINCT FROM false)
            AND (p.active_flag IS DISTINCT FROM false)
            AND t.quantity IS NOT NULL AND t.quantity > 0
            AND t.unit_price IS NOT NULL AND t.unit_price >= 0
            AND t.order_date IS NOT NULL
            AND (t.delivery_date IS NULL OR t.delivery_date >= t.order_date)
        );

    -- --- Fact load by mode. ---
    IF p_load_mode = 'upsert' THEN
        INSERT INTO dwh.orders (order_id, customer_id, product_id, quantity, unit_price, order_date, delivery_date, quality_flag)
        SELECT order_id, customer_id, product_id, quantity, unit_price, order_date, delivery_date, quality_flag FROM _admit
        ON CONFLICT (order_id) DO UPDATE SET
            customer_id   = EXCLUDED.customer_id,
            product_id    = EXCLUDED.product_id,
            quantity      = EXCLUDED.quantity,
            unit_price    = EXCLUDED.unit_price,
            order_date    = EXCLUDED.order_date,
            delivery_date = EXCLUDED.delivery_date,
            quality_flag  = EXCLUDED.quality_flag;
    ELSIF p_load_mode = 'delete_insert' THEN
        DELETE FROM dwh.orders WHERE order_id IN (SELECT order_id FROM _orders_typed);
        INSERT INTO dwh.orders (order_id, customer_id, product_id, quantity, unit_price, order_date, delivery_date, quality_flag)
        SELECT order_id, customer_id, product_id, quantity, unit_price, order_date, delivery_date, quality_flag FROM _admit;
    ELSE  -- partition_overwrite
        DELETE FROM dwh.orders_partition WHERE batch_id = p_batch_id;
        INSERT INTO dwh.orders_partition
            (batch_id, order_id, customer_id, product_id, quantity, unit_price, order_date, delivery_date, quality_flag)
        SELECT p_batch_id, order_id, customer_id, product_id, quantity, unit_price, order_date, delivery_date, quality_flag
        FROM _admit;
    END IF;
    GET DIAGNOSTICS v_inserted = ROW_COUNT;
    entity := 'orders'; rows_affected := v_inserted; RETURN NEXT;
    PERFORM etl.log_stage(p_run_id, p_batch_id, 'dwh_fact_orders',
        v_psa_in, v_inserted, GREATEST(v_psa_in - v_inserted, 0));
END; $$;


-- Mart refresh: rebuild the star schema from the current fact rows. upsert and
-- delete-insert write to dwh.orders; partition_overwrite writes to
-- dwh.orders_partition (keyed by batch_id), which is deduplicated here to the
-- latest batch per order_id so the mart reflects the current version of each
-- order. Run for every load mode (the orchestrator no longer skips it).
CREATE OR REPLACE FUNCTION etl.refresh_dm() RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    TRUNCATE TABLE dm.fact_orders, dm.dim_customer, dm.dim_product, dm.dim_date CASCADE;

    INSERT INTO dm.dim_customer (customer_id, customer_name, customer_segment, country, active_flag)
    SELECT customer_id, customer_name, customer_segment, country, active_flag
    FROM dwh.customers;

    INSERT INTO dm.dim_product (product_id, product_name, category, active_flag)
    SELECT product_id, product_name, category, active_flag
    FROM dwh.products;

    -- Unified "current fact" source. Exactly one of the two tables is populated
    -- for any given run: upsert/delete-insert use dwh.orders, partition_overwrite
    -- uses dwh.orders_partition. Partition rows are collapsed to the most recent
    -- batch per order_id (latest-batch-wins) so a corrected order counts once,
    -- not once per batch partition that physically retains it.
    DROP TABLE IF EXISTS pg_temp._dm_current_orders;
    CREATE TEMP TABLE _dm_current_orders ON COMMIT DROP AS
    SELECT order_id, customer_id, product_id, quantity, unit_price,
           order_date, delivery_date, quality_flag
    FROM dwh.orders
    UNION ALL
    SELECT order_id, customer_id, product_id, quantity, unit_price,
           order_date, delivery_date, quality_flag
    FROM (
        SELECT DISTINCT ON (order_id)
               order_id, customer_id, product_id, quantity, unit_price,
               order_date, delivery_date, quality_flag, batch_id
        FROM dwh.orders_partition
        ORDER BY order_id, batch_id DESC
    ) latest_partition;

    INSERT INTO dm.dim_date (date_key, year, quarter, month, day_of_month)
    SELECT d, EXTRACT(YEAR FROM d)::INT, EXTRACT(QUARTER FROM d)::INT,
              EXTRACT(MONTH FROM d)::INT, EXTRACT(DAY FROM d)::INT
    FROM (SELECT DISTINCT order_date AS d FROM _dm_current_orders WHERE order_date IS NOT NULL) s;

    INSERT INTO dm.fact_orders
        (order_id, customer_id, product_id, order_date, quantity, unit_price, revenue, quality_flag)
    SELECT order_id, customer_id, product_id, order_date, quantity, unit_price,
           quantity * unit_price, quality_flag
    FROM _dm_current_orders;
END; $$;


-- Pipeline orchestrator. Single entry point invoked by the Python sweep
-- runner. Returns one row with the run_id and outcome.
DROP FUNCTION IF EXISTS etl.run_pipeline(INT, TEXT, TEXT);
CREATE FUNCTION etl.run_pipeline(
    p_batch_id       INT,
    p_error_handling TEXT DEFAULT 'contain',
    p_load_mode      TEXT DEFAULT 'upsert'
) RETURNS TABLE(run_id INT, outcome TEXT, rows_psa INT, rows_dwh INT, errors_count INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_run_id    INT;
    v_psa       INT := 0;
    v_dwh       INT := 0;
    v_err_psa   INT := 0;
    v_err_dwh   INT := 0;
    v_error     TEXT;
BEGIN
    v_run_id := etl.start_run(p_batch_id,
                              format('error=%s,load=%s', p_error_handling, p_load_mode));

    BEGIN
        PERFORM * FROM etl.load_to_dwh(p_batch_id, p_error_handling, p_load_mode, v_run_id);

        -- Stage 2 rejects are inserted by the Python PSA loader before the SQL
        -- run_id exists. Attach them to this invocation once the run starts so
        -- record-level audit rows participate in the same hierarchy as DWH rejects.
        UPDATE psa.load_errors AS ple
           SET run_id = v_run_id
         WHERE ple.batch_id = p_batch_id
           AND ple.run_id IS NULL;

        -- Mart is refreshed for every load mode; refresh_dm() reads from the
        -- correct fact source (dwh.orders or the deduplicated partition table).
        PERFORM etl.refresh_dm();
        PERFORM etl.log_stage(v_run_id, p_batch_id, 'dm_refresh',
            (SELECT COUNT(*)::INT FROM dm.fact_orders),
            (SELECT COUNT(*)::INT FROM dm.fact_orders), 0);

        SELECT COUNT(*) INTO v_psa FROM psa.orders_src WHERE batch_id = p_batch_id;
        IF p_load_mode = 'partition_overwrite' THEN
            SELECT COUNT(*) INTO v_dwh FROM dwh.orders_partition WHERE batch_id = p_batch_id;
        ELSE
            SELECT COUNT(*) INTO v_dwh FROM dwh.orders;
        END IF;
        SELECT COUNT(*) INTO v_err_psa FROM psa.load_errors AS ple WHERE ple.run_id = v_run_id;
        SELECT COUNT(*) INTO v_err_dwh FROM dwh.load_errors AS dle WHERE dle.run_id = v_run_id;

        UPDATE etl.run_log AS rl
           SET rows_psa = v_psa,
               rows_dwh = v_dwh,
               errors_count = v_err_psa + v_err_dwh
         WHERE rl.run_id = v_run_id;

        PERFORM etl.finish_run(v_run_id, 'success', NULL);
        outcome := 'success';
    EXCEPTION WHEN OTHERS THEN
        GET STACKED DIAGNOSTICS v_error = MESSAGE_TEXT;
        SELECT COUNT(*) INTO v_psa FROM psa.orders_src WHERE batch_id = p_batch_id;
        PERFORM etl.finish_run(v_run_id, 'failed', v_error);
        outcome := 'failed';
    END;

    run_id := v_run_id;
    rows_psa := v_psa;
    rows_dwh := v_dwh;
    errors_count := v_err_psa + v_err_dwh;
    RETURN NEXT;
END; $$;

-- ============================================================
-- 08_views.sql
-- ============================================================
-- Defect summary view: aggregates psa.load_errors + dwh.load_errors by
-- run, batch, entity, rule, and data-quality dimension.
DROP VIEW IF EXISTS dm.defect_summary CASCADE;
CREATE VIEW dm.defect_summary AS
SELECT
    'psa'::text AS source_layer,
    run_id, batch_id, entity, validation_rule, dq_dimension,
    COUNT(*)::int   AS defect_count,
    MIN(created_at) AS first_seen,
    MAX(created_at) AS last_seen
FROM psa.load_errors
GROUP BY run_id, batch_id, entity, validation_rule, dq_dimension
UNION ALL
SELECT
    'dwh'::text AS source_layer,
    run_id, batch_id, entity, validation_rule, dq_dimension,
    COUNT(*)::int   AS defect_count,
    MIN(created_at) AS first_seen,
    MAX(created_at) AS last_seen
FROM dwh.load_errors
GROUP BY run_id, batch_id, entity, validation_rule, dq_dimension;


-- Data-quality dimension summary: defect counts aggregated by the
-- six-dimension framework label carried in dq_dimension (thesis
-- Section 4.4.6), queryable per run. Complements dm.defect_summary,
-- which aggregates by individual validation rule.
DROP VIEW IF EXISTS dm.dq_dimension_summary CASCADE;
CREATE VIEW dm.dq_dimension_summary AS
SELECT
    'psa'::text AS source_layer,
    run_id, batch_id, dq_dimension,
    COUNT(*)::int AS defect_count
FROM psa.load_errors
GROUP BY run_id, batch_id, dq_dimension
UNION ALL
SELECT
    'dwh'::text AS source_layer,
    run_id, batch_id, dq_dimension,
    COUNT(*)::int AS defect_count
FROM dwh.load_errors
GROUP BY run_id, batch_id, dq_dimension;


-- Convenience KPI views over the mart.
CREATE OR REPLACE VIEW dm.kpi_orders_summary AS
SELECT
    COUNT(*)::int                                   AS order_count,
    COALESCE(SUM(revenue), 0)                       AS revenue_total,
    COALESCE(AVG(unit_price), 0)                    AS avg_unit_price
FROM dm.fact_orders;

