"""Declarative experiment design.

This module is the conceptual centre of the testbed. It describes what is
being varied, which batch workload is used, and how a CSV result row should
be interpreted. The database and file stages execute these cases; they do not
decide the experiment shape.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Iterator, Literal

from etl_lab.config.presets import LOAD_MODE_PRESETS, PRESETS, Preset
from etl_lab.core.dimensions import (
    ErrorHandling,
    LoadMode,
    StagingRetention,
    ValidationPlacement,
)

ScenarioName = Literal["default", "overlap", "non_overlap"]


@dataclass(frozen=True)
class ArchitectureConfig:
    """The four architectural choices varied by the experiment."""

    validation: ValidationPlacement
    psa_mode: StagingRetention
    load_mode: LoadMode
    error_handling: ErrorHandling

    @classmethod
    def from_preset(cls, preset: Preset) -> "ArchitectureConfig":
        return cls(
            validation=preset.validation,
            psa_mode=preset.psa_mode,
            load_mode=preset.load_mode,
            error_handling=preset.error_handling,
        )


@dataclass(frozen=True)
class PhaseDefinition:
    """A thesis phase and the architectural dimension it studies."""

    phase: int
    research_question: str
    dimension: str
    purpose: str
    question: str
    watch: str


@dataclass(frozen=True)
class BatchScenario:
    """The batch workload used for one reportable scenario row."""

    name: ScenarioName
    phase: int
    primary_batch: int
    with_rerun: bool
    label: str

    @property
    def primary_batch_label(self) -> str:
        return f"B{self.primary_batch}"

    @property
    def reporting_unit(self) -> str:
        return f"B1->{self.primary_batch_label}"


@dataclass(frozen=True)
class ExperimentCase:
    """One executable case: architecture plus batch scenario."""

    preset: Preset
    architecture: ArchitectureConfig
    scenario: BatchScenario

    @property
    def code(self) -> str:
        return self.preset.code

    @property
    def role(self) -> str:
        return self.preset.role

    @property
    def phase(self) -> int:
        return self.scenario.phase

    @property
    def dimension_under_study(self) -> str:
        return PHASES[self.phase].dimension

    @property
    def research_question(self) -> str:
        return PHASES[self.phase].research_question


PHASES: dict[int, PhaseDefinition] = {
    1: PhaseDefinition(
        phase=1,
        research_question="RQ1",
        dimension="validation",
        purpose="Compare early and late validation placement.",
        question="Does validating early vs late change what reaches the warehouse?",
        watch=(
            "DWH row counts match either way, but the staging composition differs: "
            "early keeps only screened rows, while late keeps every arrival."
        ),
    ),
    2: PhaseDefinition(
        phase=2,
        research_question="RQ2",
        dimension="psa_mode",
        purpose="Compare persistent and transient staging retention.",
        question="Does keeping vs wiping staging history change the warehouse?",
        watch=(
            "The warehouse is identical; persistent retention holds the cross-batch "
            "PSA history that prior-batch reprocessing and recovery depend on."
        ),
    ),
    3: PhaseDefinition(
        phase=3,
        research_question="RQ3",
        dimension="load_mode",
        purpose="Compare load modes when B2 corrects keys already loaded from B1.",
        question="When B2 corrects keys already in B1, which load mode is safe?",
        watch=(
            "Delete-insert removes prior rows whose corrections are defective; "
            "upsert preserves them; partition-overwrite sidesteps the overlap."
        ),
    ),
    4: PhaseDefinition(
        phase=4,
        research_question="RQ3",
        dimension="load_mode",
        purpose="Compare load modes when B3 contains non-overlapping new keys.",
        question="When B3 adds new keys, do the load modes converge?",
        watch=(
            "The non-overlap workload checks whether the Phase 3 difference comes "
            "from correction overlap rather than from the load-mode labels alone."
        ),
    ),
    5: PhaseDefinition(
        phase=5,
        research_question="RQ4",
        dimension="error_handling",
        purpose="Compare containment, silent drop, and allow-through policies.",
        question="How do contain, drop, and allow-through differ?",
        watch=(
            "Contain logs every rejection; drop rejects silently; allow-through "
            "admits defective rows and inflates the totals."
        ),
    ),
}

DIMENSION_LABELS: dict[str, str] = {
    "validation": "Validation placement",
    "psa_mode": "PSA retention",
    "load_mode": "Load mode",
    "error_handling": "Error handling",
}

DIMENSION_VALUE_LABELS: dict[str, dict[str, str]] = {
    "validation": {
        "early": "Early - validate at integration (Stage 2)",
        "late": "Late - validate at warehouse load (Stage 4)",
    },
    "psa_mode": {
        "persistent": "Persistent - keep staging history across batches",
        "transient": "Transient - wipe staging before each load",
    },
    "load_mode": {
        "upsert": "Upsert - update existing keys in place",
        "delete_insert": "Delete-insert - delete matching keys, then insert",
        "partition_overwrite": "Partition-overwrite - replace the batch partition",
    },
    "error_handling": {
        "contain": "Contain - reject defective rows and log them",
        "drop": "Drop - reject defective rows silently",
        "allow_through": "Allow-through - admit defective rows, flagged",
    },
}

SCENARIO_LABELS: dict[str, str] = {
    "default": "Two-batch run: B1 then B2",
    "overlap": "Correction-overlap: B2 corrects keys already in B1",
    "non_overlap": "Non-overlap: B3 adds entirely new keys",
}

DEFAULT_BATCH_SCENARIO = BatchScenario(
    name="default",
    phase=0,
    primary_batch=2,
    with_rerun=False,
    label="Two-batch run: B1 then B2",
)

LOAD_MODE_BATCH_SCENARIOS: tuple[BatchScenario, ...] = (
    BatchScenario(
        name="overlap",
        phase=3,
        primary_batch=2,
        with_rerun=True,
        label="Correction-overlap run: B1 then B2",
    ),
    BatchScenario(
        name="non_overlap",
        phase=4,
        primary_batch=3,
        with_rerun=True,
        label="Non-overlap run: B1 then B3",
    ),
)


def cases_for_preset(preset: Preset) -> tuple[ExperimentCase, ...]:
    """Return every reportable experiment case produced by one preset."""
    architecture = ArchitectureConfig.from_preset(preset)
    if preset.code in LOAD_MODE_PRESETS:
        scenarios = LOAD_MODE_BATCH_SCENARIOS
    else:
        scenarios = (
            BatchScenario(
                name=DEFAULT_BATCH_SCENARIO.name,
                phase=preset.phase,
                primary_batch=DEFAULT_BATCH_SCENARIO.primary_batch,
                with_rerun=DEFAULT_BATCH_SCENARIO.with_rerun,
                label=DEFAULT_BATCH_SCENARIO.label,
            ),
        )
    return tuple(ExperimentCase(preset, architecture, scenario) for scenario in scenarios)


def iter_cases(presets: Iterable[Preset] = PRESETS) -> Iterator[ExperimentCase]:
    """Yield experiment cases in thesis reporting order."""
    for preset in presets:
        yield from cases_for_preset(preset)
