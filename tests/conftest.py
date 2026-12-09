"""A tiny fake TPC-DS database, so tests run in seconds without the tpcds extension."""
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agents"), str(ROOT / "eval"), str(ROOT / "testset"), str(ROOT / "harness")]


@pytest.fixture()
def fake_db(tmp_path):
    p = tmp_path / "fake.duckdb"
    con = duckdb.connect(str(p))
    con.execute("CREATE TABLE date_dim(d_date_sk INT, d_year INT, d_moy INT)")
    con.execute("INSERT INTO date_dim VALUES (1, 2001, 1), (2, 2001, 2), (3, 2002, 1)")
    con.execute("CREATE TABLE store(s_store_sk INT, s_store_id VARCHAR, s_store_name VARCHAR)")
    con.execute("INSERT INTO store VALUES (10, 'S1', 'able'), (11, 'S2', 'bar')")
    con.execute(
        "CREATE TABLE store_sales(ss_sold_date_sk INT, ss_store_sk INT, ss_customer_sk INT,"
        " ss_net_paid DECIMAL(7,2), ss_net_profit DECIMAL(7,2))"
    )
    con.execute(
        "INSERT INTO store_sales VALUES (1, 10, 5, 100.50, 20), (2, 11, 6, 50.25, 30), (3, 10, 5, 999, 1)"
    )
    con.close()
    return p
