"""Print the SQL that loads every Parquet file into RETAILBENCH.TPCDS (week 5).

1. Upload data/parquet/*.parquet to the stage @RETAILBENCH.TPCDS.PARQUET_STAGE
   (Snowsight: Data > Add data > Load files into a stage, or `snow stage copy data/parquet @...`).
2. python snowflake/gen_load_sql.py > snowflake/02_load.sql
3. Run 02_load.sql in a Snowsight worksheet as RETAILBENCH_ROLE.
4. Compare the row counts it prints with data/manifest.json.
"""
import json
from pathlib import Path

manifest = json.loads((Path(__file__).resolve().parents[1] / "data" / "manifest.json").read_text())
print("USE ROLE RETAILBENCH_ROLE;\nUSE WAREHOUSE RETAILBENCH_WH;\nUSE SCHEMA RETAILBENCH.TPCDS;\n")
print("CREATE FILE FORMAT IF NOT EXISTS PARQUET_FF TYPE = PARQUET;")
print("CREATE STAGE IF NOT EXISTS PARQUET_STAGE FILE_FORMAT = PARQUET_FF;\n")
for t in sorted(manifest["tables"]):
    T = t.upper()
    print(f"""CREATE OR REPLACE TABLE {T} USING TEMPLATE (
  SELECT ARRAY_AGG(OBJECT_CONSTRUCT(*)) FROM TABLE(INFER_SCHEMA(
    LOCATION => '@PARQUET_STAGE/{t}.parquet', FILE_FORMAT => 'PARQUET_FF', IGNORE_CASE => TRUE)));
COPY INTO {T} FROM @PARQUET_STAGE/{t}.parquet FILE_FORMAT = (FORMAT_NAME = 'PARQUET_FF')
  MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE;
""")
union = "\nUNION ALL ".join(f"SELECT '{t}' AS tbl, COUNT(*) AS n, {n} AS expected FROM {t.upper()}"
                            for t, n in sorted(manifest["tables"].items()))
print(f"-- Row-count check: every n must equal expected\n{union};")
