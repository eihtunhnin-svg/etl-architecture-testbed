"""`etl-apply-ddl` — apply every SQL file in db/sql/ to the live database."""
from __future__ import annotations

from etl_lab.db.ddl import apply_all


def main() -> int:
    apply_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
