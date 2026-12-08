"""Generate TPC-DS retail data with DuckDB and export it to Parquet.

Usage:
    python data/generate_tpcds.py --sf 1          # scale factor 1 (~1 GB of raw data)
    python data/generate_tpcds.py --sf 0.1        # quick test run

Outputs:
    data/tpcds.duckdb        the database Agent C and the gold-answer builder query
    data/parquet/<table>.parquet   one file per table, to load into Fabric and Snowflake
    data/schema.md           tables, columns and row counts (commit this file)
    data/manifest.json       row counts + DuckDB version, to prove both platforms got the same data
"""
import argparse
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "tpcds.duckdb"
PARQUET_DIR = ROOT / "parquet"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--sf", type=float, default=1.0, help="TPC-DS scale factor")
    p.add_argument("--no-parquet", action="store_true", help="skip the Parquet export")
    args = p.parse_args()

    for old in (DB_PATH, DB_PATH.with_name(DB_PATH.name + ".wal")):
        if old.exists():
            old.unlink()  # start clean; a leftover .wal file would replay old data
    con = duckdb.connect(str(DB_PATH))
    con.execute("INSTALL tpcds")  # downloads the extension once
    con.execute("LOAD tpcds")
    print(f"Generating TPC-DS sf={args.sf} ...")
    con.execute(f"CALL dsdgen(sf = {args.sf})")

    tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
    manifest = {"scale_factor": args.sf, "duckdb_version": duckdb.__version__, "tables": {}}
    lines = ["# TPC-DS schema (generated)", "", f"Scale factor {args.sf}. DuckDB {duckdb.__version__}.", ""]

    for t in sorted(tables):
        n = con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
        cols = con.execute(f"DESCRIBE \"{t}\"").fetchall()  # name, type, null, key, default, extra
        manifest["tables"][t] = n
        lines += [f"## {t} ({n:,} rows)", "", "| column | type |", "|---|---|"]
        lines += [f"| {c[0]} | {c[1]} |" for c in cols]
        lines.append("")

    if not args.no_parquet:
        PARQUET_DIR.mkdir(exist_ok=True)
        for t in tables:
            out = PARQUET_DIR / f"{t}.parquet"
            con.execute(f"COPY \"{t}\" TO '{out.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
        print(f"Parquet files in {PARQUET_DIR}")

    (ROOT / "schema.md").write_text("\n".join(lines), encoding="utf-8")
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    con.close()
    print(f"Done: {len(tables)} tables, store_sales rows = {manifest['tables'].get('store_sales', 0):,}")


if __name__ == "__main__":
    main()
