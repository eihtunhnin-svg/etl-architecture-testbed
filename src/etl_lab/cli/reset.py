"""`etl-reset` — truncate every data + audit table in the live database."""
from __future__ import annotations

from etl_lab.core.runtime import get_conn, load_env
from etl_lab.db.operations import reset_all


def main() -> int:
    load_env()
    conn = get_conn()
    try:
        reset_all(conn)
        print("reset complete.")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
