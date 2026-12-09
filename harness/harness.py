"""One harness for all agents (week 6).

Every agent implements the same interface:  ask(question) -> dict with
    answer (str), sql (list[str]), rows (list | None), latency_s, input_tokens, output_tokens, cost_usd, error

Usage:
    python harness/harness.py --agent C --testset testset/testset_v0.gold.json
    python harness/harness.py --agent A B C --limit 5
    python harness/harness.py --agent C --context schema glossary   # semantic-layer ablation

Writes results/raw/<agent>[-<context>]_<timestamp>.jsonl (git-ignored) and prints a quick score summary.
--context only applies to Agent C: A and B carry their own semantic model on their platform.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agents"), str(ROOT / "eval")]
import scorers  # noqa: E402
from sql_tools import run_sql  # noqa: E402


def rows_from_sql(sql_list: list[str]) -> list | None:
    """Re-run the agent's LAST query on local DuckDB to get its result rows (Agent C only)."""
    if not sql_list:
        return None
    try:
        return run_sql(sql_list[-1], max_rows=1000)["rows"]
    except Exception:
        return None


async def ask_agent(agent: str, question: str, context_mode: str | None = None) -> dict:
    t0 = time.time()
    try:
        if agent == "C":
            from agent_c_sdk import ask

            r = await ask(question, verbose=False, context_mode=context_mode)
            usage = r.get("usage") or {}
            r.update(
                rows=rows_from_sql(r.get("sql", [])),
                input_tokens=usage.get("input_tokens"),
                output_tokens=usage.get("output_tokens"),
            )
        elif agent == "A":
            from agent_a_fabric import ask

            r = await ask(question)
        elif agent == "B":
            from agent_b_snowflake import ask

            r = await ask(question)
        else:
            raise ValueError(f"unknown agent {agent}")
        r.setdefault("error", None)
    except Exception as e:  # one failed question must not stop the run
        r = {"answer": "", "sql": [], "rows": None, "error": f"{type(e).__name__}: {e}"}
    r.setdefault("latency_s", round(time.time() - t0, 2))
    return r


async def run(agents: list[str], testset: Path, limit: int | None, contexts: list[str] | None = None) -> None:
    gold = json.loads(testset.read_text(encoding="utf-8"))[:limit]
    out_dir = ROOT / "results" / "raw"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")

    runs = [(a, c) for a in agents for c in ((contexts or [None]) if a == "C" else [None])]
    for agent, ctx in runs:
        label = f"{agent}-{ctx}" if ctx else agent
        path = out_dir / f"{label}_{stamp}.jsonl"
        totals: dict[str, list[float]] = {}
        with path.open("w", encoding="utf-8") as f:
            for q in gold:
                r = await ask_agent(agent, q["question"], context_mode=ctx)
                rec = {"agent": agent, "context_mode": ctx, "qid": q["id"], "question": q["question"], **r}
                for s in scorers.ALL:
                    v = s(rec, q)
                    rec[s.__name__] = v
                    if v is not None:
                        totals.setdefault(s.__name__, []).append(v)
                f.write(json.dumps(rec, default=str) + "\n")
                print(f"{label} {q['id']} result_match={rec['result_match']} numeric={rec['numeric_match']} "
                      f"{rec.get('latency_s')}s {'ERR ' + rec['error'] if rec.get('error') else ''}")
        summary = {k: round(sum(v) / len(v), 3) for k, v in totals.items()}
        print(f"== Agent {label}: {summary} -> {path}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--agent", nargs="+", default=["C"], choices=["A", "B", "C"])
    p.add_argument("--testset", default=str(ROOT / "testset" / "testset_v0.gold.json"))
    p.add_argument("--limit", type=int)
    p.add_argument("--context", nargs="+", choices=["schema", "glossary"],
                   help="Agent C context modes to run (one run per mode)")
    a = p.parse_args()
    asyncio.run(run(a.agent, Path(a.testset), a.limit, a.context))
