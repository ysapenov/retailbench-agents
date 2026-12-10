"""Metric parity across semantic layers converted from one Ossie model (Experiment 3, part 1).

Agents are not involved here. For every metric in semantic/retailbench.ossie.yaml, this script
computes the value per year three ways and checks they agree:

    reference   the Ossie ANSI_SQL expression run on local DuckDB (this script builds the SQL)
    fabric      the converted Power BI / Fabric measure, queried with DAX   (you export a CSV)
    snowflake   the semantic view metric, queried with SEMANTIC_VIEW()      (you export a CSV)

A mismatch here is conversion drift (failure code F11), not an agent error. Run this before you
compare agents, so that agent disagreements are not blamed on the wrong cause.

Usage:
    python eval/ossie_parity.py                      # writes results/parity/reference.csv
    python eval/ossie_parity.py --compare results/parity/fabric.csv results/parity/snowflake.csv \
        --out results/parity.md

Every CSV has the columns metric,year,value. See semantic/README.md for the DAX and SQL queries
that produce the platform files.
"""
from __future__ import annotations

import argparse
import csv
import math
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "semantic" / "retailbench.ossie.yaml"
DB = ROOT / "data" / "tpcds.duckdb"
OUT = ROOT / "results" / "parity"
DATE = "date_dim"
AGG = re.compile(r"\b(SUM|COUNT|AVG|MIN|MAX)\s*\(", re.IGNORECASE)


def load_model(path: Path = MODEL) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def ansi(expr_obj: dict) -> str:
    for d in expr_obj["expression"]["dialects"]:
        if d["dialect"] == "ANSI_SQL":
            return d["expression"]
    raise ValueError(f"{expr_obj['name']}: no ANSI_SQL expression")


def table_name(source: str) -> str:
    """RETAILBENCH.TPCDS.STORE_SALES -> store_sales (the local DuckDB table)."""
    return source.split(".")[-1].lower()


def _aggregate_calls(expr: str) -> list[tuple[int, int]]:
    """Start and end positions of each top-level aggregate call, e.g. SUM(...), in expr."""
    spans, pos = [], 0
    while (m := AGG.search(expr, pos)) is not None:
        depth, i = 0, m.end() - 1
        for i in range(m.end() - 1, len(expr)):
            depth += {"(": 1, ")": -1}.get(expr[i], 0)
            if depth == 0:
                break
        spans.append((m.start(), i + 1))
        pos = i + 1
    return spans


def metric_sql(model: dict, metric: dict) -> str:
    """SQL that returns (year, value) for one metric.

    Each aggregate is computed on its own fact table, joined to date_dim through that table's own
    relationship, and the results are combined by year. That is how a ratio such as return_rate
    must be read: returns by return date, sales by sale date, never a row-level join of two facts.
    """
    datasets = {d["name"]: d for d in model["datasets"]}
    date_key = {r["from"]: r["from_columns"][0] for r in model["relationships"] if r["to"] == DATE}
    expr = ansi(metric)
    spans = _aggregate_calls(expr)
    if not spans:
        raise ValueError(f"{metric['name']}: no aggregate in {expr!r}")

    ctes, final, last = [], [], 0
    for k, (a, b) in enumerate(spans):
        call = expr[a:b]
        used = set(re.findall(r"\b([a-z_]+)\.[a-z_]+", call)) & set(datasets)
        if len(used) != 1:
            raise ValueError(f"{metric['name']}: aggregate {call!r} must use exactly one dataset, got {used}")
        ds = used.pop()
        if ds not in date_key:
            raise ValueError(f"{metric['name']}: no relationship from {ds} to {DATE}")
        ctes.append(
            f"a{k} AS (SELECT {DATE}.d_year AS year, {call} AS v "
            f"FROM {table_name(datasets[ds]['source'])} AS {ds} "
            f"JOIN {table_name(datasets[DATE]['source'])} AS {DATE} ON {ds}.{date_key[ds]} = {DATE}.d_date_sk "
            f"GROUP BY 1)"
        )
        final.append(expr[last:a] + f"a{k}.v")
        last = b
    final.append(expr[last:])
    joins = " ".join(f"FULL JOIN a{k} USING (year)" for k in range(1, len(spans)))
    return (f"WITH {', '.join(ctes)} SELECT year, CAST({''.join(final)} AS DOUBLE) AS value "
            f"FROM a0 {joins} WHERE year IS NOT NULL ORDER BY year")


def reference(con, model: dict) -> list[tuple[str, int, float | None]]:
    rows = []
    for m in model["metrics"]:
        for year, value in con.execute(metric_sql(model, m)).fetchall():
            rows.append((m["name"], int(year), None if value is None else float(value)))
    return rows


def write_csv(rows, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metric", "year", "value"])
        w.writerows(rows)


def read_csv(path: Path) -> dict[tuple[str, int], float | None]:
    out = {}
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            v = (r.get("value") or "").strip()
            out[(r["metric"].strip(), int(float(r["year"])))] = float(v) if v else None
    return out


def compare(ref: dict, platform: dict, tol: float = 0.005) -> dict[str, dict]:
    """Per metric: status match / mismatch / missing, and the largest relative difference."""
    result: dict[str, dict] = {}
    for metric in sorted({m for m, _ in ref}):
        keys = [k for k in ref if k[0] == metric]
        have = [k for k in keys if k in platform]
        if not have:
            result[metric] = {"status": "missing", "max_rel_diff": None, "years": 0}
            continue
        worst = 0.0
        for k in have:
            a, b = ref[k], platform[k]
            if a is None or b is None:
                worst = max(worst, 0.0 if a is b else math.inf)
            elif a != b:
                worst = max(worst, abs(a - b) / max(abs(a), 1e-9))
        status = "match" if worst <= tol and len(have) == len(keys) else "mismatch"
        result[metric] = {"status": status, "max_rel_diff": worst, "years": len(have)}
    return result


def report(ref: dict, platforms: dict[str, dict], tol: float) -> str:
    results = {name: compare(ref, p, tol) for name, p in platforms.items()}
    head = "| Metric | " + " | ".join(results) + " |"
    lines = [head, "|---|" + "---|" * len(results)]
    for metric in sorted({m for m, _ in ref}):
        cells = []
        for name in results:
            r = results[name][metric]
            if r["status"] == "match":
                cells.append("match")
            elif r["status"] == "missing":
                cells.append("missing")
            else:
                d = r["max_rel_diff"]
                cells.append("**mismatch** (" + ("NULL" if d == math.inf else f"{d:.2%}") + ")")
        lines.append(f"| {metric} | " + " | ".join(cells) + " |")
    ok = {n: sum(v["status"] == "match" for v in r.values()) for n, r in results.items()}
    total = len({m for m, _ in ref})
    summary = ", ".join(f"{n} {ok[n]}/{total}" for n in results)
    return f"Metrics that match the Ossie reference within {tol:.1%}: {summary}.\n\n" + "\n".join(lines) + "\n"


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--model", default=str(MODEL))
    p.add_argument("--db", default=str(DB))
    p.add_argument("--compare", nargs="*", default=[], help="platform CSVs (metric,year,value)")
    p.add_argument("--tolerance", type=float, default=0.005)
    p.add_argument("--out", help="write the comparison as Markdown here")
    a = p.parse_args(argv)

    import duckdb

    model = load_model(Path(a.model))
    con = duckdb.connect(a.db, read_only=True)
    rows = reference(con, model)
    write_csv(rows, OUT / "reference.csv")
    print(f"reference: {len(rows)} values for {len(model['metrics'])} metrics -> {OUT / 'reference.csv'}")
    if a.compare:
        ref = {(m, y): v for m, y, v in rows}
        md = report(ref, {Path(c).stem: read_csv(Path(c)) for c in a.compare}, a.tolerance)
        print(md)
        if a.out:
            Path(a.out).write_text("# Metric parity\n\n" + md, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
