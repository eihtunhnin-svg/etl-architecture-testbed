import csv
from pathlib import Path

import pytest

from etl_lab.core.dimensions import ErrorHandling, ValidationPlacement
from etl_lab.stages import extract, integrate


@pytest.fixture
def tmp_data(tmp_path: Path):
    raw = tmp_path / "raw"
    integrated = tmp_path / "integrated"
    raw.mkdir(); integrated.mkdir()
    return raw, integrated


def test_late_validation_passes_all_rows_through(tmp_data):
    raw, integrated = tmp_data
    extract.generate(1, seed=42, out_dir=raw)
    result = integrate.build(
        1, ValidationPlacement.LATE, ErrorHandling.CONTAIN,
        raw_dir=raw, out_dir=integrated,
    )
    assert result.rows_integrated == result.rows_raw
    assert result.errors_psa == 0


def test_early_validation_rejects_exactly_the_injected_defects(tmp_data):
    """rejected == injected: the defect ground truth must stay exact."""
    raw, integrated = tmp_data
    extract.generate(1, seed=42, out_dir=raw)
    gen = extract.generate(2, seed=42, out_dir=raw)   # B2 has injected defects
    result = integrate.build(
        2, ValidationPlacement.EARLY, ErrorHandling.CONTAIN,
        raw_dir=raw, out_dir=integrated,
    )
    assert result.errors_psa == gen.defective_orders          # exactly 495
    assert result.rows_integrated == result.rows_raw - gen.defective_orders
    assert (result.out_dir / "errors_psa.csv").exists()


def test_early_drop_silently_excludes(tmp_data):
    raw, integrated = tmp_data
    extract.generate(2, seed=42, out_dir=raw)
    result = integrate.build(
        2, ValidationPlacement.EARLY, ErrorHandling.DROP,
        raw_dir=raw, out_dir=integrated,
    )
    assert result.errors_psa == 0   # drop logs nothing


def test_early_allow_through_bypasses_gate(tmp_data):
    raw, integrated = tmp_data
    extract.generate(2, seed=42, out_dir=raw)
    result = integrate.build(
        2, ValidationPlacement.EARLY, ErrorHandling.ALLOW_THROUGH,
        raw_dir=raw, out_dir=integrated,
    )
    # allow_through disables the Stage 2 gate even under EARLY
    assert result.rows_integrated == result.rows_raw
    assert result.errors_psa == 0


def test_within_batch_duplicate_rejected_as_uniqueness(tmp_data):
    """The uniqueness predicate fires on a handcrafted duplicate.

    The generator never produces within-batch duplicates (asserted in
    test_stages_extract), so this code path is exercised here rather than
    by the sweep.
    """
    raw, integrated = tmp_data
    extract.generate(1, seed=42, out_dir=raw)
    orders = raw / "batch1" / "orders.csv"
    lines = orders.read_text().splitlines()
    orders.write_text("\n".join(lines + [lines[1]]) + "\n")  # re-send first data row
    result = integrate.build(
        1, ValidationPlacement.EARLY, ErrorHandling.CONTAIN,
        raw_dir=raw, out_dir=integrated,
    )
    assert result.rows_raw == 2001
    assert result.rows_integrated == 2000
    assert result.errors_psa == 1
    with (result.out_dir / "errors_psa.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["validation_rule"] == "duplicate order_id in batch"


def test_early_validation_rejects_impossible_calendar_date(tmp_data):
    raw, integrated = tmp_data
    extract.generate(1, seed=42, out_dir=raw)
    orders = raw / "batch1" / "orders.csv"
    rows = list(csv.DictReader(orders.open()))
    rows[0]["order_date"] = "2025-02-31"
    with orders.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    result = integrate.build(
        1, ValidationPlacement.EARLY, ErrorHandling.CONTAIN,
        raw_dir=raw, out_dir=integrated,
    )

    assert result.rows_raw == 2000
    assert result.rows_integrated == 1999
    assert result.errors_psa == 1
    with (result.out_dir / "errors_psa.csv").open() as f:
        errors = list(csv.DictReader(f))
    assert errors[0]["validation_rule"] == "order_date unparseable"


def test_integrated_csv_has_seven_order_columns(tmp_data):
    raw, integrated = tmp_data
    extract.generate(1, seed=42, out_dir=raw)
    result = integrate.build(
        1, ValidationPlacement.LATE, ErrorHandling.CONTAIN,
        raw_dir=raw, out_dir=integrated,
    )
    with (result.out_dir / "orders.csv").open() as f:
        header = next(csv.reader(f))
    assert header == ["order_id", "customer_id", "product_id", "quantity",
                      "unit_price", "order_date", "delivery_date"]
