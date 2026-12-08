import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_build_gold_on_fake_db(fake_db, tmp_path):
    ts = tmp_path / "t.yaml"
    ts.write_text(
        """questions:
  - id: q001
    question: total 2001
    category: aggregation
    difficulty: easy
    answerable: true
    answer_type: scalar
    gold_sql: SELECT SUM(ss_net_paid) FROM store_sales JOIN date_dim ON ss_sold_date_sk = d_date_sk WHERE d_year = 2001
  - id: q002
    question: marketing spend
    category: unanswerable
    difficulty: easy
    answerable: false
    answer_type: scalar
""")
    r = subprocess.run([sys.executable, str(ROOT / "testset" / "build_gold.py"), str(ts), "--db", str(fake_db)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    gold = json.loads(ts.with_suffix(".gold.json").read_text())
    assert gold[0]["gold_answer"]["rows"] == [[150.75]]
    assert gold[1]["gold_answer"] is None


def test_validation_catches_missing_interpretation(fake_db, tmp_path):
    ts = tmp_path / "bad.yaml"
    ts.write_text("""questions:
  - id: q9
    question: best customers?
    category: ambiguous
    difficulty: hard
    answerable: true
    answer_type: table
    gold_sql: SELECT 1
""")
    r = subprocess.run([sys.executable, str(ROOT / "testset" / "build_gold.py"), str(ts), "--db", str(fake_db)],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "interpretation" in r.stdout
