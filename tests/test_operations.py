from etl_lab.db import operations as ops


class Cursor:
    def __init__(self):
        self.executed = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=()):
        self.executed = (sql, params)

    def fetchone(self):
        return (7,)

    def fetchall(self):
        return []

    @property
    def description(self):
        return []


class Conn:
    def __init__(self):
        self.cur = Cursor()

    def cursor(self):
        return self.cur


def test_count_load_errors_can_filter_by_run_id():
    conn = Conn()

    assert ops.count_psa_load_errors(conn, run_id=42) == 7
    assert conn.cur.executed == (
        "SELECT COUNT(*) FROM psa.load_errors WHERE run_id = %s",
        (42,),
    )

    assert ops.count_dwh_load_errors(conn, run_id=43) == 7
    assert conn.cur.executed == (
        "SELECT COUNT(*) FROM dwh.load_errors WHERE run_id = %s",
        (43,),
    )


def test_count_flagged_facts_reads_dm_quality_flags():
    conn = Conn()

    assert ops.count_flagged_facts(conn) == 7
    assert conn.cur.executed == (
        "SELECT COUNT(*) FROM dm.fact_orders WHERE quality_flag IS NOT NULL",
        (),
    )


def test_audit_fetches_keep_run_id_visible():
    conn = Conn()

    ops.fetch_load_errors(conn, "dwh")
    assert "SELECT run_id, batch_id" in conn.cur.executed[0]
    assert "ORDER BY run_id" in conn.cur.executed[0]

    ops.fetch_dq_dimension_summary(conn)
    assert "SELECT source_layer, run_id, batch_id" in conn.cur.executed[0]
    assert "ORDER BY source_layer, run_id" in conn.cur.executed[0]
