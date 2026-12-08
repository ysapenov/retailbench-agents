import asyncio

import mcp_server  # noqa: E402


def test_tools_registered():
    tools = asyncio.run(mcp_server.mcp.list_tools())
    assert {t.name for t in tools} == {"query_retail_db", "list_tables"}


def test_rejects_writes():
    assert mcp_server.query_retail_db("drop table store").startswith("Query rejected")


def test_sql_error_is_returned_not_raised():
    assert mcp_server.query_retail_db("select * from no_such_table").startswith("SQL error")
