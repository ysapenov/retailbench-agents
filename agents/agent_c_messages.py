"""Agent C, version 0 (week 1): a hand-written tool-use loop on the Claude API.

Why write the loop by hand first? It shows every step that frameworks hide:
  1. you send the question plus a tool definition (name, description, JSON schema);
  2. Claude answers with stop_reason == "tool_use" and a tool_use block (the SQL it wants to run);
  3. you run the tool and send back a tool_result block with the same tool_use_id;
  4. repeat until stop_reason == "end_turn".

Run:
    python agents/agent_c_messages.py "Which 5 stores had the highest net profit in 2001?"
"""
from __future__ import annotations

import json
import os
import sys
import time

import anthropic
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(__file__))
from sql_tools import UnsafeSQL, describe_schema, run_sql  # noqa: E402

load_dotenv()
MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")
MAX_STEPS = 8

SYSTEM = """You are a retail data analyst. Answer business questions by querying a DuckDB database
with the TPC-DS retail schema. Use the run_sql tool; never guess numbers.
Rules:
- DuckDB SQL dialect. Join fact tables to date_dim on *_sold_date_sk = d_date_sk for dates.
- If the question is ambiguous or cannot be answered from the schema, say so instead of guessing.
- Finish with a short answer, then a line 'SQL:' followed by the final query you relied on.

Schema (table(columns)):
{schema}"""

TOOLS = [
    {
        "name": "run_sql",
        "description": (
            "Run one read-only DuckDB SELECT query on the TPC-DS retail database and return "
            "columns and up to 50 rows as JSON. Use it to look up any number you report."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"sql": {"type": "string", "description": "A single SELECT or WITH query"}},
            "required": ["sql"],
            "additionalProperties": False,
        },
        "strict": True,
    }
]


def execute_tool(name: str, tool_input: dict) -> tuple[str, bool]:
    """Return (content, is_error)."""
    if name != "run_sql":
        return f"Unknown tool {name}", True
    try:
        return json.dumps(run_sql(tool_input["sql"])), False
    except UnsafeSQL as e:
        return f"Query rejected: {e}", True
    except Exception as e:  # SQL errors go back to Claude so it can fix the query
        return f"SQL error: {e}", True


def ask(question: str, verbose: bool = True) -> dict:
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    system = SYSTEM.format(schema=describe_schema())
    messages = [{"role": "user", "content": question}]
    sql_log, usage = [], {"input_tokens": 0, "output_tokens": 0}
    t0 = time.time()

    for step in range(MAX_STEPS):
        # beta endpoint only for server-side fallbacks: if a safety classifier declines,
        # the API retries on a fallback model instead of failing the run.
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=system,
            tools=TOOLS,
            messages=messages,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        usage["input_tokens"] += response.usage.input_tokens
        usage["output_tokens"] += response.usage.output_tokens

        if response.stop_reason == "refusal":
            return {"answer": "[refused]", "sql": sql_log, "usage": usage, "latency_s": round(time.time() - t0, 2)}

        # Always append the full content (it may include thinking blocks).
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":
            text = "".join(b.text for b in response.content if b.type == "text")
            return {"answer": text, "sql": sql_log, "usage": usage, "latency_s": round(time.time() - t0, 2)}

        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                if verbose:
                    print(f"[step {step}] run_sql: {block.input.get('sql', '')[:200]}")
                sql_log.append(block.input.get("sql", ""))
                content, is_error = execute_tool(block.name, block.input)
                tool_results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": is_error}
                )
        # All results for one assistant turn go back in ONE user message.
        messages.append({"role": "user", "content": tool_results})

    return {"answer": "[stopped: too many steps]", "sql": sql_log, "usage": usage,
            "latency_s": round(time.time() - t0, 2)}


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "What was total store sales revenue in 2002?"
    result = ask(q)
    print("\n" + result["answer"])
    print(f"\n{result['usage']} | {result['latency_s']} s")
