"""Run a Claude Agent SDK coding agent on Spider 2.0-DBT tasks.

Each task is an unfinished dbt project over a DuckDB file. The agent reads the YAML specs,
writes the missing SQL models and runs dbt; the benchmark then compares the tables it built with
gold tables. See README.md in this folder for setup.

Usage:
    python external/spider2_dbt/run.py --spider2 ../Spider2/spider2-dbt --run-name opus-v1 --limit 3
    python external/spider2_dbt/run.py --spider2 ../Spider2/spider2-dbt --run-name opus-v1 --ids airbnb001 f1001
    python external/spider2_dbt/run.py --spider2 ../Spider2/spider2-dbt --run-name opus-v1            # all tasks

Outputs (git-ignored), per run:
    external/spider2_dbt/runs/<run-name>/work/<id>/          the agent's copy of the project
    external/spider2_dbt/runs/<run-name>/traces/<id>.json    turns, cost, latency, tool calls, blocked calls
    external/spider2_dbt/runs/<run-name>/submission/         the official submission layout for evaluate.py
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import duckdb
import yaml
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from policy import check_tool  # noqa: E402

load_dotenv()
MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
MAX_ROWS = 50

SYSTEM = """You are an analytics engineer finishing an incomplete dbt project that runs on DuckDB.
You are working in {workdir}. Everything you need is in this directory.

How to work:
1. Read dbt_project.yml and the YAML files under models/. They define the models the task needs:
   names, columns and descriptions. Find models that are declared in YAML but have no SQL file,
   or whose SQL file is clearly unfinished.
2. Explore the source data with the query_duckdb tool (read-only SQL on {db_name}). Check column
   names, grain, NULLs and join keys before writing SQL.
3. Write the missing models as .sql files under models/. Match the column names and order that the
   YAML declares. Reuse existing refs, sources and macros.
4. Run `dbt run` (or `dbt build`) and fix every error. Then query the new tables to check row counts
   and a few values against the task description.
5. YAML files are the specification: do not edit them. Do not edit the .duckdb file directly.
6. Only these shell commands work: dbt run|build|compile|test|ls|parse|show, ls, cat, head, tail,
   wc, find, grep. One command per call, no pipes or redirects. Packages are already installed.
7. When every required model builds, reply with a short summary of the models you wrote."""


def load_tasks(spider2: Path) -> list[dict]:
    path = spider2 / "examples" / "spider2-dbt.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def find_db(workdir: Path) -> Path | None:
    """The DuckDB file named in the project's profiles.yml (falls back to the only .duckdb file)."""
    prof = workdir / "profiles.yml"
    if prof.exists():
        cfg = yaml.safe_load(prof.read_text(encoding="utf-8")) or {}
        for profile in cfg.values():
            if not isinstance(profile, dict):
                continue
            outputs = profile.get("outputs", {})
            target = outputs.get(profile.get("target")) or next(iter(outputs.values()), {})
            if target.get("type") == "duckdb" and target.get("path"):
                p = (workdir / target["path"]).resolve()
                if p.exists():
                    return p
    found = sorted(workdir.glob("*.duckdb"))
    return found[0] if len(found) == 1 else None


def query_duckdb(db: Path, sql: str, max_rows: int = MAX_ROWS) -> dict:
    """Read-only query. The connection is opened and closed per call so `dbt run` can take the write lock."""
    cleaned = sql.strip().rstrip(";")
    if ";" in cleaned:
        raise ValueError("Only one statement per call.")
    con = duckdb.connect(str(db), read_only=True,
                         config={"enable_external_access": False, "lock_configuration": True})
    try:
        cur = con.execute(cleaned)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(max_rows + 1)
    finally:
        con.close()
    return {"columns": cols, "rows": [[str(v) if v is not None else None for v in r] for r in rows[:max_rows]],
            "truncated": len(rows) > max_rows}


def make_hook(workdir: Path, blocked: list):
    async def pre_tool_use(input_data: dict, tool_use_id: str | None, context: Any) -> dict:
        ok, reason = check_tool(input_data.get("tool_name", ""), input_data.get("tool_input") or {}, workdir)
        if ok:
            return {}
        blocked.append({"tool": input_data.get("tool_name"), "input": input_data.get("tool_input"), "reason": reason})
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": reason}}

    return pre_tool_use


async def solve(task: dict, spider2: Path, run_dir: Path, max_turns: int, budget: float | None) -> dict:
    from claude_agent_sdk import (
        AssistantMessage,
        ClaudeAgentOptions,
        HookMatcher,
        ResultMessage,
        ToolUseBlock,
        create_sdk_mcp_server,
        query,
        tool,
    )

    iid = task["instance_id"]
    src = spider2 / "examples" / iid
    workdir = run_dir / "work" / iid
    if workdir.exists():
        shutil.rmtree(workdir)
    shutil.copytree(src, workdir)
    db = find_db(workdir)
    if db is None:
        return {"instance_id": iid, "error": "no DuckDB file found; did you run Spider2's setup.py?"}

    @tool("query_duckdb", f"Run one read-only SQL query on {db.name} and return up to {MAX_ROWS} rows.", {"sql": str})
    async def query_tool(args: dict) -> dict:
        try:
            return {"content": [{"type": "text", "text": json.dumps(query_duckdb(db, args["sql"]))}]}
        except Exception as e:
            return {"content": [{"type": "text", "text": f"SQL error: {e}"}], "is_error": True}

    blocked: list = []
    options = ClaudeAgentOptions(
        model=MODEL,
        system_prompt=SYSTEM.format(workdir=workdir, db_name=db.name),
        cwd=str(workdir),
        mcp_servers={"spider": create_sdk_mcp_server(name="spider", version="0.1.0", tools=[query_tool])},
        tools=["Read", "Write", "Edit", "Glob", "Grep", "Bash", "TodoWrite"],
        allowed_tools=["Read", "Write", "Edit", "Glob", "Grep", "Bash", "TodoWrite", "mcp__spider__query_duckdb"],
        hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[make_hook(workdir, blocked)])]},
        setting_sources=[],  # ignore the user's own Claude settings, so every run is the same
        max_turns=max_turns,
        max_budget_usd=budget,
    )
    calls: dict[str, int] = {}
    final = None
    t0 = time.time()
    try:
        async for msg in query(prompt=task["instruction"], options=options):
            if isinstance(msg, AssistantMessage):
                for b in msg.content:
                    if isinstance(b, ToolUseBlock):
                        calls[b.name] = calls.get(b.name, 0) + 1
            elif isinstance(msg, ResultMessage):
                final = msg
        error = None
    except Exception as e:  # one failed task must not stop the run
        error = f"{type(e).__name__}: {e}"
    return {
        "instance_id": iid,
        "db_file": db.name,
        "answer": getattr(final, "result", None),
        "turns": getattr(final, "num_turns", None),
        "cost_usd": getattr(final, "total_cost_usd", None),
        "latency_s": round(time.time() - t0, 1),
        "tool_calls": calls,
        "blocked_calls": blocked,
        "error": error,
    }


def write_submission(run_dir: Path, traces: list[dict]) -> Path:
    """Official layout: submission/<id>/<db>.duckdb + results_metadata.jsonl (answer_type 'file')."""
    sub = run_dir / "submission"
    sub.mkdir(parents=True, exist_ok=True)
    lines = []
    for t in traces:
        iid, db = t["instance_id"], t.get("db_file")
        src = run_dir / "work" / iid / db if db else None
        if not src or not src.exists():
            continue
        (sub / iid).mkdir(exist_ok=True)
        shutil.copy2(src, sub / iid / db)
        lines.append(json.dumps({"instance_id": iid, "answer_type": "file", "answer_or_path": db}))
    (sub / "results_metadata.jsonl").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return sub


async def main_async(a: argparse.Namespace) -> None:
    spider2 = Path(a.spider2).resolve()
    tasks = load_tasks(spider2)
    if a.ids:
        tasks = [t for t in tasks if t["instance_id"] in set(a.ids)]
    tasks = tasks[: a.limit] if a.limit else tasks
    run_dir = HERE / "runs" / a.run_name
    (run_dir / "traces").mkdir(parents=True, exist_ok=True)
    traces = []
    for t in tasks:
        trace_path = run_dir / "traces" / f"{t['instance_id']}.json"
        if trace_path.exists() and not a.overwrite:
            traces.append(json.loads(trace_path.read_text(encoding="utf-8")))
            print(f"skip {t['instance_id']} (done; --overwrite to redo)")
            continue
        r = await solve(t, spider2, run_dir, a.max_turns, a.budget)
        trace_path.write_text(json.dumps(r, indent=2, default=str), encoding="utf-8")
        traces.append(r)
        print(f"{r['instance_id']}: turns={r.get('turns')} cost=${r.get('cost_usd')} {r.get('latency_s')}s "
              f"blocked={len(r.get('blocked_calls') or [])} {'ERR ' + r['error'] if r.get('error') else ''}")
    sub = write_submission(run_dir, traces)
    print(f"\nSubmission: {sub}\nScore it:   python external/spider2_dbt/evaluate.py --spider2 {a.spider2} "
          f"--run-name {a.run_name}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--spider2", required=True, help="path to Spider2/spider2-dbt (after its setup.py)")
    p.add_argument("--run-name", required=True)
    p.add_argument("--ids", nargs="+")
    p.add_argument("--limit", type=int)
    p.add_argument("--max-turns", type=int, default=60)
    p.add_argument("--budget", type=float, help="max USD per task (stops the agent when reached)")
    p.add_argument("--overwrite", action="store_true")
    asyncio.run(main_async(p.parse_args()))


if __name__ == "__main__":
    main()
