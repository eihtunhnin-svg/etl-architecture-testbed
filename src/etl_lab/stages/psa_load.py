"""Stage 3 — load the integrated CSVs of one batch into the PSA tables.

Per-row ``INSERT`` for orders (where the order_date/delivery_date text
might be malformed under late validation and we want to preserve the
exact original string).

If the integrated directory carries Stage 2 rejects (``errors_psa.csv``
with data rows — produced under early validation + contain), they are
loaded into ``psa.load_errors`` so the staging layer carries the same
record-level audit trail the thesis instrumentation describes:
Stage 2 rejects in ``psa.load_errors``, Stage 4 rejects in
``dwh.load_errors``.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from psycopg2.extras import execute_values

# Maps a Stage 2 rejection reason to the data-quality dimension of the
# six-dimension framework used by the thesis (Section 4.4.6).
_RULE_TO_DIMENSION = {
    "customer_id missing or not numeric": "completeness",
    "product_id missing or not numeric":  "completeness",
    "customer not in batch":              "consistency",
    "product not in batch":               "consistency",
    "customer inactive":                  "consistency",
    "product inactive":                   "consistency",
    "quantity missing or not numeric":    "completeness",
    "quantity <= 0":                      "accuracy",
    "unit_price missing or not numeric":  "completeness",
    "unit_price < 0":                     "accuracy",
    "order_date unparseable":             "conformity",
    "delivery_date unparseable":          "conformity",
    "delivery_date before order_date":    "timeliness",
    "duplicate order_id in batch":        "uniqueness",
}


def load_batch(conn, batch_id: int, integrated_dir: Path) -> None:
    """Insert the integrated CSVs into psa.*_src, tagging each row with batch_id.

    Rows are inserted in batches with ``execute_values`` (one round trip per
    chunk) instead of one ``INSERT`` per row. This is functionally identical to
    the per-row insert -- the same rows, the same values, and the date columns
    are still written as the exact original text -- but it avoids thousands of
    round trips when the database is remote (e.g. a hosted demo).
    """
    with conn.cursor() as cur:
        # --- customers
        with (integrated_dir / "customers.csv").open() as f:
            rows = [
                (
                    batch_id,
                    _to_int_or_none(row.get("customer_id")),
                    row.get("customer_name") or None,
                    row.get("customer_segment") or None,
                    row.get("country") or None,
                    _to_bool_or_none(row.get("active_flag")),
                )
                for row in csv.DictReader(f)
            ]
        if rows:
            execute_values(
                cur,
                "INSERT INTO psa.customers_src (batch_id, customer_id, customer_name, "
                "customer_segment, country, active_flag) VALUES %s",
                rows, page_size=1000,
            )
        # --- products
        with (integrated_dir / "products.csv").open() as f:
            rows = [
                (
                    batch_id,
                    _to_int_or_none(row.get("product_id")),
                    row.get("product_name") or None,
                    row.get("category") or None,
                    _to_bool_or_none(row.get("active_flag")),
                )
                for row in csv.DictReader(f)
            ]
        if rows:
            execute_values(
                cur,
                "INSERT INTO psa.products_src (batch_id, product_id, product_name, "
                "category, active_flag) VALUES %s",
                rows, page_size=1000,
            )
        # --- orders (order_date / delivery_date kept as text)
        with (integrated_dir / "orders.csv").open() as f:
            rows = [
                (
                    batch_id,
                    _to_int_or_none(row.get("order_id")),
                    _to_int_or_none(row.get("customer_id")),
                    _to_int_or_none(row.get("product_id")),
                    _to_int_or_none(row.get("quantity")),
                    _to_float_or_none(row.get("unit_price")),
                    row.get("order_date") or None,
                    row.get("delivery_date") or None,
                )
                for row in csv.DictReader(f)
            ]
        if rows:
            execute_values(
                cur,
                "INSERT INTO psa.orders_src (batch_id, order_id, customer_id, product_id, "
                "quantity, unit_price, order_date, delivery_date) VALUES %s",
                rows, page_size=1000,
            )
        # --- Stage 2 rejects -> psa.load_errors (early validation + contain)
        errors_file = integrated_dir / "errors_psa.csv"
        if errors_file.exists():
            with errors_file.open() as f:
                erows = [
                    (
                        batch_id,
                        "orders",
                        json.dumps({"order_id": _to_int_or_none(row.get("order_id"))}),
                        row.get("error_message") or row.get("validation_rule", ""),
                        row.get("validation_rule", ""),
                        _RULE_TO_DIMENSION.get(row.get("validation_rule", ""), "accuracy"),
                        json.dumps(row),
                    )
                    for row in csv.DictReader(f)
                ]
            if erows:
                execute_values(
                    cur,
                    "INSERT INTO psa.load_errors (batch_id, entity, row_identifier, "
                    "error_message, validation_rule, dq_dimension, record_payload) VALUES %s",
                    erows, page_size=1000,
                )
    conn.commit()


def _to_int_or_none(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except ValueError:
        return None


def _to_float_or_none(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _to_bool_or_none(v):
    if v is None or v == "":
        return None
    return str(v).lower() in ("true", "t", "1", "yes")
