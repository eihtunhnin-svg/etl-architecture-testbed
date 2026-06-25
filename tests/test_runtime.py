from etl_lab.core import runtime


def test_database_url_uses_pg_envs(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("PGHOST", "myhost")
    monkeypatch.setenv("PGPORT", "5440")
    monkeypatch.setenv("PGUSER", "alice")
    monkeypatch.setenv("PGPASSWORD", "secret")
    monkeypatch.setenv("PGDATABASE", "etlx")
    assert runtime.database_url() == "postgresql://alice:secret@myhost:5440/etlx"


def test_database_url_prefers_database_url(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://override/test")
    assert runtime.database_url() == "postgresql://override/test"


def test_mask_password_hides_secret():
    masked = runtime.mask_password("postgresql://alice:supersecret@localhost:5433/db")
    assert "supersecret" not in masked
    assert "alice" in masked
    assert "***" in masked


def test_project_paths_exist_in_repo():
    # Either the project root anchor is the package checkout (with pyproject),
    # or it falls back to cwd. In both cases the path is defined and absolute.
    assert runtime.PROJECT_ROOT.is_absolute()
    assert runtime.SQL_DIR.name == "sql"
