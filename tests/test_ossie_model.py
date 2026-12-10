"""The Ossie model (semantic/retailbench.ossie.yaml) must stay valid and agree with the glossary.

Checks the structure the Ossie 0.2 spec requires, that names and synonyms match glossary.yaml, and
that every Ossie metric gives the same yearly values as the glossary formula on sample data.
"""
import sys
from pathlib import Path

import duckdb
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from ossie_parity import compare, load_model, metric_sql, reference  # noqa: E402
from test_testset_sql import SCHEMA, _fill  # noqa: E402

MODEL = load_model()
GLOSSARY = {m["name"]: m for m in yaml.safe_load((ROOT / "glossary" / "glossary.yaml").read_text())["metrics"]}
DIALECTS = {"ANSI_SQL", "SNOWFLAKE", "MDX", "TABLEAU", "DATABRICKS", "MAQL", "BIGQUERY", "SIGMA",
            "THOUGHTSPOT", "DAX", "OSSIE_SQL_2026"}
DATATYPES = {"String", "Integer", "Decimal", "Float", "Boolean", "Date", "Time", "DateTime", "DateTimeTz", "Opaque"}
NOT_IN_OSSIE = {"channel_share", "yoy_growth"}  # not plain aggregates; see the file header
PREFIX = {"store": "ss", "web": "ws", "catalog": "cs"}
FACT = {"store": "store_sales", "web": "web_sales", "catalog": "catalog_sales"}


@pytest.fixture(scope="module")
def db():
    con = duckdb.connect(":memory:")
    con.execute(SCHEMA)
    _fill(con)
    yield con
    con.close()


def _exprs(obj):
    return obj["expression"]["dialects"]


def test_required_keys_and_enums():
    assert {"version", "name", "datasets"} <= MODEL.keys() and MODEL["datasets"]
    for ds in MODEL["datasets"]:
        assert ds["name"] and ds["source"]
        for f in ds["fields"]:
            assert f["datatype"] in DATATYPES, f["name"]
            assert all(d["dialect"] in DIALECTS for d in _exprs(f))
    for m in MODEL["metrics"]:
        assert m["datatype"] in DATATYPES, m["name"]
        assert all(d["dialect"] in DIALECTS for d in _exprs(m))


def test_relationships_point_at_real_fields():
    fields = {ds["name"]: {f["name"] for f in ds["fields"]} for ds in MODEL["datasets"]}
    for r in MODEL["relationships"]:
        assert set(r["from_columns"]) <= fields[r["from"]], r["name"]
        assert set(r["to_columns"]) <= fields[r["to"]], r["name"]
        assert len(r["from_columns"]) == len(r["to_columns"])


def test_metrics_match_glossary_names_and_synonyms():
    names = {m["name"] for m in MODEL["metrics"]}
    assert names == set(GLOSSARY) - NOT_IN_OSSIE
    for m in MODEL["metrics"]:
        g = GLOSSARY[m["name"]]
        assert m["description"] == g["description"]
        assert m["ai_context"]["synonyms"] == g["synonyms"]


@pytest.mark.parametrize("metric", MODEL["metrics"], ids=lambda m: m["name"])
def test_metric_sql_runs(db, metric):
    rows = db.execute(metric_sql(MODEL, metric)).fetchall()
    assert rows and any(v is not None for _, v in rows)


def _glossary_by_year(con, name):
    g = GLOSSARY[name]
    if name == "return_rate":  # two facts, each on its own date key (see the glossary note)
        sql = ("WITH r AS (SELECT d_year y, SUM(sr_return_amt) v FROM store_returns JOIN date_dim"
               " ON sr_returned_date_sk = d_date_sk GROUP BY 1),"
               " s AS (SELECT d_year y, SUM(ss_ext_sales_price) v FROM store_sales JOIN date_dim"
               " ON ss_sold_date_sk = d_date_sk GROUP BY 1)"
               " SELECT y, r.v / NULLIF(s.v, 0) FROM r FULL JOIN s USING (y)")
    else:
        fact, p = FACT[g["channel"]], PREFIX[g["channel"]]
        date_col = "sr_returned_date_sk" if name == "return_amount" else f"{p}_sold_date_sk"
        fact = "store_returns" if name == "return_amount" else fact
        sql = f"SELECT d_year, {g['formula_sql']} FROM {fact} JOIN date_dim ON {date_col} = d_date_sk GROUP BY 1"
    return {(name, int(y)): (None if v is None else float(v)) for y, v in con.execute(sql).fetchall()}


def test_ossie_metrics_equal_glossary_formulas(db):
    ref = {(m, y): v for m, y, v in reference(db, MODEL)}
    for name in {m["name"] for m in MODEL["metrics"]}:
        result = compare({k: v for k, v in ref.items() if k[0] == name}, _glossary_by_year(db, name), tol=1e-9)
        assert result[name]["status"] == "match", (name, result[name])


def test_compare_flags_drift():
    ref = {("net_sales", 2001): 100.0, ("net_sales", 2002): 200.0, ("units", 2001): 5.0}
    out = compare(ref, {("net_sales", 2001): 100.0, ("net_sales", 2002): 210.0})
    assert out["net_sales"]["status"] == "mismatch" and out["net_sales"]["max_rel_diff"] == pytest.approx(0.05)
    assert out["units"]["status"] == "missing"
