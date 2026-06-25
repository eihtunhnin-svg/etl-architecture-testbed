from etl_lab.config.presets import PRESETS, get
from etl_lab.experiment.design import (
    DIMENSION_LABELS,
    DIMENSION_VALUE_LABELS,
    PHASES,
    SCENARIO_LABELS,
    cases_for_preset,
    iter_cases,
)


def test_phase_definitions_cover_thesis_phases():
    assert set(PHASES) == {1, 2, 3, 4, 5}
    assert PHASES[1].dimension == "validation"
    assert PHASES[2].dimension == "psa_mode"
    assert PHASES[3].dimension == "load_mode"
    assert PHASES[4].dimension == "load_mode"
    assert PHASES[5].dimension == "error_handling"
    assert PHASES[4].research_question == "RQ3"
    assert PHASES[4].question
    assert PHASES[4].watch


def test_shared_labels_cover_every_dimension_value():
    assert set(DIMENSION_LABELS) == {
        "validation",
        "psa_mode",
        "load_mode",
        "error_handling",
    }
    assert set(DIMENSION_VALUE_LABELS["validation"]) == {"early", "late"}
    assert set(DIMENSION_VALUE_LABELS["psa_mode"]) == {"persistent", "transient"}
    assert set(DIMENSION_VALUE_LABELS["load_mode"]) == {
        "upsert",
        "delete_insert",
        "partition_overwrite",
    }
    assert set(DIMENSION_VALUE_LABELS["error_handling"]) == {
        "contain",
        "drop",
        "allow_through",
    }
    assert set(SCENARIO_LABELS) == {"default", "overlap", "non_overlap"}


def test_standard_preset_produces_one_default_case():
    (case,) = cases_for_preset(get("P1"))

    assert case.code == "P1"
    assert case.phase == 1
    assert case.scenario.name == "default"
    assert case.scenario.primary_batch == 2
    assert case.scenario.reporting_unit == "B1->B2"
    assert case.scenario.with_rerun is False
    assert case.dimension_under_study == "validation"


def test_load_mode_preset_produces_overlap_and_non_overlap_cases():
    cases = cases_for_preset(get("P5"))

    assert [case.phase for case in cases] == [3, 4]
    assert [case.scenario.name for case in cases] == ["overlap", "non_overlap"]
    assert [case.scenario.reporting_unit for case in cases] == ["B1->B2", "B1->B3"]
    assert [case.scenario.with_rerun for case in cases] == [True, True]
    assert {case.dimension_under_study for case in cases} == {"load_mode"}


def test_iter_cases_matches_reporting_rows():
    cases = list(iter_cases(PRESETS))

    assert len(cases) == 13
    assert [case.code for case in cases[:4]] == ["P1", "P2", "P3", "P4"]
    assert [(case.code, case.phase) for case in cases[4:10]] == [
        ("P5", 3),
        ("P5", 4),
        ("P6", 3),
        ("P6", 4),
        ("P7", 3),
        ("P7", 4),
    ]
