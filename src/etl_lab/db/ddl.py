"""Apply the SQL files in ``etl_lab/db/sql/`` to a live PostgreSQL database.

Per-file commits: a failure in one file does not roll back earlier files,
so a single broken DDL file cannot silently destroy the entire schema state.
"""
from __future__ import annotations

from pathlib import Path

from etl_lab.core.runtime import SQL_DIR, get_conn, load_env

DDL_ORDER = (
    "01_schemas.sql",
    "02_source_tables.sql",
    "03_dwh_tables.sql",
    "04_instrumentation.sql",
    "05_helper_functions.sql",
    "06_dm_tables.sql",
    "07_pipeline_functions.sql",
    "08_views.sql",
)


def apply_all(*, sql_dir: Path = SQL_DIR, on_progress=print) -> None:
    """Apply every DDL file in order; commit per file."""
    load_env()
    conn = get_conn()
    try:
        for name in DDL_ORDER:
            path = sql_dir / name
            sql = path.read_text(encoding="utf-8-sig")
            try:
                with conn.cursor() as cur:
                    cur.execute(sql)
                conn.commit()
                on_progress(f"applied {name}")
            except Exception as exc:
                conn.rollback()
                on_progress(f"FAILED {name}: {exc}")
                raise
    finally:
        conn.close()
