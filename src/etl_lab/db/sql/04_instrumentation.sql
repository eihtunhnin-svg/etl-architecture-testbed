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
