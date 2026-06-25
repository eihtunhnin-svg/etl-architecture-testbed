import csv
import json
from pathlib import Path

import pytest

from etl_lab.stages import extract


@pytest.fixture
def out_dir(tmp_path: Path):
    return tmp_path


def test_generate_b1_clean_baseline(out_dir):
    result = extract.generate(1, seed=42, out_dir=out_dir)
    assert result.batch_id == 1
    assert result.rows_orders == 2000
    assert result.defective_orders == 0          # B1 is clean baseline
    assert result.correction_orders == 0
    assert (result.out_dir / "orders.csv").exists()
    assert (result.out_dir / "customers.csv").exists()
    assert (result.out_dir / "products.csv").exists()
    stats = json.loads((result.out_dir / "generation_stats.json").read_text())
    assert stats["batch_id"] == 1
    assert stats["defective_orders"] == 0


def test_b1_clean_rows_reference_only_active_entities(out_dir):
    """The defect ground truth depends on clean rows never failing any gate."""
    result = extract.generate(1, seed=42, out_dir=out_dir)
    with (result.out_dir / "orders.csv").open() as f:
        for row in csv.DictReader(f):
            cust = int(row["customer_id"])
            prod = int(row["product_id"])
            assert extract.is_active(cust), f"B1 order references inactive customer {cust}"
            assert extract.is_active(prod), f"B1 order references inactive product {prod}"


def test_generate_b2_has_defects_and_corrections(out_dir):
    result = extract.generate(2, seed=42, out_dir=out_dir)
    assert result.rows_orders == 2200
    # 22.5% defect rate -> 495 defective rows
    assert result.defective_orders == int(round(2200 * 0.225))
    # ~18% order-id overlap with B1 (corrections)
    assert result.correction_orders == int(round(2200 * 0.18))
    # Correction ids are inside B1's range; fresh ids are outside it
    with (result.out_dir / "orders.csv").open() as f:
        order_ids = [int(row["order_id"]) for row in csv.DictReader(f)]
    in_b1_range = [i for i in order_ids if 1 <= i <= 2000]
    assert len(in_b1_range) == result.correction_orders
    assert len(set(order_ids)) == len(order_ids), "order ids must be unique within a batch"

    stats = json.loads((result.out_dir / "generation_stats.json").read_text())
    assert stats["fresh_order_id_start"] == 2201
    assert stats["order_id_min"] == min(order_ids)
    assert stats["order_id_max"] == max(order_ids)


def test_generate_b3_disjoint_key_range(out_dir):
    result = extract.generate(3, seed=42, out_dir=out_dir)
    assert result.rows_orders == 2000
    assert result.correction_orders == 0
    stats = json.loads((result.out_dir / "generation_stats.json").read_text())
    assert stats["order_id_start"] == 4401
    with (result.out_dir / "orders.csv").open() as f:
        order_ids = [int(row["order_id"]) for row in csv.DictReader(f)]
    assert min(order_ids) >= 4401, "B3 order ids must be disjoint from B1/B2"


def test_activity_rule_is_five_percent():
    inactive = [i for i in range(1, 501) if not extract.is_active(i)]
    assert len(inactive) == 25  # 5% of 500
    assert all(i % 20 == 0 for i in inactive)


def test_defect_log_matches_ground_truth(out_dir):
    """generation_stats.json must carry per-category counts and per-row tags."""
    result = extract.generate(2, seed=42, out_dir=out_dir)
    stats = json.loads((result.out_dir / "generation_stats.json").read_text())
    assert sum(stats["defect_counts"].values()) == result.defective_orders
    assert len(stats["defect_rows"]) == result.defective_orders
    assert set(stats["defect_counts"]) <= set(extract.DEFECT_CATEGORIES.values())
    assert {"order_id", "category", "field", "validation_rule"} <= set(stats["defect_rows"][0])
    assert {row["validation_rule"] for row in stats["defect_rows"]} == {
        "quantity missing or not numeric",
        "order_date unparseable",
        "quantity <= 0",
        "customer inactive",
        "delivery_date before order_date",
        "customer not in batch",
    }
    clean = extract.generate(1, seed=42, out_dir=out_dir / "clean")
    cstats = json.loads((clean.out_dir / "generation_stats.json").read_text())
    assert cstats["defect_counts"] == {}
    assert cstats["defect_rows"] == []


def test_unknown_batch_raises(out_dir):
    with pytest.raises(ValueError):
        extract.generate(99, seed=42, out_dir=out_dir)


def test_deterministic_with_same_seed(out_dir):
    a = extract.generate(2, seed=42, out_dir=out_dir / "a")
    b = extract.generate(2, seed=42, out_dir=out_dir / "b")
    assert (a.out_dir / "orders.csv").read_text() == (b.out_dir / "orders.csv").read_text()
