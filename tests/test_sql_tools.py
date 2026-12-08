import pytest
from sql_tools import UnsafeSQL, check_sql, connect_readonly, run_sql


@pytest.mark.parametrize("sql", ["select 1", "WITH a AS (SELECT 1) SELECT * FROM a;", "select 'drop' as w"])
def test_allows_reads(sql):
    assert check_sql(sql)


@pytest.mark.parametrize(
    "sql", ["drop table x", "select 1; drop table x", "COPY t TO 'x.csv'", "select * from t where 1=1; delete from t"]
)
def test_blocks_writes(sql):
    with pytest.raises(UnsafeSQL):
        check_sql(sql)


def test_run_sql_types_and_cap(fake_db):
    r = run_sql("SELECT SUM(ss_net_paid) AS s FROM store_sales", db_path=fake_db)
    assert r["columns"] == ["s"] and r["rows"] == [[1149.75]]
    r = run_sql("SELECT * FROM range(100)", db_path=fake_db, max_rows=10)
    assert r["row_count"] == 10 and r["truncated"]


@pytest.mark.parametrize(
    "sql", ["SELECT * FROM read_text('.env')", "SELECT * FROM read_csv('/etc/passwd')", "SELECT * FROM glob('*')"]
)
def test_blocks_file_access(fake_db, sql):
    """The agent must not be able to read local files such as .env (API keys)."""
    with pytest.raises(Exception, match="(?i)disabled|permission"):
        run_sql(sql, db_path=fake_db)


def test_config_cannot_be_reenabled(fake_db):
    con = connect_readonly(fake_db)
    try:
        with pytest.raises(Exception, match="(?i)locked"):
            con.execute("SET enable_external_access = true")
    finally:
        con.close()
