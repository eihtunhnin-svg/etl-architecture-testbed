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
