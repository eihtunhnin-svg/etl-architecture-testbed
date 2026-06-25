"""Execute declared experiment cases against the ETL pipeline."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterator

from etl_lab.config.presets import Preset
from etl_lab.core.dimensions import ErrorHandling, LoadMode, StagingRetention
from etl_lab.core.runtime import INTEGRATED_DIR, RAW_DIR, get_conn
from etl_lab.db import operations as ops
from etl_lab.experiment.design import ExperimentCase, cases_for_preset
from etl_lab.experiment.results import BatchMetrics, ExperimentResult
from etl_lab.stages import extract, integrate, psa_load

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Per-batch helpers
# ---------------------------------------------------------------------------

def _collect(conn, batch_id: int, load_mode: LoadMode, pipe: dict) -> BatchMetrics:
    bm = BatchMetrics()
    bm.run_id   = pipe["run_id"]
    bm.outcome  = pipe["outcome"]
    bm.psa_rows_batch  = ops.count_psa_orders(conn, batch_id)
    bm.psa_rows_total  = ops.count_psa_orders(conn)
    # DWH-side metrics reflect physical storage: partition_overwrite retains every
    # batch's partition in dwh.orders_partition; other modes hold one row per
    # order_id in dwh.orders. Read the flagged count from the matching table.
    if load_mode == LoadMode.PARTITION_OVERWRITE:
        bm.dwh_rows_total  = ops.count_dwh_partition_orders(conn)
        bm.dwh_quality_flagged_orders = ops.count_flagged_partition_orders(conn)
    else:
        bm.dwh_rows_total  = ops.count_dwh_orders(conn)
        bm.dwh_quality_flagged_orders = ops.count_flagged_orders(conn)
    # The mart/KPI is populated for every load mode (partition rows are deduplicated
    # to the latest batch per order_id in etl.refresh_dm), so the mart-side metrics
    # are read the same way regardless of mode.
    bm.dm_fact_orders  = ops.count_fact_orders(conn)
    bm.dm_quality_flagged_orders = ops.count_flagged_facts(conn)
    bm.psa_load_errors = ops.count_psa_load_errors(conn, run_id=bm.run_id)
    bm.dwh_load_errors = ops.count_dwh_load_errors(conn, run_id=bm.run_id)
    bm.errors_count    = pipe["errors_count"]
    return bm


def _load_and_run(conn, batch_id: int, integrated_dir: Path,
                  error_handling: ErrorHandling, load_mode: LoadMode) -> BatchMetrics:
    psa_load.load_batch(conn, batch_id, integrated_dir)
    pipe = ops.run_pipeline(conn, batch_id, error_handling.value, load_mode.value)
    return _collect(conn, batch_id, load_mode, pipe)


# ---------------------------------------------------------------------------
# Run shapes
# ---------------------------------------------------------------------------

def run_case(case: ExperimentCase, *, seed: int, on_progress=lambda s: None) -> ExperimentResult:
    """Execute one reportable experiment case."""
    preset = case.preset
    scenario = case.scenario
    primary_batch = scenario.primary_batch

    on_progress(f"[{preset.code}/{scenario.name}] reset")
    conn = get_conn()
    try:
        ops.reset_all(conn)

        on_progress(f"[{preset.code}/{scenario.name}] generate B1+B{primary_batch}")
        extract.generate(1, seed=seed, out_dir=RAW_DIR)
        extract.generate(primary_batch, seed=seed, out_dir=RAW_DIR)

        on_progress(f"[{preset.code}/{scenario.name}] integrate")
        b1_int = integrate.build(1, preset.validation, preset.error_handling, out_dir=INTEGRATED_DIR)
        bX_int = integrate.build(primary_batch, preset.validation, preset.error_handling,
                                 out_dir=INTEGRATED_DIR)

        result = ExperimentResult(
            preset=preset.code,
            phase=case.phase,
            scenario=scenario.name,
            reporting_unit=scenario.reporting_unit,
            validation=preset.validation.value, psa_mode=preset.psa_mode.value,
            load_mode=preset.load_mode.value, error_handling=preset.error_handling.value,
            dimension=case.dimension_under_study,
            rq=case.research_question,
            role=preset.role,
        )

        on_progress(f"[{preset.code}/{scenario.name}] B1 PSA + pipeline")
        result.b1 = _load_and_run(conn, 1, b1_int.out_dir, preset.error_handling, preset.load_mode)

        if preset.psa_mode == StagingRetention.TRANSIENT:
            on_progress(f"[{preset.code}/{scenario.name}] truncate PSA (transient)")
            ops.reset_psa(conn)

        on_progress(f"[{preset.code}/{scenario.name}] B{primary_batch} PSA + pipeline")
        result.primary = _load_and_run(conn, primary_batch, bX_int.out_dir,
                                       preset.error_handling, preset.load_mode)

        if scenario.with_rerun:
            on_progress(f"[{preset.code}/{scenario.name}] rerun (idempotency)")
            pipe = ops.run_pipeline(conn, primary_batch,
                                    preset.error_handling.value, preset.load_mode.value)
            result.rerun = _collect(conn, primary_batch, preset.load_mode, pipe)
        return result
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run_preset(preset: Preset, *, seed: int = 42,
               on_progress=lambda s: None) -> Iterator[ExperimentResult]:
    """Yield one or more reportable results for a preset."""
    for case in cases_for_preset(preset):
        yield run_case(case, seed=seed, on_progress=on_progress)
