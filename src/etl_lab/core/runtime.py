"""Runtime helpers: package paths, env loading, DB connection factory.

All other modules import from here so that DB connection details and
filesystem layout have a single source of truth.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional


def _package_root() -> Path:
    """Return the directory that contains the ``etl_lab`` package."""
    return Path(__file__).resolve().parent.parent


def _project_root() -> Path:
    """Return the project root (the directory containing pyproject.toml).

    Falls back to two levels up from the package if pyproject.toml is not
    found (e.g. when the package is installed in site-packages).
    """
    here = _package_root().parent.parent
    if (here / "pyproject.toml").exists():
        return here
    # If installed, anchor on the current working directory.
    cwd = Path.cwd().resolve()
    while cwd != cwd.parent:
        if (cwd / "pyproject.toml").exists():
            return cwd
        cwd = cwd.parent
    return Path.cwd().resolve()


PROJECT_ROOT = _project_root()
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTEGRATED_DIR = DATA_DIR / "integrated"
RESULTS_DIR = DATA_DIR / "results"
FIGURES_DIR = DATA_DIR / "figures"

SQL_DIR = _package_root() / "db" / "sql"


def load_env(env_file: Optional[Path] = None) -> None:
    """Load environment variables from a .env file if present.

    The default location is ``<PROJECT_ROOT>/.env``. Silent no-op if neither
    the file nor the ``python-dotenv`` package is available, so the function
    is safe to call from every entrypoint.
    """
    target = env_file or PROJECT_ROOT / ".env"
    if not target.exists():
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(target)


def database_url() -> str:
    """Compose a PostgreSQL connection URL from the environment.

    ``DATABASE_URL`` wins if set, otherwise the PG* envs are composed.
    """
    if url := os.environ.get("DATABASE_URL"):
        return url
    user = os.environ.get("PGUSER") or os.environ.get("USER") or ""
    password = os.environ.get("PGPASSWORD", "")
    host = os.environ.get("PGHOST", "localhost")
    port = os.environ.get("PGPORT", "5433")
    db = os.environ.get("PGDATABASE", "etl_lab")
    auth = user + ((":" + password) if password else "")
    auth_at = (auth + "@") if auth else ""
    return f"postgresql://{auth_at}{host}:{port}/{db}"


def mask_password(url: str) -> str:
    """Hide the password in a DB URL for safe logging."""
    import re
    return re.sub(r"://([^:/?#]+):[^@]+@", r"://\1:***@", url)


def get_conn(*, connect_timeout: int = 5):
    """Open a psycopg2 connection using the resolved DATABASE URL."""
    import psycopg2
    return psycopg2.connect(database_url(), connect_timeout=connect_timeout)
