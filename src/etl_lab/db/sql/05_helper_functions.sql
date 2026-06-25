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
