"""Result objects emitted by experiment executions."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class BatchMetrics:
    run_id: int | None = None
    outcome: str = ""
    psa_rows_batch: int = 0
    psa_rows_total: int = 0
    dwh_rows_total: int = 0
    psa_load_errors: int = 0
    dwh_load_errors: int = 0
    dm_fact_orders: int = 0
    dwh_quality_flagged_orders: int = 0
    dm_quality_flagged_orders: int = 0
    errors_count: int = 0


@dataclass
class ExperimentResult:
    preset: str
    phase: int
    scenario: str
    reporting_unit: str
    validation: str
    psa_mode: str
    load_mode: str
    error_handling: str
    dimension: str
    rq: str
    role: str
    b1: BatchMetrics = field(default_factory=BatchMetrics)
    primary: BatchMetrics = field(default_factory=BatchMetrics)
    rerun: BatchMetrics = field(default_factory=BatchMetrics)


def result_as_flat_dict(result: ExperimentResult) -> dict[str, Any]:
    """Flatten a result to the stable CSV schema."""
    row: dict[str, Any] = {
        "preset": result.preset,
        "phase": result.phase,
        "scenario": result.scenario,
        "reporting_unit": result.reporting_unit,
        "validation": result.validation,
        "psa_mode": result.psa_mode,
        "load_mode": result.load_mode,
        "error_handling": result.error_handling,
        "dimension": result.dimension,
        "rq": result.rq,
        "role": result.role,
    }
    for prefix, metrics in (
        ("b1", result.b1),
        ("primary", result.primary),
        ("rerun", result.rerun),
    ):
        for key, value in asdict(metrics).items():
            row[f"{prefix}_{key}"] = value
    return row
