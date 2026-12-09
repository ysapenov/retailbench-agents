"""Every gold_sql must bind against the TPC-DS schema and run, without generating any data.

This catches typos in column names and DuckDB syntax errors in CI, before anyone spends API
money on a run. Gold *values* still come from testset/build_gold.py on the real data.
"""
import random
import sys
from pathlib import Path

import duckdb
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "testset"))
from build_gold import validate  # noqa: E402

SCHEMA = (ROOT / "tests" / "tpcds_schema.sql").read_text(encoding="utf-8")
TESTSETS = sorted((ROOT / "testset").glob("testset_v*.yaml"))


def _questions():
    for ts in TESTSETS:
        for q in yaml.safe_load(ts.read_text(encoding="utf-8"))["questions"]:
            yield pytest.param(q, id=f"{ts.stem}:{q['id']}")


@pytest.fixture(scope="module")
def db():
    con = duckdb.connect(":memory:")
    con.execute(SCHEMA)
    _fill(con)
    yield con
    con.close()


def _fill(con):
    """A few hundred random rows per table, so queries execute end to end, not just bind."""
    rnd = random.Random(7)
    days = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    dates = []
    sk = 0
    for year in (1999, 2000, 2001, 2002):
        for moy in range(1, 13):
            for dom in (1, 15):
                sk += 1
                day = days[(sk + moy) % 7]
                dates.append((sk, year, moy, dom, (moy - 1) // 3 + 1, day, "Y" if day in ("Saturday", "Sunday") else "N"))
    con.executemany(
        "INSERT INTO date_dim (d_date_sk, d_year, d_moy, d_dom, d_qoy, d_day_name, d_weekend) VALUES (?,?,?,?,?,?,?)",
        dates,
    )
    cats = ["Books", "Electronics", "Home", "Music", "Sports"]
    con.executemany(
        "INSERT INTO item (i_item_sk, i_item_id, i_category, i_brand, i_current_price) VALUES (?,?,?,?,?)",
        [(i, f"I{i}", cats[i % 5], f"brand #{i % 7}", 10 + i) for i in range(1, 41)],
    )
    con.executemany(
        "INSERT INTO store (s_store_sk, s_store_id, s_store_name, s_state) VALUES (?,?,?,?)",
        [(i, f"S{(i + 1) // 2}", f"store{(i + 1) // 2}", ["TN", "GA", "OH"][i % 3]) for i in range(1, 9)],
    )
    nd = len(dates)
    ss, sr, ws, cs = [], [], [], []
    for t in range(1, 601):
        d, i, s, c = rnd.randint(1, nd), rnd.randint(1, 40), rnd.randint(1, 8), rnd.choice([None, *range(1, 60)])
        q = rnd.randint(1, 5)
        lp = round(rnd.uniform(10, 100), 2)
        sp = round(lp * rnd.uniform(0.6, 1.0), 2)
        wc = round(lp * 0.5, 2)
        ss.append((d, i, c, s, t // 2, q, q * sp, q * wc, q * lp, q * (lp - sp), q * sp * 0.97, q * (sp - wc)))
        if t % 7 == 0:
            sr.append((rnd.randint(1, nd), i, s, t // 2, 1, sp))
        ws.append((rnd.randint(1, nd), i, c, t, q, q * sp * 0.95))
        cs.append((rnd.randint(1, nd), i, c, t, q, q * sp * 0.9))
    con.executemany(
        "INSERT INTO store_sales (ss_sold_date_sk, ss_item_sk, ss_customer_sk, ss_store_sk, ss_ticket_number,"
        " ss_quantity, ss_ext_sales_price, ss_ext_wholesale_cost, ss_ext_list_price, ss_ext_discount_amt,"
        " ss_net_paid, ss_net_profit) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        ss,
    )
    con.executemany(
        "INSERT INTO store_returns (sr_returned_date_sk, sr_item_sk, sr_store_sk, sr_ticket_number,"
        " sr_return_quantity, sr_return_amt) VALUES (?,?,?,?,?,?)",
        sr,
    )
    con.executemany(
        "INSERT INTO web_sales (ws_sold_date_sk, ws_item_sk, ws_bill_customer_sk, ws_order_number, ws_quantity,"
        " ws_net_paid) VALUES (?,?,?,?,?,?)",
        ws,
    )
    con.executemany(
        "INSERT INTO catalog_sales (cs_sold_date_sk, cs_item_sk, cs_bill_customer_sk, cs_order_number, cs_quantity,"
        " cs_net_paid) VALUES (?,?,?,?,?,?)",
        cs,
    )


def test_testsets_found():
    assert TESTSETS, "no testset/testset_v*.yaml files"


@pytest.mark.parametrize("ts", TESTSETS, ids=lambda p: p.stem)
def test_testset_is_valid(ts):
    assert validate(yaml.safe_load(ts.read_text(encoding="utf-8"))["questions"]) == []


@pytest.mark.parametrize("q", list(_questions()))
def test_gold_sql_runs_on_tpcds_schema(db, q):
    if not q.get("answerable", True):
        assert not (q.get("gold_sql") or "").strip(), "unanswerable questions have no gold_sql"
        return
    rows = db.execute(q["gold_sql"]).fetchall()
    assert rows, "gold_sql returned no rows on the sample data"
    assert any(v is not None for r in rows for v in r), "gold_sql returned only NULLs on the sample data"
    if q.get("answer_type") == "scalar":
        assert len(rows) == 1, "scalar questions must return exactly one row"
