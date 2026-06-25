"""The ten configuration presets (P1–P10) — five experimental phases.

| Phase | Presets         | Dimension under study              | Batches |
|-------|-----------------|------------------------------------|---------|
| 1     | P1, P2          | Validation placement (RQ1)         | B1 + B2 |
| 2     | P3, P4          | PSA retention (RQ2)                | B1 + B2 |
| 3     | P5, P6, P7      | Load mode under overlap (RQ3)      | B1 + B2 |
| 4     | P5, P6, P7      | Load mode under non-overlap (RQ3)  | B1 + B3 |
| 5     | P8, P9, P10     | Error-handling policy (RQ4)        | B1 + B2 |

Phases 3 and 4 reuse the same three presets: the runner executes each
load-mode preset twice — once against a correction-overlap workload
(B1 → B2, phase 3 in the CSV scenario column) and once against a
non-overlap workload (B1 → B3). Phase 4 therefore has no dedicated
preset codes of its own.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from etl_lab.core.dimensions import (
    ErrorHandling,
    LoadMode,
    StagingRetention,
    ValidationPlacement,
)


@dataclass(frozen=True)
class Preset:
    code: str                            # "P1" ... "P10"
    phase: int                           # 1..5 (Phase 4 reuses the Phase-3 presets)
    validation: ValidationPlacement
    psa_mode: StagingRetention
    load_mode: LoadMode
    error_handling: ErrorHandling
    role: str                            # human-readable label


def _v(v): return ValidationPlacement(v)
def _s(v): return StagingRetention(v)
def _l(v): return LoadMode(v)
def _e(v): return ErrorHandling(v)


PRESETS: tuple[Preset, ...] = (
    # Phase 1 — Validation placement (RQ1)
    Preset("P1",  1, _v("late"),  _s("persistent"), _l("upsert"),              _e("contain"),       "Baseline anchor"),
    Preset("P2",  1, _v("early"), _s("persistent"), _l("upsert"),              _e("contain"),       "Validation variant"),
    # Phase 2 — PSA retention (RQ2)
    Preset("P3",  2, _v("late"),  _s("persistent"), _l("upsert"),              _e("contain"),       "PSA-retention anchor"),
    Preset("P4",  2, _v("late"),  _s("transient"),  _l("upsert"),              _e("contain"),       "PSA-retention variant"),
    # Phase 3 — Load mode under correction-overlap (RQ3)
    # Phase 4 — Load mode under non-overlap (same presets, B3 substituted for B2)
    Preset("P5",  3, _v("late"),  _s("persistent"), _l("upsert"),              _e("contain"),       "Load-mode anchor"),
    Preset("P6",  3, _v("late"),  _s("persistent"), _l("delete_insert"),       _e("contain"),       "Load-mode variant"),
    Preset("P7",  3, _v("late"),  _s("persistent"), _l("partition_overwrite"), _e("contain"),       "Load-mode variant"),
    # Phase 5 — Error-handling policy (RQ4)
    Preset("P8",  5, _v("late"),  _s("persistent"), _l("upsert"),              _e("contain"),       "Error-handling anchor"),
    Preset("P9",  5, _v("late"),  _s("persistent"), _l("upsert"),              _e("drop"),          "Error-handling variant"),
    Preset("P10", 5, _v("late"),  _s("persistent"), _l("upsert"),              _e("allow_through"), "Error-handling variant"),
)


PRESETS_BY_CODE: Mapping[str, Preset] = {p.code: p for p in PRESETS}

# Phase 3/4 load-mode presets. The runner produces two CSV rows per code:
# one for the overlap scenario (B1 -> B2) and one for the non-overlap
# scenario (B1 -> B3).
LOAD_MODE_PRESETS: frozenset[str] = frozenset({"P5", "P6", "P7"})


def get(code: str) -> Preset:
    return PRESETS_BY_CODE[code]
