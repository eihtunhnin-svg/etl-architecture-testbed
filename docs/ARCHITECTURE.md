# Architecture

## Pipeline shape

Five stages, in order:

```
Stage 1  Raw extract            stages.extract.generate()      -> data/raw/batchN/
Stage 2  Integration            stages.integrate.build()       -> data/integrated/batchN/<placement>/
                                  validation placement decides whether Step 2 filters
Stage 3  PSA load               stages.psa_load.load_batch()   -> psa.*_src tables
Stage 4  DWH load               etl.load_to_dwh()              -> dwh.orders / dwh.orders_partition
                                  late validation gate; error_handling decides logging behaviour;
                                  load_mode decides write semantics
Stage 5  Mart refresh           etl.refresh_dm()               -> dm.* (star schema)
```

All stages emit `etl.stage_audit` rows linked by `run_id`.

## Schemas

- `psa` — staging, source-like. `order_date`/`delivery_date` are `TEXT`
  so malformed strings under late validation can be admitted; the cast
  to `DATE` happens once at Stage 4 via `etl.safe_to_date()`.
- `dwh` — warehouse, validated and typed. `order_date` is `DATE`.
- `dm`  — star schema (dim_customer, dim_product, dim_date, fact_orders)
  plus the `defect_summary`, `dq_dimension_summary`, and
  `kpi_orders_summary` views. `dm.fact_orders.quality_flag` preserves
  allow-through quality flags for downstream filtering.
- `etl` — operational. `run_log`, `stage_audit`, helper functions,
  `load_to_dwh`, `refresh_dm`, `run_pipeline`.

## Instrumentation (6 artefacts)

| Artefact | Purpose |
|---|---|
| `etl.run_log`           | One row per pipeline invocation. |
| `etl.stage_audit`       | One row per stage transition (rows_in/out/rejected). |
| `psa.load_errors`       | Records rejected at Stage 2 (early validation). |
| `dwh.load_errors`       | Records rejected at Stage 4 (late validation). |
| `dm.defect_summary`     | View aggregating both error tables by run/batch/entity/rule/dimension. |
| `dm.dq_dimension_summary`| View aggregating both error tables by data-quality dimension (thesis Section 4.4.6). |

All linked through `run_id`. Three-level audit hierarchy:
invocation -> stage -> record.

`etl.run_pipeline` also records failed invocations in `etl.run_log`
with `outcome = 'failed'` and the SQL error message, so operator-facing
audit state survives invalid configuration or runtime errors.

## Experiment design

The experiment is described before it is executed:

- `core/dimensions.py` defines the four architectural dimensions.
- `config/presets.py` defines the ten named configurations.
- `experiment/design.py` expands presets into reportable experiment
  cases: standard presets produce one `B1->B2` case, while load-mode
  presets produce both `B1->B2` correction-overlap and `B1->B3`
  non-overlap cases.
- `sweep/runner.py` executes those cases against the file and database
  stages.

SQL functions accept dimension values as text arguments; the CLI and UI
pass the Enum values through unchanged.

Carry-forward baseline (Section 4.3.5):

    LATE validation · PERSISTENT staging · UPSERT · CONTAIN

## Idempotency

- DDL files use `CREATE TABLE IF NOT EXISTS`, `CREATE OR REPLACE FUNCTION`,
  and `DROP VIEW IF EXISTS ... CASCADE; CREATE VIEW` for views that
  can change column shape.
- The `etl.run_pipeline` and `etl.load_to_dwh` definitions are
  `DROP FUNCTION IF EXISTS <signature>; CREATE FUNCTION` so reapplying
  the DDL replaces them cleanly even after a signature change.
- `apply_all()` commits per file so a failure in one file does not
  silently roll back earlier successful files.
