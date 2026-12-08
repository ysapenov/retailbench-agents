"""Small helper for calling a remote MCP server over streamable HTTP (mcp Python SDK 2.x).

Used by Agent A (Fabric) and Agent B (Snowflake). In mcp 2.x, headers go on an httpx2 client that you pass
to streamable_http_client, which yields (read, write); result fields are snake_case (is_error, input_schema).
"""
from __future__ import annotations

from mcp import ClientSession
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client


async def call_remote_tool(url: str, headers: dict[str, str], question: str,
                           tool_name: str | None = None, arg_name: str | None = None) -> tuple[str, bool]:
    """Call one tool with the question. If tool_name/arg_name are None, use the first tool and its first argument.
    Returns (text, is_error)."""
    async with create_mcp_http_client(headers=headers) as http:
        async with streamable_http_client(url, http_client=http) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                if tool_name is None or arg_name is None:
                    tools = (await session.list_tools()).tools
                    tool = next(t for t in tools if tool_name in (None, t.name))
                    tool_name = tool.name
                    arg_name = arg_name or next(iter(tool.input_schema["properties"]))
                result = await session.call_tool(tool_name, {arg_name: question})
    text = "\n".join(b.text for b in result.content if getattr(b, "type", "") == "text")
    return text, bool(getattr(result, "is_error", False))
