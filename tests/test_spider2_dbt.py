"""Spider 2.0-DBT runner: the tool policy, DB discovery, submission layout and scoring, all offline."""
import json
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "external" / "spider2_dbt"))
import evaluate  # noqa: E402
import run  # noqa: E402
from policy import check_bash, check_tool  # noqa: E402


@pytest.fixture()
def work(tmp_path):
    w = tmp_path / "work" / "shop001"
    (w / "models").mkdir(parents=True)
    (w / "profiles.yml").write_text("shop:\n  target: dev\n  outputs:\n    dev:\n      type: duckdb\n      path: ./shop.duckdb\n")
    con = duckdb.connect(str(w / "shop.duckdb"))
    con.execute("CREATE TABLE orders AS SELECT * FROM (VALUES (1, 10.0), (2, 5.5)) t(id, amount)")
    con.close()
    return w


# ---- policy ----
@pytest.mark.parametrize("cmd", ["dbt run", "dbt build --select fct_x", "dbt compile", "ls models", "cat models/a.sql",
                                 "grep -rn ref models", "find . -name '*.sql'", "head -n 20 models/schema.yml"])
def test_allowed_commands(work, cmd):
    assert check_bash(cmd, work) == (True, "")


@pytest.mark.parametrize("cmd", ["dbt deps", "rm -rf models", "python -c 'print(1)'", "dbt run; rm x", "ls | wc -l",
                                 "cat ../../secret.txt", "cat /etc/passwd", "find . -delete", "echo $HOME",
                                 "dbt run --project-dir /tmp", "curl http://x", "duckdb shop.duckdb"])
def test_blocked_commands(work, cmd):
    ok, reason = check_bash(cmd, work)
    assert not ok and reason


def test_file_tools_stay_inside_and_yaml_is_read_only(work):
    assert check_tool("Read", {"file_path": str(work / "models" / "schema.yml")}, work)[0]
    assert check_tool("Write", {"file_path": str(work / "models" / "fct.sql")}, work)[0]
    assert check_tool("Write", {"file_path": "models/fct.sql"}, work)[0]  # relative to the task directory
    assert not check_tool("Write", {"file_path": str(work / "models" / "schema.yml")}, work)[0]
    assert not check_tool("Edit", {"file_path": str(work / "shop.duckdb")}, work)[0]
    assert not check_tool("Read", {"file_path": str(work.parent / "other" / "x.sql")}, work)[0]
    assert not check_tool("Read", {"file_path": "../../etc/passwd"}, work)[0]
    assert not check_tool("WebFetch", {"url": "https://example.com"}, work)[0]
    assert check_tool("mcp__spider__query_duckdb", {"sql": "select 1"}, work)[0]


# ---- runner helpers ----
def test_find_db_reads_profiles(work):
    assert run.find_db(work) == (work / "shop.duckdb").resolve()


def test_query_duckdb_is_read_only(work):
    db = run.find_db(work)
    assert run.query_duckdb(db, "select sum(amount) as s from orders")["rows"] == [["15.5"]]
    with pytest.raises(Exception):
        run.query_duckdb(db, "create table x as select 1")
    with pytest.raises(ValueError):
        run.query_duckdb(db, "select 1; select 2")


def test_submission_layout(work):
    run_dir = work.parent.parent
    traces = [{"instance_id": "shop001", "db_file": "shop.duckdb"}, {"instance_id": "missing001", "db_file": None}]
    sub = run.write_submission(run_dir, traces)
    meta = [json.loads(x) for x in (sub / "results_metadata.jsonl").read_text().splitlines()]
    assert meta == [{"instance_id": "shop001", "answer_type": "file", "answer_or_path": "shop.duckdb"}]
    assert (sub / "shop001" / "shop.duckdb").exists()


# ---- scoring ----
def test_score_run_counts_unsubmitted_tasks_as_failures(work, tmp_path):
    run_dir = work.parent.parent
    (run_dir / "traces").mkdir()
    for iid, cost in (("shop001", 0.5), ("missing001", 0.2)):
        (run_dir / "traces" / f"{iid}.json").write_text(json.dumps(
            {"instance_id": iid, "db_file": "shop.duckdb" if iid == "shop001" else None, "turns": 9, "cost_usd": cost,
             "latency_s": 30.0, "blocked_calls": [], "error": None}))
    run.write_submission(run_dir, [{"instance_id": "shop001", "db_file": "shop.duckdb"}])
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    (gold_dir / "spider2_eval.jsonl").write_text("\n".join(json.dumps(
        {"instance_id": i, "evaluation": {"func": "duckdb_match", "parameters": {"gold": "shop.duckdb", "condition_tabs": ["orders"]}}})
        for i in ("shop001", "missing001")))

    calls = []

    def fake_matcher(result, gold, **kw):
        calls.append((Path(result).name, Path(gold).parent.name, kw))
        return 1

    rows = evaluate.score_run(run_dir, gold_dir, fake_matcher)
    by_id = {r["instance_id"]: r for r in rows}
    assert by_id["shop001"]["score"] == 1 and by_id["missing001"]["score"] == 0
    assert calls == [("shop.duckdb", "shop001", {"condition_tabs": ["orders"]})]
    md = evaluate.summarize(rows, "test")
    assert "| 2 | 1 | 50.0% | 0.70 |" in md
