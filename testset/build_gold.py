"""Validate a test-set YAML file and fill in gold answers by running each gold_sql on DuckDB.

Usage:
    python testset/build_gold.py testset/testset_v0.yaml            # writes testset/testset_v0.gold.json
    python testset/build_gold.py testset/testset_v0.yaml --db path/to/other.duckdb

The YAML stays human-edited; the .gold.json file is generated. Commit both.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agents"))
from sql_tools import _jsonable  # noqa: E402

CATEGORIES = {"filter", "aggregation", "time_window", "ranking", "multi_table_join", "ambiguous", "unanswerable"}
REQUIRED = ["id", "question", "category", "difficulty", "answerable", "answer_type"]


def validate(qs: list[dict]) -> list[str]:
    errors, seen = [], set()
    for q in qs:
        qid = q.get("id", "?")
        for f in REQUIRED:
            if f not in q:
                errors.append(f"{qid}: missing field '{f}'")
        if qid in seen:
            errors.append(f"{qid}: duplicate id")
        seen.add(qid)
        if q.get("category") not in CATEGORIES:
            errors.append(f"{qid}: unknown category {q.get('category')!r}")
        if q.get("answerable", True) and not (q.get("gold_sql") or "").strip():
            errors.append(f"{qid}: answerable question without gold_sql")
        if q.get("category") == "ambiguous" and not q.get("interpretation"):
            errors.append(f"{qid}: ambiguous question needs an 'interpretation'")
    return errors


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("testset")
    p.add_argument("--db", default=str(ROOT / "data" / "tpcds.duckdb"))
    args = p.parse_args()

    path = Path(args.testset)
    qs = yaml.safe_load(path.read_text(encoding="utf-8"))["questions"]
    errors = validate(qs)
    if errors:
        print("Validation failed:\n  " + "\n  ".join(errors))
        sys.exit(1)

    con = duckdb.connect(args.db, read_only=True)
    out, failed = [], 0
    for q in qs:
        rec = dict(q)
        if q.get("answerable", True):
            try:
                cur = con.execute(q["gold_sql"])
                cols = [d[0] for d in cur.description]
                rows = [[_jsonable(v) for v in r] for r in cur.fetchall()]
                rec["gold_answer"] = {"columns": cols, "rows": rows}
                if not rows or all(v is None for r in rows for v in r):
                    print(f"WARNING {q['id']}: gold answer is empty or all NULL - check the SQL")
            except Exception as e:
                failed += 1
                print(f"ERROR {q['id']}: {e}")
                rec["gold_answer"] = None
        else:
            rec["gold_answer"] = None
        out.append(rec)
    con.close()

    target = path.with_suffix(".gold.json")
    target.write_text(json.dumps(out, indent=2), encoding="utf-8")
    counts: dict[str, int] = {}
    for q in qs:
        counts[q["category"]] = counts.get(q["category"], 0) + 1
    print(f"Wrote {target} ({len(out)} questions, {failed} failed). By category: {counts}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
