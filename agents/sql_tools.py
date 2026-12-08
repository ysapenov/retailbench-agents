"""A read-only SQL tool over the local TPC-DS DuckDB file.

Agent C (both versions) uses this. Safety rules, in order:
1. The database is opened read_only, so writes fail even if a check below misses one.
2. File and network access is switched off (enable_external_access = false, then locked), so a query
   like SELECT * FROM read_text('.env') cannot leak your API keys into the model's context.
3. Only one statement, and it must start with SELECT or WITH.
4. Results are capped at MAX_ROWS rows so a bad query cannot flood the model's context.
"""
from __future__ import annotations

import json
import re
from decimal import Decimal
from pathlib import Path

import duckdb

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "tpcds.duckdb"
MAX_ROWS = 50
_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|export|install|load|pragma|call|set)\b",
    re.IGNORECASE,
)


# Applied to every connection the agents use. lock_configuration stops a query from switching it back on.
SAFE_CONFIG = {"enable_external_access": False, "lock_configuration": True}


def connect_readonly(db_path: Path | str = DB_PATH) -> duckdb.DuckDBPyConnection:
    """Open the database read-only with file and network access disabled."""
    return duckdb.connect(str(db_path), read_only=True, config=dict(SAFE_CONFIG))


class UnsafeSQL(ValueError):
    pass


def check_sql(sql: str) -> str:
    """Return the cleaned SQL or raise UnsafeSQL."""
    cleaned = sql.strip().rstrip(";").strip()
    if ";" in cleaned:
        raise UnsafeSQL("Only one statement is allowed.")
    if not re.match(r"^(select|with)\b", cleaned, re.IGNORECASE):
        raise UnsafeSQL("Only SELECT or WITH queries are allowed.")
    # strip string literals before looking for forbidden keywords
    no_strings = re.sub(r"'([^']|'')*'", "''", cleaned)
    m = _FORBIDDEN.search(no_strings)
    if m:
        raise UnsafeSQL(f"Keyword not allowed: {m.group(1).upper()}")
    return cleaned


def run_sql(sql: str, db_path: Path | str = DB_PATH, max_rows: int = MAX_ROWS) -> dict:
    """Run a read-only query. Returns {"columns", "rows", "row_count", "truncated"}."""
    cleaned = check_sql(sql)
    con = connect_readonly(db_path)
    try:
        cur = con.execute(cleaned)
        columns = [d[0] for d in cur.description]
        rows = cur.fetchmany(max_rows + 1)
    finally:
        con.close()
    truncated = len(rows) > max_rows
    rows = [[_jsonable(v) for v in r] for r in rows[:max_rows]]
    return {"columns": columns, "rows": rows, "row_count": len(rows), "truncated": truncated}


def describe_schema(db_path: Path | str = DB_PATH, tables: list[str] | None = None) -> str:
    """Compact schema text for the system prompt: one line per table."""
    con = connect_readonly(db_path)
    try:
        names = tables or [r[0] for r in con.execute("SHOW TABLES").fetchall()]
        out = []
        for t in sorted(names):
            cols = [c[0] for c in con.execute(f'DESCRIBE "{t}"').fetchall()]
            out.append(f"{t}({', '.join(cols)})")
    finally:
        con.close()
    return "\n".join(out)


def _jsonable(v):
    if v is None or isinstance(v, (int, float, str, bool)):
        return v
    if isinstance(v, Decimal):
        return float(v)
    if hasattr(v, "isoformat"):
        return v.isoformat()  # date, datetime
    return str(v)


if __name__ == "__main__":
    import sys

    print(json.dumps(run_sql(sys.argv[1]), indent=2))
