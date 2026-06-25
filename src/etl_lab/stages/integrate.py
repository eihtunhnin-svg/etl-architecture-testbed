"""Stage 2 — build the integrated CSV from a raw batch.

This is the validation-placement decision point:

  EARLY: full validation predicates applied here; invalid rows are written
         to ``errors_psa.csv`` (under the ``contain`` policy) and excluded
         from the integrated output. Under ``drop`` the rejection happens
         silently; under ``allow_through`` Stage 2 is bypassed entirely.

  LATE:  every raw row is copied through unchanged. Defects propagate to
         PSA and are caught at the Stage 4 DWH load instead.

Output layout::

    data/integrated/batchN/<placement>/
        orders.csv
        customers.csv
        products.csv
        errors_psa.csv      (populated only under early + contain)
        summary.json
"""
from __future__ import annotations

import csv
from datetime import date
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from etl_lab.core.dimensions import ErrorHandling, ValidationPlacement
from etl_lab.core.runtime import INTEGRATED_DIR, RAW_DIR


@dataclass
class IntegratedBatch:
    batch_id: int
    placement: ValidationPlacement
    error_handling: ErrorHandling
    out_dir: Path
    rows_raw: int
    rows_integrated: int
    errors_psa: int


def _ensure_clean(d: Path) -> Path:
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _looks_like_date(s: str) -> bool:
    """Return True if s parses as YYYY-MM-DD with valid components."""
    if not s or not isinstance(s, str):
        return False
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    year = int(s[:4])
    return 1900 <= year <= 2100


def _is_quality_valid(row: dict, customers_by_id: dict, products_by_id: dict) -> tuple[bool, str]:
    """Apply the full quality predicate; return (ok, reason)."""
    try:
        cid = int(row["customer_id"])
    except (ValueError, TypeError):
        return False, "customer_id missing or not numeric"
    try:
        pid = int(row["product_id"])
    except (ValueError, TypeError):
        return False, "product_id missing or not numeric"
    if cid not in customers_by_id:
        return False, "customer not in batch"
    if pid not in products_by_id:
        return False, "product not in batch"
    if customers_by_id[cid].get("active_flag", "true").lower() == "false":
        return False, "customer inactive"
    if products_by_id[pid].get("active_flag", "true").lower() == "false":
        return False, "product inactive"
    try:
        qty = int(row["quantity"])
    except (ValueError, TypeError):
        return False, "quantity missing or not numeric"
    if qty <= 0:
        return False, "quantity <= 0"
    try:
        price = float(row["unit_price"])
    except (ValueError, TypeError):
        return False, "unit_price missing or not numeric"
    if price < 0:
        return False, "unit_price < 0"
    if not _looks_like_date(row.get("order_date", "")):
        return False, "order_date unparseable"
    dd = row.get("delivery_date", "")
    if dd:
        if not _looks_like_date(dd):
            return False, "delivery_date unparseable"
        if dd < row["order_date"]:
            return False, "delivery_date before order_date"
    return True, ""


def build(
    batch_id: int,
    placement: ValidationPlacement,
    error_handling: ErrorHandling,
    *,
    raw_dir: Path | None = None,
    out_dir: Path | None = None,
) -> IntegratedBatch:
    src = (raw_dir or RAW_DIR) / f"batch{batch_id}"
    if not src.is_dir():
        raise FileNotFoundError(f"raw batch not found: {src}")
    dst = _ensure_clean((out_dir or INTEGRATED_DIR) / f"batch{batch_id}" / placement.value)

    # Copy dim files straight through (Stage 2 validates orders only; dim
    # quality issues are caught at the DWH dim load).
    for entity in ("customers", "products"):
        shutil.copyfile(src / f"{entity}.csv", dst / f"{entity}.csv")

    # Read dims into memory for the predicate — CUMULATIVELY across batches
    # 1..batch_id, with later batches overriding earlier ones, mirroring the
    # upsert semantics of the Stage 4 dim load. This keeps the early and late
    # validation gates equivalent in reference scope: under "early", an order
    # in B2 that references a customer delivered in B1 must pass the
    # existence check, exactly as it would at the DWH boundary where
    # dwh.customers already holds B1's upserted rows. Without cumulative scoping the
    # early gate is stricter than the late gate and the two placements stop
    # converging on warehouse contents.
    base = raw_dir or RAW_DIR
    customers_by_id: dict[int, dict] = {}
    products_by_id: dict[int, dict] = {}
    for prior_id in range(1, batch_id + 1):
        prior = base / f"batch{prior_id}"
        if not prior.is_dir():
            continue
        cust_file = prior / "customers.csv"
        if cust_file.exists():
            with cust_file.open() as f:
                for row in csv.DictReader(f):
                    try:
                        customers_by_id[int(row["customer_id"])] = row
                    except (KeyError, ValueError):
                        pass
        prod_file = prior / "products.csv"
        if prod_file.exists():
            with prod_file.open() as f:
                for row in csv.DictReader(f):
                    try:
                        products_by_id[int(row["product_id"])] = row
                    except (KeyError, ValueError):
                        pass

    rows_raw = 0
    rows_int = 0
    errors_psa = 0

    fieldnames_orders = ["order_id", "customer_id", "product_id", "quantity",
                         "unit_price", "order_date", "delivery_date"]
    fieldnames_errors = ["order_id", "validation_rule", "error_message",
                         "customer_id", "product_id", "quantity",
                         "unit_price", "order_date", "delivery_date"]

    with (src / "orders.csv").open() as fin, \
         (dst / "orders.csv").open("w", newline="") as fout, \
         (dst / "errors_psa.csv").open("w", newline="") as ferr:

        rdr = csv.DictReader(fin)
        out_w = csv.DictWriter(fout, fieldnames=fieldnames_orders)
        out_w.writeheader()
        err_w = csv.DictWriter(ferr, fieldnames=fieldnames_errors)
        err_w.writeheader()

        gate_active = (
            placement == ValidationPlacement.EARLY
            and error_handling != ErrorHandling.ALLOW_THROUGH
        )

        # Within-batch uniqueness predicate (DQ dimension: uniqueness).
        # A key counts as seen once it has appeared in the batch, valid or
        # not; later occurrences are duplicates. The synthetic generator
        # never produces within-batch duplicates (uniqueness is guaranteed
        # by construction and asserted by test), so this predicate never
        # fires in the experimental sweep — it exists as the gate-level
        # operationalisation of the sixth DQ dimension and is exercised by
        # unit test. Cross-batch key collisions (B2's corrections) are
        # intentionally NOT rejected here; their semantics belong to the
        # load-mode dimension at Stage 4.
        seen_order_ids: set[str] = set()

        for raw in rdr:
            rows_raw += 1
            if not gate_active:
                # Pass-through: no Stage 2 gating.
                out_w.writerow({k: raw.get(k, "") for k in fieldnames_orders})
                rows_int += 1
                continue

            order_id = raw.get("order_id", "")
            if order_id in seen_order_ids:
                ok, reason = False, "duplicate order_id in batch"
            else:
                seen_order_ids.add(order_id)
                ok, reason = _is_quality_valid(raw, customers_by_id, products_by_id)
            if ok:
                out_w.writerow({k: raw.get(k, "") for k in fieldnames_orders})
                rows_int += 1
            else:
                # Under early + contain we log to errors_psa.csv. Under early +
                # drop we discard silently; the row count still reflects the
                # rejection but no log entry is written.
                if error_handling == ErrorHandling.CONTAIN:
                    err_w.writerow({
                        "order_id":       raw.get("order_id", ""),
                        "validation_rule": reason,
                        "error_message":  reason,
                        "customer_id":    raw.get("customer_id", ""),
                        "product_id":     raw.get("product_id", ""),
                        "quantity":       raw.get("quantity", ""),
                        "unit_price":     raw.get("unit_price", ""),
                        "order_date":     raw.get("order_date", ""),
                        "delivery_date":  raw.get("delivery_date", ""),
                    })
                    errors_psa += 1
                # drop: silent — nothing logged.

    summary = {
        "batch_id":              batch_id,
        "validation_placement":  placement.value,
        "error_handling":        error_handling.value,
        "rows_raw_orders":       rows_raw,
        "rows_integrated_orders": rows_int,
        "errors_psa_rows":       errors_psa,
    }
    (dst / "summary.json").write_text(json.dumps(summary, indent=2))

    return IntegratedBatch(
        batch_id=batch_id, placement=placement, error_handling=error_handling,
        out_dir=dst, rows_raw=rows_raw, rows_integrated=rows_int, errors_psa=errors_psa,
    )
