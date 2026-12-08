-- Week 6: Cortex Agent over the semantic view, exposed through a Snowflake-managed MCP server.
-- References:
--   https://docs.snowflake.com/en/sql-reference/sql/create-agent
--   https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-agents-mcp
USE ROLE RETAILBENCH_ROLE;
USE WAREHOUSE RETAILBENCH_WH;
USE SCHEMA RETAILBENCH.AGENTS;

CREATE OR REPLACE AGENT RETAIL_AGENT
  COMMENT = 'RetailBench Agent B'
  FROM SPECIFICATION
  $$
  models:
    orchestration: auto
  instructions:
    response: "Answer concisely, state the time period and the metric definition used. If the data cannot answer, say so."
    orchestration: "Use RetailAnalyst for every question about sales, profit, units, stores, items or dates."
  tools:
    - tool_spec:
        type: "cortex_analyst_text_to_sql"
        name: "RetailAnalyst"
        description: "Text-to-SQL over the RetailBench TPC-DS semantic view"
  tool_resources:
    RetailAnalyst:
      semantic_view: "RETAILBENCH.AGENTS.RETAIL_SV"
  $$;

CREATE OR REPLACE MCP SERVER RETAILBENCH_MCP
  FROM SPECIFICATION $$
  tools:
    - title: "RetailBench Cortex Agent"
      name: "retail_agent"
      type: "CORTEX_AGENT_RUN"
      identifier: "RETAILBENCH.AGENTS.RETAIL_AGENT"
      description: "Answers retail business questions over TPC-DS data."
    - title: "RetailBench semantic view (Analyst only)"
      name: "retail-analyst"
      type: "CORTEX_ANALYST_MESSAGE"
      identifier: "RETAILBENCH.AGENTS.RETAIL_SV"
      description: "Returns the SQL Cortex Analyst generates; use it to log SQL for failure analysis."
  $$;
-- CREATE OR REPLACE drops grants on the MCP server: re-grant here if another role calls it.

-- Programmatic access token for the harness, limited to this role (copy it once; it is shown only now).
-- ALTER USER <your_user> ADD PROGRAMMATIC ACCESS TOKEN RETAILBENCH_PAT
--   ROLE_RESTRICTION = 'RETAILBENCH_ROLE' DAYS_TO_EXPIRY = 60;
