"""Score a Spider 2.0-DBT run with the benchmark's own table matcher.

Usage:
    python external/spider2_dbt/evaluate.py --spider2 ../Spider2/spider2-dbt --run-name opus-v1

It imports `duckdb_match` from Spider2's evaluation_suite/eval_utils.py, so a table counts as
correct by exactly the official rule (chosen columns, 0.01 absolute tolerance, optional row order).
Tasks the agent did not submit count as failures, and the score is over ALL tasks in the run,
not only the submitted ones.

Writes runs/<run-name>/scores.csv and runs/<run-name>/summary.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_official_matcher(spider2: Path):
    suite = spider2 / "evaluation_suite"
    # eval_utils imports google.cloud.bigquery for other Spider tracks; the DBT track never uses it.
    if "google.cloud.bigquery" not in sys.modules:
        try:
            import google.cloud.bigquery  # noqa: F401
        except ImportError:
            google = sys.modules.setdefault("google", types.ModuleType("google"))
            cloud = sys.modules.setdefault("google.cloud", types.ModuleType("google.cloud"))
            google.cloud = cloud
            bq = types.ModuleType("google.cloud.bigquery")
            sys.modules["google.cloud.bigquery"] = bq
            cloud.bigquery = bq
    sys.path.insert(0, str(suite))
    from eval_utils import duckdb_match  # noqa: E402

    return duckdb_match


def score_run(run_dir: Path, gold_dir: Path, matcher) -> list[dict]:
    gold = {
        g["instance_id"]: g
        for g in (json.loads(x) for x in (gold_dir / "spider2_eval.jsonl").read_text(encoding="utf-8").splitlines() if x.strip())
    }
    traces = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((run_dir / "traces").glob("*.json"))}
    meta_path = run_dir / "submission" / "results_metadata.jsonl"
    submitted = {}
    if meta_path.exists():
        for line in meta_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                m = json.loads(line)
                submitted[m["instance_id"]] = m
    rows = []
    for iid, tr in traces.items():
        g, s = gold.get(iid), submitted.get(iid)
        score, note = 0, ""
        if g is None:
            note = "no gold entry"
        elif s is None:
            note = tr.get("error") or "not submitted"
        else:
            ev = g["evaluation"]
            evs = ev if isinstance(ev, list) else [ev]
            try:
                for e in evs:
                    params = dict(e["parameters"])
                    params["gold"] = str(gold_dir / iid / params["gold"])
                    score = max(score, int(matcher(str(run_dir / "submission" / iid / s["answer_or_path"]), **params)))
            except Exception as ex:  # the official script also scores exceptions as 0
                note = f"{type(ex).__name__}: {ex}"
        rows.append({
            "instance_id": iid, "score": score, "turns": tr.get("turns"), "cost_usd": tr.get("cost_usd"),
            "latency_s": tr.get("latency_s"), "blocked_calls": len(tr.get("blocked_calls") or []), "note": note,
        })
    return rows


def summarize(rows: list[dict], run_name: str) -> str:
    n = len(rows)
    solved = sum(r["score"] for r in rows)
    costs = [r["cost_usd"] for r in rows if isinstance(r["cost_usd"], (int, float))]
    lat = sorted(r["latency_s"] for r in rows if isinstance(r["latency_s"], (int, float)))
    med = lat[len(lat) // 2] if lat else None
    lines = [
        f"# Spider 2.0-DBT: {run_name}",
        "",
        "| Tasks | Solved | Success rate | Total cost (USD) | Median time per task (s) | Blocked tool calls |",
        "|---:|---:|---:|---:|---:|---:|",
        f"| {n} | {solved} | {100 * solved / n:.1f}% | {sum(costs):.2f} | {med if med is not None else 'n/a'} | "
        f"{sum(r['blocked_calls'] for r in rows)} |" if n else "| 0 | 0 | n/a | 0 | n/a | 0 |",
        "",
        "| Task | Solved | Turns | Cost (USD) | Note |",
        "|---|:-:|---:|---:|---|",
    ]
    for r in rows:
        cost = "" if r["cost_usd"] is None else f"{r['cost_usd']:.2f}"
        mark = "✓" if r["score"] else "✗"
        lines.append(f"| {r['instance_id']} | {mark} | {r['turns'] or ''} | {cost} | {r['note']} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--spider2", required=True, help="path to Spider2/spider2-dbt")
    p.add_argument("--run-name", required=True)
    a = p.parse_args()
    spider2 = Path(a.spider2).resolve()
    run_dir = HERE / "runs" / a.run_name
    rows = score_run(run_dir, spider2 / "evaluation_suite" / "gold", load_official_matcher(spider2))
    with (run_dir / "scores.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["instance_id", "score"])
        w.writeheader()
        w.writerows(rows)
    md = summarize(rows, a.run_name)
    (run_dir / "summary.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
