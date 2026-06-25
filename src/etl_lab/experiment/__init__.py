"""Experiment model for the thesis ETL testbed."""

from etl_lab.experiment.design import (
    ArchitectureConfig,
    BatchScenario,
    DIMENSION_LABELS,
    DIMENSION_VALUE_LABELS,
    ExperimentCase,
    PHASES,
    PhaseDefinition,
    SCENARIO_LABELS,
    cases_for_preset,
    iter_cases,
)
from etl_lab.experiment.results import BatchMetrics, ExperimentResult, result_as_flat_dict

__all__ = [
    "ArchitectureConfig",
    "BatchMetrics",
    "BatchScenario",
    "DIMENSION_LABELS",
    "DIMENSION_VALUE_LABELS",
    "ExperimentResult",
    "ExperimentCase",
    "PHASES",
    "PhaseDefinition",
    "SCENARIO_LABELS",
    "cases_for_preset",
    "iter_cases",
    "result_as_flat_dict",
]
