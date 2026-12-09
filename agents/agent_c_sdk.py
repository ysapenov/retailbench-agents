"""Agent C, version 1 (week 2): the same agent on the Claude Agent SDK.

What changes from version 0:
- The SDK runs the agent loop for you (no while-loop, no tool_result bookkeeping).
- Your tool is served by an in-process MCP server. Its full name is mcp__retail__run_sql.
- tools=[] removes the built-in Claude Code tools (Bash, Read, Write...), so the agent can only query.

Run:
    python agents/agent_c_sdk.py "Which 5 stores had the highest net profit in 2001?"
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    ToolAnnotations,
    ToolUseBlock,
    create_sdk_mcp_server,
    query,
    tool,
)
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(__file__))
from context import build_system  # same instructions as version 0  # noqa: E402
from sql_tools import UnsafeSQL, describe_schema, run_sql  # noqa: E402

load_dotenv()
MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")


@tool(
    "run_sql",
    "Run one read-only DuckDB SELECT query on the TPC-DS retail database and return columns "
    "and up to 50 rows as JSON. Use it to look up any number you report.",
    {"sql": str},
    annotations=ToolAnnotations(readOnlyHint=True),
)
async def run_sql_tool(args: dict[str, Any]) -> dict[str, Any]:
    try:
        result = run_sql(args["sql"])
        return {"content": [{"type": "text", "text": json.dumps(result)}]}
    except UnsafeSQL as e:
        return {"content": [{"type": "text", "text": f"Query rejected: {e}"}], "is_error": True}
    except Exception as e:
        return {"content": [{"type": "text", "text": f"SQL error: {e}"}], "is_error": True}


retail_server = create_sdk_mcp_server(name="retail", version="0.1.0", tools=[run_sql_tool])


async def ask(question: str, verbose: bool = True, context_mode: str | None = None) -> dict:
    """context_mode: 'schema' or 'glossary' (see context.py); defaults to $CONTEXT_MODE or 'schema'."""
    options = ClaudeAgentOptions(
        model=MODEL,
        system_prompt=build_system(context_mode, schema=describe_schema()),
        mcp_servers={"retail": retail_server},
        tools=[],  # no built-in tools
        allowed_tools=["mcp__retail__run_sql"],
        max_turns=10,
    )
    sql_log: list[str] = []
    final: ResultMessage | None = None
    async for message in query(prompt=question, options=options):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, ToolUseBlock) and block.name.endswith("run_sql"):
                    sql_log.append(block.input.get("sql", ""))
                    if verbose:
                        print(f"[tool] {block.input.get('sql', '')[:200]}")
        elif isinstance(message, ResultMessage):
            final = message
    if final is None:
        return {"answer": "[no result]", "sql": sql_log}
    return {
        "answer": final.result or "",
        "sql": sql_log,
        "usage": final.usage,
        "cost_usd": final.total_cost_usd,
        "latency_s": round(final.duration_ms / 1000, 2),
        "turns": final.num_turns,
    }


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "What was total store sales revenue in 2002?"
    r = asyncio.run(ask(q))
    print("\n" + r["answer"])
    print(f"\ncost ${r.get('cost_usd')} | {r.get('latency_s')} s | turns {r.get('turns')}")
