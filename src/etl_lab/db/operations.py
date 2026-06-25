"""Thin wrappers around the SQL functions defined in ``07_pipeline_functions.sql``.

All functions take a live psycopg2 connection. Each is one statement so
the call sites stay declarative and easy to test.
"""
from __future__ import annotations

from typing import Optional


def reset_all(conn) -> None:
    with conn.cursor() as cur:
        cur.execute("SELECT etl.reset_all()")
    conn.commit()


def reset_psa(conn) -> None:
    with conn.cursor() as cur:
        cur.execute("SELECT etl.reset_psa()")
    conn.commit()


def run_pipeline(conn, batch_id: int, error_handling: str, load_mode: str) -> dict:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT run_id, outcome, rows_psa, rows_dwh, errors_count "
            "FROM etl.run_pipeline(%s::int, %s::text, %s::text)",
            (batch_id, error_handling, load_mode),
        )
        row = cur.fetchone()
    conn.commit()
    return {
        "run_id":       row[0],
        "outcome":      row[1],
        "rows_psa":     row[2],
        "rows_dwh":     row[3],
        "errors_count": row[4],
    }


def count(conn, sql: str, params: tuple = ()) -> int:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        result = cur.fetchone()
    return int(result[0]) if result else 0


def count_psa_orders(conn, batch_id: Optional[int] = None) -> int:
    if batch_id is None:
        return count(conn, "SELECT COUNT(*) FROM psa.orders_src")
    return count(conn, "SELECT COUNT(*) FROM psa.orders_src WHERE batch_id = %s", (batch_id,))


def count_dwh_orders(conn) -> int:
    return count(conn, "SELECT COUNT(*) FROM dwh.orders")


def count_dwh_partition_orders(conn, batch_id: Optional[int] = None) -> int:
    if batch_id is None:
        return count(conn, "SELECT COUNT(*) FROM dwh.orders_partition")
    return count(conn,
                 "SELECT COUNT(*) FROM dwh.orders_partition WHERE batch_id = %s",
                 (batch_id,))


def count_psa_load_errors(conn, batch_id: Optional[int] = None,
                          run_id: Optional[int] = None) -> int:
    if run_id is not None:
        return count(conn, "SELECT COUNT(*) FROM psa.load_errors WHERE run_id = %s", (run_id,))
    if batch_id is None:
        return count(conn, "SELECT COUNT(*) FROM psa.load_errors")
    return count(conn, "SELECT COUNT(*) FROM psa.load_errors WHERE batch_id = %s", (batch_id,))


def count_dwh_load_errors(conn, batch_id: Optional[int] = None,
                          run_id: Optional[int] = None) -> int:
    if run_id is not None:
        return count(conn, "SELECT COUNT(*) FROM dwh.load_errors WHERE run_id = %s", (run_id,))
    if batch_id is None:
        return count(conn, "SELECT COUNT(*) FROM dwh.load_errors")
    return count(conn, "SELECT COUNT(*) FROM dwh.load_errors WHERE batch_id = %s", (batch_id,))


def count_fact_orders(conn) -> int:
    return count(conn, "SELECT COUNT(*) FROM dm.fact_orders")


# ---------------------------------------------------------------------------
# Observability / audit reads (used by the Streamlit UI). All read-only.
# ---------------------------------------------------------------------------

def fetch_all(conn, sql: str, params: tuple = ()) -> list[dict]:
    """Run a SELECT and return a list of column-keyed dicts."""
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
    return [dict(zip(cols, r)) for r in rows]


def fetch_run_log(conn) -> list[dict]:
    """Invocation-level audit: one row per pipeline run (incl. failed runs)."""
    return fetch_all(conn,
        "SELECT run_id, batch_id, scenario, outcome, rows_psa, rows_dwh, "
        "errors_count, error_message FROM etl.run_log ORDER BY run_id")


def fetch_stage_audit(conn) -> list[dict]:
    """Stage-level audit: rows in / out / rejected per stage transition."""
    return fetch_all(conn,
        "SELECT run_id, batch_id, stage_name, rows_in, rows_out, rows_rejected "
        "FROM etl.stage_audit ORDER BY audit_id")


def fetch_load_errors(conn, layer: str) -> list[dict]:
    """Record-level audit: the rejected rows themselves. layer = 'psa'|'dwh'."""
    schema = "psa" if layer == "psa" else "dwh"
    return fetch_all(conn,
        f"SELECT run_id, batch_id, entity, validation_rule, dq_dimension, error_message, "
        f"record_payload FROM {schema}.load_errors "
        f"ORDER BY run_id, batch_id, dq_dimension, validation_rule")


def fetch_dq_dimension_summary(conn) -> list[dict]:
    """Defect counts aggregated by the six-dimension DQ framework."""
    return fetch_all(conn,
        "SELECT source_layer, run_id, batch_id, dq_dimension, defect_count "
        "FROM dm.dq_dimension_summary ORDER BY source_layer, run_id, batch_id, dq_dimension")


def fetch_flagged_orders(conn, limit: int = 25) -> list[dict]:
    """Admitted-but-defective warehouse rows (allow-through relocated evidence)."""
    return fetch_all(conn,
        "SELECT order_id, quality_flag, customer_id, product_id, quantity, unit_price "
        "FROM dwh.orders WHERE quality_flag IS NOT NULL "
        "ORDER BY order_id LIMIT %s", (limit,))


def count_flagged_orders(conn) -> int:
    return count(conn, "SELECT COUNT(*) FROM dwh.orders WHERE quality_flag IS NOT NULL")


def count_flagged_partition_orders(conn) -> int:
    # Flagged rows held in the partition table (partition_overwrite stores here,
    # not in dwh.orders). Mirrors count_dwh_partition_orders for the flagged metric.
    return count(conn, "SELECT COUNT(*) FROM dwh.orders_partition WHERE quality_flag IS NOT NULL")


def count_flagged_facts(conn) -> int:
    return count(conn, "SELECT COUNT(*) FROM dm.fact_orders WHERE quality_flag IS NOT NULL")


def fetch_quality_flag_summary(conn) -> list[dict]:
    """Flagged admitted rows grouped by layer and data-quality dimension."""
    return fetch_all(conn,
        "SELECT 'dwh' AS layer, quality_flag, COUNT(*)::int AS row_count "
        "FROM dwh.orders WHERE quality_flag IS NOT NULL GROUP BY quality_flag "
        "UNION ALL "
        "SELECT 'dm' AS layer, quality_flag, COUNT(*)::int AS row_count "
        "FROM dm.fact_orders WHERE quality_flag IS NOT NULL GROUP BY quality_flag "
        "ORDER BY layer, quality_flag")
