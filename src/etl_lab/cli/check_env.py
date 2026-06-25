"""`etl-check` — verify package install, Python deps, .env, and DB."""
from __future__ import annotations

import importlib.util
import sys

from etl_lab.core.runtime import database_url, load_env, mask_password, get_conn

REQUIRED = ("psycopg2", "dotenv")
REQUIRED_SCHEMAS = ("psa", "dwh", "dm", "etl")


def main() -> int:
    load_env()
    print(f"Python:        {sys.executable}")
    print(f"DATABASE URL:  {mask_password(database_url())}")
    print()

    failed = False
    print("Packages:")
    for name in REQUIRED:
        ok = importlib.util.find_spec(name) is not None
        print(f"  {'OK ' if ok else 'MISS'} {name}")
        failed = failed or not ok
    print()

    if failed:
        print("Install missing dependencies with `pip install -e .`")
        return 1

    try:
        conn = get_conn(connect_timeout=3)
    except Exception as exc:
        print(f"DB:            FAIL ({exc})")
        return 1

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT current_user, current_database()")
            user, db = cur.fetchone()
            print(f"DB:            OK user={user} database={db}")
            cur.execute(
                "SELECT schema_name FROM information_schema.schemata WHERE schema_name = ANY(%s)",
                (list(REQUIRED_SCHEMAS),),
            )
            found = {r[0] for r in cur.fetchall()}
        missing = [s for s in REQUIRED_SCHEMAS if s not in found]
        if missing:
            print(f"Schemas:       MISSING {', '.join(missing)}")
            print("Run `etl-apply-ddl` to install them.")
            return 1
        print(f"Schemas:       OK {', '.join(sorted(found))}")
    finally:
        conn.close()
    print()
    print("Environment ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
