"""Agent A (week 4): a published Fabric data agent, called through its MCP server.

Prerequisites
- The data agent is PUBLISHED (the MCP endpoint does not work for drafts).
- `az login` with an account that can read the workspace and the agent.
- FABRIC_WORKSPACE_ID and FABRIC_DATA_AGENT_ID in .env (never commit them).

Based on Microsoft's sample (which uses mcp 1.x names; this repo uses mcp 2.x via agents/mcp_client.py):
https://learn.microsoft.com/en-us/fabric/data-science/data-agent-mcp-server
"""
from __future__ import annotations

import asyncio
import os
import sys
import time

from azure.identity import AzureCliCredential
from dotenv import load_dotenv
sys.path.insert(0, os.path.dirname(__file__))
from mcp_client import call_remote_tool  # noqa: E402

load_dotenv()
SCOPE = "https://api.fabric.microsoft.com/.default"
_credential = AzureCliCredential()


def _url() -> str:
    ws, agent = os.environ["FABRIC_WORKSPACE_ID"], os.environ["FABRIC_DATA_AGENT_ID"]
    return f"https://api.fabric.microsoft.com/v1/mcp/workspaces/{ws}/dataagents/{agent}/agent"


async def ask(question: str) -> dict:
    token = _credential.get_token(SCOPE).token
    headers = {"Authorization": f"Bearer {token}"}
    t0 = time.time()
    # The agent exposes one tool; call_remote_tool discovers its name and argument with tools/list.
    text, is_error = await call_remote_tool(_url(), headers, question)
    return {
        "answer": text,
        "sql": [],  # the MCP answer is text; save SQL from the Fabric UI run steps when debugging
        "rows": None,
        "latency_s": round(time.time() - t0, 2),
        "error": "tool returned is_error" if is_error else None,
    }


if __name__ == "__main__":
    print(asyncio.run(ask(" ".join(sys.argv[1:]) or "What was total store net sales in 2001?")))
