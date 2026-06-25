from etl_lab.core.dimensions import (
    BASELINE_ERROR_HANDLING,
    BASELINE_LOAD_MODE,
    BASELINE_RETENTION,
    BASELINE_VALIDATION,
    ErrorHandling,
    LoadMode,
    StagingRetention,
    ValidationPlacement,
)


def test_validation_placement_values():
    assert {v.value for v in ValidationPlacement} == {"early", "late"}


def test_retention_values():
    assert {v.value for v in StagingRetention} == {"persistent", "transient"}


def test_load_mode_values():
    assert {v.value for v in LoadMode} == {"upsert", "delete_insert", "partition_overwrite"}


def test_error_handling_values():
    assert {v.value for v in ErrorHandling} == {"contain", "drop", "allow_through"}


def test_baseline_matches_thesis_section_4_3_5():
    assert BASELINE_VALIDATION == ValidationPlacement.LATE
    assert BASELINE_RETENTION == StagingRetention.PERSISTENT
    assert BASELINE_LOAD_MODE == LoadMode.UPSERT
    assert BASELINE_ERROR_HANDLING == ErrorHandling.CONTAIN
