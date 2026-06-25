from etl_lab.experiment.results import BatchMetrics, ExperimentResult, result_as_flat_dict


def test_result_as_flat_dict_uses_stable_reporting_columns():
    result = ExperimentResult(
        preset="P5",
        phase=4,
        scenario="non_overlap",
        reporting_unit="B1->B3",
        validation="late",
        psa_mode="persistent",
        load_mode="upsert",
        error_handling="contain",
        dimension="load_mode",
        rq="RQ3",
        role="Load-mode anchor",
        b1=BatchMetrics(run_id=1, dwh_rows_total=100),
        primary=BatchMetrics(run_id=2, dwh_rows_total=200),
        rerun=BatchMetrics(run_id=3, dwh_rows_total=200),
    )

    row = result_as_flat_dict(result)

    assert row["preset"] == "P5"
    assert row["phase"] == 4
    assert row["scenario"] == "non_overlap"
    assert row["reporting_unit"] == "B1->B3"
    assert row["dimension"] == "load_mode"
    assert row["rq"] == "RQ3"
    assert row["b1_run_id"] == 1
    assert row["primary_dwh_rows_total"] == 200
    assert row["rerun_dwh_rows_total"] == 200
