# RetailBench-Agents

One retail test set, two enterprise data agents, one evaluation harness.

This project compares a **Microsoft Fabric data agent** (Agent A) and a **Snowflake Cortex Agent** (Agent B)
on the same business questions over the public **TPC-DS** retail schema, with a **Claude Agent SDK** baseline
(Agent C). Every run is a **Braintrust** experiment.

> All data is synthetic and public (TPC-DS, generated with DuckDB). No company data is used.

## Layout

| Path | What it holds | Week |
|---|---|---|
| `data/generate_tpcds.py` | Generates TPC-DS with DuckDB, exports Parquet, writes `data/schema.md` | 1 |
| `agents/agent_c_messages.py` | Agent C v0: a hand-written tool-use loop on the Claude API | 1 |
| `agents/agent_c_sdk.py` | Agent C v1: the same agent on the Claude Agent SDK | 2 |
| `agents/mcp_server.py` | Standalone MCP server (stdio) for Claude Code and the MCP Inspector | 2, 11 |
| `agents/sql_tools.py` | Read-only SQL tool shared by Agent C versions | 1-2 |
| `glossary/glossary.yaml` | Shared metric definitions (names, formulas, synonyms) | 2 |
| `testset/` | Questions, gold SQL, gold answers, tags | 3, 7 |
| `agents/agent_a_fabric.py` | Calls the published Fabric data agent through MCP | 4 |
| `snowflake/*.sql` | Database, role, warehouse, resource monitor, semantic view, MCP server | 5-6 |
| `agents/agent_b_snowflake.py` | Calls the Cortex Agent through the Snowflake-managed MCP server | 6 |
| `harness/harness.py` | One interface for A, B and C; saves answer, SQL, latency, tokens | 6 |
| `eval/` | Scorers and the Braintrust eval | 7-8 |
| `dbt/` | dbt-duckdb project + 10 hands-on exercises with solutions | 9-10 |
| `.github/workflows/smoke-eval.yml` | 20-question smoke eval on every pull request | 9 |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python data/generate_tpcds.py --sf 1                # ~1-3 min, writes data/tpcds.duckdb + data/parquet/
python testset/build_gold.py testset/testset_v0.yaml # runs gold SQL, fills gold answers
cp .env.example .env                                # then add your keys
python agents/agent_c_messages.py "Which 5 stores had the highest net profit in 2001?"
```

## Results

Coming in week 7. See `results/README.md`.

## License

MIT (code). TPC-DS is a benchmark of the TPC; data is generated locally by the DuckDB `tpcds` extension.
