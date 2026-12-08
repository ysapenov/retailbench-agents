"""Agent B (week 6): a Snowflake Cortex Agent, called through a Snowflake-managed MCP server.

Prerequisites (see snowflake/04_agent_and_mcp.sql)
- An MCP server object that exposes the Cortex Agent as a CORTEX_AGENT_RUN tool.
- A programmatic access token (PAT) for a least-privileged role, in SNOWFLAKE_PAT.

Docs: https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-agents-mcp
"""
from __future__ import annotations

import asyncio
import os
import sys
import time

from dotenv import load_dotenv
sys.path.insert(0, os.path.dirname(__file__))
from mcp_client import call_remote_tool  # noqa: E402

load_dotenv()


def _url() -> str:
    acct = os.environ["SNOWFLAKE_ACCOUNT_URL"].replace("_", "-").removeprefix("https://")
    db, schema, name = (os.environ[k] for k in ("SNOWFLAKE_MCP_DB", "SNOWFLAKE_MCP_SCHEMA", "SNOWFLAKE_MCP_SERVER"))
    return f"https://{acct}/api/v2/databases/{db}/schemas/{schema}/mcp-servers/{name}"


async def ask(question: str) -> dict:
    headers = {
        "Authorization": f"Bearer {os.environ['SNOWFLAKE_PAT']}",
        "X-Snowflake-Authorization-Token-Type": "PROGRAMMATIC_ACCESS_TOKEN",
    }
    tool_name = os.getenv("SNOWFLAKE_AGENT_TOOL", "retail_agent")
    t0 = time.time()
    # Agent tools take "text"; the Analyst tool (retail-analyst) takes "message".
    text, is_error = await call_remote_tool(_url(), headers, question, tool_name=tool_name, arg_name="text")
    return {
        "answer": text,
        "sql": [],  # week 6 task: parse the SQL the agent ran out of the response and store it here
        "rows": None,
        "latency_s": round(time.time() - t0, 2),
        "error": "tool returned is_error" if is_error else None,
    }


if __name__ == "__main__":
    print(asyncio.run(ask(" ".join(sys.argv[1:]) or "What was total store net sales in 2001?")))
