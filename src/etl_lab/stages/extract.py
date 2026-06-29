"""Stage 1 — generate the raw extract for one batch.

Three batches matching thesis Section 4.4 and the seminar deck:

  B1 (clean baseline)        2,000 orders, no defects
  B2 (correction-overlap)    2,200 orders, ~18% order-id overlap with B1
                             (corrections), ~22.5% injected defects
  B3 (non-overlap)           2,000 orders, disjoint order-id range,
                             ~5% defects

Design invariants the experiment depends on:

* **B1 is genuinely clean.** Non-defective rows reference only ACTIVE
  customers/products, so the only rows any validation gate rejects are
  the intentionally injected defects. This keeps the defect ground truth
  exact: rejected == injected.
* **Activity is deterministic by id** (``id % 20 == 0`` -> inactive,
  i.e. 5%), so any batch can know another batch's inactive ids without
  replaying its RNG. The inactive-entity defect category draws from this
  set, guaranteeing the defect actually fires.
* **B2's overlap is order-id reuse (corrections).** ~18% of B2's order
  ids are sampled from B1's id range; these model corrections to prior
  orders. The remaining ids are fresh. This is what makes load-mode
  behaviour diverge under correction-overlap (RQ3): a defective
  correction takes the prior valid row with it under delete_insert but
  not under upsert.
* **Deterministic given a seed.** Same seed -> byte-identical CSVs.
"""
from __future__ import annotations

import csv
import json
import random
from dataclasses import dataclass
from pathlib import Path

from etl_lab.core.runtime import RAW_DIR

DEFAULT_SEED = 42

# Batch shapes. order_id ranges: B1 = 1..2000; B2 = 396 corrections from
# B1's range + 1804 fresh ids from 2201; B3 = 4401..6400 (fully disjoint).
BATCH_SHAPES: dict[int, dict] = {
    1: {"orders": 2000, "customers": 500, "products": 200,
        "defect_rate": 0.0,   "cust_start": 1,    "prod_start": 1,
        "order_start": 1,     "correction_rate": 0.0},
    2: {"orders": 2200, "customers": 520, "products": 210,
        "defect_rate": 0.225, "cust_start": 1801, "prod_start": 1801,
        "order_start": 2201,  "correction_rate": 0.18},
    3: {"orders": 2000, "customers": 500, "products": 200,
        "defect_rate": 0.05,  "cust_start": 6001, "prod_start": 6001,
        "order_start": 4401,  "correction_rate": 0.0},
}

# B1's order-id range, used to draw correction ids for B2.
_B1_ORDER_IDS = range(1, 2001)

# Defect rules (thesis Table 4.1 / seminar deck slide 25), keyed by the
# rng.randint(1, 6) draw in the generation loop. Each synthetic defect is one
# representative rule for a DQ category; the generator does not try to exhaust
# every possible field-level violation in that category.
DEFECT_RULES = {
    1: {
        "category": "missing_required_value",
        "field": "quantity",
        "validation_rule": "quantity missing or not numeric",
    },
    2: {
        "category": "invalid_date_format",
        "field": "order_date",
        "validation_rule": "order_date unparseable",
    },
    3: {
        "category": "domain_range_violation",
        "field": "quantity",
        "validation_rule": "quantity <= 0",
    },
    4: {
        "category": "inactive_entity_reference",
        "field": "customer_id",
        "validation_rule": "customer inactive",
    },
    5: {
        "category": "cross_field_rule_violation",
        "field": "delivery_date",
        "validation_rule": "delivery_date before order_date",
    },
    6: {
        "category": "referential_integrity_violation",
        "field": "customer_id",
        "validation_rule": "customer not in batch",
    },
}

DEFECT_CATEGORIES = {key: value["category"] for key, value in DEFECT_RULES.items()}


def is_active(entity_id: int) -> bool:
    """Deterministic activity rule: every 20th id is inactive (5%)."""
    return entity_id % 20 != 0


@dataclass
class RawBatch:
    batch_id: int
    out_dir: Path
    rows_orders: int
    rows_customers: int
    rows_products: int
    defective_orders: int
    correction_orders: int


def _ensure_dir(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


def _seg(rng: random.Random) -> str:
    return rng.choice(["retail", "wholesale", "enterprise", "smb"])


def _country(rng: random.Random) -> str:
    return rng.choice(["DE", "FR", "IT", "ES", "NL", "AT", "BE", "PL"])


def _category(rng: random.Random) -> str:
    return rng.choice(["electronics", "apparel", "books", "home", "garden", "sports"])


def generate(batch_id: int, *, seed: int = DEFAULT_SEED, out_dir: Path | None = None) -> RawBatch:
    """Generate the raw CSVs for ``batch_id`` plus generation_stats.json."""
    if batch_id not in BATCH_SHAPES:
        raise ValueError(f"unknown batch_id: {batch_id}")
    shape = BATCH_SHAPES[batch_id]

    rng = random.Random(seed + batch_id * 1000)
    target = _ensure_dir((out_dir or RAW_DIR) / f"batch{batch_id}")

    # --- customers (deterministic activity by id)
    cust_ids = list(range(shape["cust_start"], shape["cust_start"] + shape["customers"]))
    with (target / "customers.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["customer_id", "customer_name", "customer_segment", "country", "active_flag"])
        for cid in cust_ids:
            w.writerow([cid, f"Customer {cid}", _seg(rng), _country(rng), str(is_active(cid)).lower()])

    # --- products
    prod_ids = list(range(shape["prod_start"], shape["prod_start"] + shape["products"]))
    with (target / "products.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["product_id", "product_name", "category", "active_flag"])
        for pid in prod_ids:
            w.writerow([pid, f"Product {pid}", _category(rng), str(is_active(pid)).lower()])

    active_custs   = [c for c in cust_ids if is_active(c)]
    inactive_custs = [c for c in cust_ids if not is_active(c)]
    active_prods   = [p for p in prod_ids if is_active(p)]

    # --- order-id plan: corrections (reused B1 ids) first, then fresh ids.
    n_orders = shape["orders"]
    n_corrections = int(round(n_orders * shape["correction_rate"]))
    correction_ids = sorted(rng.sample(list(_B1_ORDER_IDS), n_corrections)) if n_corrections else []
    fresh_ids = list(range(shape["order_start"], shape["order_start"] + (n_orders - n_corrections)))
    order_ids = correction_ids + fresh_ids

    # --- defect plan: one defect per defective row, type guaranteed to fail
    # the quality gate so that rejected == injected exactly.
    n_defective = int(round(n_orders * shape["defect_rate"]))
    defective_idx = set(rng.sample(range(n_orders), n_defective)) if n_defective else set()

    # Ground-truth defect log: which category hit which order_id. Counting
    # reuses the rng.randint draw below, so the RNG stream (and therefore the
    # generated data) is byte-identical with or without the log.
    defect_counts: dict[str, int] = {name: 0 for name in DEFECT_CATEGORIES.values()}
    defect_rows: list[dict] = []

    with (target / "orders.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["order_id", "customer_id", "product_id", "quantity",
                    "unit_price", "order_date", "delivery_date"])
        for i, order_id in enumerate(order_ids):
            cust = rng.choice(active_custs)
            prod = rng.choice(active_prods)
            qty: int | str = rng.randint(1, 10)
            price = round(rng.uniform(5.0, 250.0), 2)
            year = 2024 + rng.randint(0, 1)
            month = rng.randint(1, 12)
            day = rng.randint(1, 28)
            order_date = f"{year}-{month:02d}-{day:02d}"
            delivery_date = ""
            if rng.random() < 0.3:
                d2 = min(day + rng.randint(0, 14), 28)
                delivery_date = f"{year}-{month:02d}-{d2:02d}"

            if i in defective_idx:
                defect = rng.randint(1, 6)
                rule = DEFECT_RULES[defect]
                category = rule["category"]
                defect_counts[category] += 1
                defect_rows.append({
                    "order_id": order_id,
                    "category": category,
                    "field": rule["field"],
                    "validation_rule": rule["validation_rule"],
                })
                if defect == 1:    # missing required value (Completeness)
                    qty = ""
                elif defect == 2:  # invalid date format (Conformity)
                    order_date = "31-INVALID-2025"
                elif defect == 3:  # domain range violation (Accuracy)
                    qty = -rng.randint(1, 10)
                elif defect == 4:  # inactive-entity reference (Consistency)
                    cust = rng.choice(inactive_custs)
                elif defect == 5:  # cross-field rule: delivery before order (Timeliness)
                    # Guarantee delivery < order even when the order falls on
                    # the 1st (otherwise max(1, day-5) == day and the defect
                    # silently becomes a valid row, breaking rejected==injected).
                    if day == 1:
                        day = 2
                        order_date = f"{year}-{month:02d}-{day:02d}"
                    delivery_date = f"{year}-{month:02d}-{day - 1:02d}"
                else:              # referential-integrity violation (Consistency)
                    cust = 99999999

            w.writerow([order_id, cust, prod, qty, price, order_date, delivery_date])

    stats = {
        "batch_id":           batch_id,
        "seed":               seed,
        "rows_orders":        n_orders,
        "rows_customers":     shape["customers"],
        "rows_products":      shape["products"],
        "defective_orders":   n_defective,
        "correction_orders":  n_corrections,
        "order_id_start":     shape["order_start"],
        "fresh_order_id_start": shape["order_start"],
        "order_id_min":       min(order_ids),
        "order_id_max":       max(order_ids),
        "defect_counts":      {k: v for k, v in defect_counts.items() if v},
        "defect_rows":        defect_rows,
    }
    (target / "generation_stats.json").write_text(json.dumps(stats, indent=2))

    return RawBatch(
        batch_id=batch_id, out_dir=target,
        rows_orders=n_orders, rows_customers=shape["customers"],
        rows_products=shape["products"], defective_orders=n_defective,
        correction_orders=n_corrections,
    )
