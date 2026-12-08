"""A standalone MCP server for the RetailBench data (week 2 hands-on; extended in week 11).

Unlike agent_c_sdk.py (an in-process server only that script can use), this runs as its own process over
stdio, so any MCP client can connect: Claude Code, the MCP Inspector, or your harness.

Try it:
    npx @modelcontextprotocol/inspector python agents/mcp_server.py      # click Tools > run_sql
    claude mcp add retail -- python agents/mcp_server.py                  # then ask Claude Code a data question

Week 11 tasks (MCP Advanced Topics): add
    - a resource  glossary://metrics  that returns glossary/glossary.yaml
    - a prompt    analyst_question(question)  that wraps a question with the analyst rules
"""
from __future__ import annotations

import json
import os
import sys

from mcp.server.mcpserver import MCPServer  # mcp 2.x (was FastMCP in 1.x)

sys.path.insert(0, os.path.dirname(__file__))
from sql_tools import UnsafeSQL, describe_schema, run_sql  # noqa: E402

mcp = MCPServer("retailbench")


@mcp.tool()
def query_retail_db(sql: str) -> str:
    """Run one read-only DuckDB SELECT query on the TPC-DS retail database.
    Returns JSON with columns and up to 50 rows."""
    try:
        return json.dumps(run_sql(sql))
    except UnsafeSQL as e:
        return f"Query rejected: {e}"
    except Exception as e:  # SQL errors go back to the client so the model can fix the query
        return f"SQL error: {e}"


@mcp.tool()
def list_tables() -> str:
    """List every table and its columns, one line per table."""
    return describe_schema()


if __name__ == "__main__":
    mcp.run()  # stdio transport by default
