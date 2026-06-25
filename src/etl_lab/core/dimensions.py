"""The four architectural dimensions varied across the experiment.

Each dimension is an Enum whose ``str`` values match the CLI flag names
and the SQL function arguments. This is the single source of truth: the
sweep runner, CLI flags, SQL parameters, and the preset table all map to
these enums.
"""
from __future__ import annotations

from enum import Enum


class ValidationPlacement(str, Enum):
    EARLY = "early"
    LATE = "late"


class StagingRetention(str, Enum):
    PERSISTENT = "persistent"
    TRANSIENT = "transient"


class LoadMode(str, Enum):
    UPSERT = "upsert"
    DELETE_INSERT = "delete_insert"
    PARTITION_OVERWRITE = "partition_overwrite"


class ErrorHandling(str, Enum):
    CONTAIN = "contain"
    DROP = "drop"
    ALLOW_THROUGH = "allow_through"


# The carry-forward baseline (thesis Section 4.3.5). Dimensions not actively
# varied in a phase are held at these values.
BASELINE_VALIDATION = ValidationPlacement.LATE
BASELINE_RETENTION = StagingRetention.PERSISTENT
BASELINE_LOAD_MODE = LoadMode.UPSERT
BASELINE_ERROR_HANDLING = ErrorHandling.CONTAIN
