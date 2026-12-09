"""Braintrust experiment for one agent (week 7).

Usage:
    export BRAINTRUST_API_KEY=...            # or put it in .env
    AGENT=C python eval/bt_eval.py           # one experiment per agent: A, B or C
    AGENT=C LIMIT=20 python eval/bt_eval.py  # the CI smoke eval uses LIMIT=20
    AGENT=C CONTEXT_MODE=glossary python eval/bt_eval.py   # ablation arm (schema is the default)

Each test-set question becomes one Braintrust case: input = question, expected = gold record,
metadata = category and difficulty (so you can filter and group in the Braintrust UI).
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from braintrust import Eval
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "eval"), str(ROOT / "agents")]
import scorers  # noqa: E402
from harness import ask_agent  # noqa: E402

load_dotenv()
AGENT = os.getenv("AGENT", "C")
CONTEXT_MODE = os.getenv("CONTEXT_MODE") if AGENT == "C" else None
LIMIT = int(os.getenv("LIMIT", "0")) or None
TESTSET = Path(os.getenv("TESTSET", ROOT / "testset" / "testset_v0.gold.json"))


def data():
    for q in json.loads(TESTSET.read_text(encoding="utf-8"))[:LIMIT]:
        yield {
            "input": q["question"],
            "expected": q,
            "metadata": {"qid": q["id"], "category": q["category"], "difficulty": q["difficulty"],
                         "tags": q.get("tags", [])},
        }


async def task(question: str, hooks=None):
    out = await ask_agent(AGENT, question, context_mode=CONTEXT_MODE)
    if hooks is not None:  # numbers you want to chart per case
        hooks.metadata["latency_s"] = out.get("latency_s")
        hooks.metadata["cost_usd"] = out.get("cost_usd")
    return out


def _wrap(fn):
    def scorer(input, output, expected, **kwargs):  # Braintrust passes these by name
        return fn(output, expected)

    scorer.__name__ = fn.__name__
    return scorer


Eval(
    os.getenv("BRAINTRUST_PROJECT", "RetailBench-Agents"),
    experiment_name=f"agent-{AGENT}{'-' + CONTEXT_MODE if CONTEXT_MODE else ''}-{TESTSET.stem}",
    data=data,
    task=task,
    scores=[_wrap(s) for s in scorers.ALL],
    metadata={"agent": AGENT, "context_mode": CONTEXT_MODE, "testset": TESTSET.name},
    max_concurrency=2,
)
