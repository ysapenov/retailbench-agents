# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project rules

- Use only public, synthetic TPC-DS data (generated locally by DuckDB). Never add company data.
- Never write employer names, workspace IDs, account URLs or other identifiers into the repo. They belong in `.env` (git-ignored) or `private/` (git-ignored). This is a public repo.
- The SQL tools stay read-only. Don't weaken `check_sql`, `SAFE_CONFIG` or the `read_only=True` connection in `agents/sql_tools.py`. If you add a check, add a test in `tests/test_sql_tools.py`.
- Run `pytest -q tests` before every commit.

## Commands

```bash
# Windows PowerShell: .venv\Scripts\Activate.ps1   (bash: source .venv/bin/activate)
pip install -r requirements.txt
python data/generate_tpcds.py --sf 1                  # writes data/tpcds.duckdb + data/parquet/ (git-ignored), schema.md, manifest.json
python testset/build_gold.py testset/testset_v0.yaml  # runs gold_sql, writes testset_v0.gold.json (commit both)

pytest -q tests                                        # all unit tests; no API key, no generated data needed
pytest -q tests/test_sql_tools.py                      # one file
pytest -q tests/test_sql_tools.py::test_name           # one test
pytest -q tests/test_testset_sql.py -k q003            # one parametrised case

python agents/agent_c_messages.py "question"           # Agent C v0 (hand-written loop); costs API money
python agents/agent_c_sdk.py "question"                # Agent C v1 (Claude Agent SDK)
CONTEXT_MODE=glossary python agents/agent_c_messages.py "question"

python harness/harness.py --agent C --context schema glossary   # ablation runs -> results/raw/*.jsonl
python eval/ablation.py --out results/ablation.md                # paired report (McNemar)
AGENT=C LIMIT=20 python eval/bt_eval.py                          # Braintrust experiment

cd dbt && dbt build --profiles-dir .                   # dbt exercises (weeks 9-10)
```

There is no linter or build step. CI (`.github/workflows/smoke-eval.yml`) runs `pytest -q tests` on Python 3.12 on every push and PR. A 20-question smoke eval runs on PRs only when the `ANTHROPIC_API_KEY` and `BRAINTRUST_API_KEY` secrets exist.

## Architecture

The project benchmarks three data agents on the same retail questions over TPC-DS:
- A: Microsoft Fabric data agent (`agents/agent_a_fabric.py`)
- B: Snowflake Cortex Agent (`agents/agent_b_snowflake.py`)
- C: a Claude baseline

A and B are remote. They're called over MCP streamable HTTP through `agents/mcp_client.py` (mcp 2.x API: snake_case fields, headers on an httpx2 client).

**Agent C and its context.** Both versions of Agent C share one tool, `sql_tools.run_sql`, and one system prompt from `agents/context.py`:
- `agent_c_messages.py` is a manual tool-use loop, capped at `MAX_STEPS`.
- `agent_c_sdk.py` runs the same tool as an in-process SDK MCP server, `mcp__retail__run_sql`, with built-in tools disabled.

`context.build_system(mode)` is the independent variable of the semantic-layer ablation:
- `schema` mode: rules plus table and column names.
- `glossary` mode: the same, plus `glossary/glossary.yaml` rendered as text. The convention bullets are parsed from the YAML's header comments, so keep their `#   - ` format.

**Safety layers in `sql_tools.py`**, in order:
1. A read-only DuckDB connection.
2. `enable_external_access=false`, locked, so queries can't read `.env` or reach the network.
3. A single SELECT/WITH statement, with forbidden keywords checked after string literals are stripped.
4. Results capped at `MAX_ROWS` (50).

**Test set → gold → scoring.**
- `testset/testset_v*.yaml` is edited by hand. It holds questions, `gold_sql`, category, tolerance and tags; `glossary` tags mark questions whose answer depends on a definition.
- `build_gold.py` validates the YAML and writes the `.gold.json`.
- `harness/harness.py` gives every agent the same `ask(question) -> dict` interface and writes JSONL to `results/raw/` (git-ignored). For Agent C it re-runs the agent's last SQL to get result rows.
- `eval/scorers.py`: `result_match` compares rows against gold and is the primary score; `numeric_match` and `abstention` are secondary. Unanswerable questions are correct only when the agent abstains.

**One semantic model, three copies that must agree.**
- `semantic/retailbench.ossie.yaml` (Apache Ossie) is the source the Fabric and Snowflake semantic layers are generated from.
- `glossary/glossary.yaml` holds the same metrics for Agent C.
- `tests/test_ossie_model.py` enforces the same names, synonyms and computed values across both files. When you change a metric, change both.
- `eval/ossie_parity.py` checks the converted platform layers; `eval/consistency.py` compares A and B answers.

**Tests never touch real data.**
- `tests/conftest.py` builds a tiny fake TPC-DS database in `tmp_path`.
- `tests/test_testset_sql.py` binds every `gold_sql` against the empty schema in `tests/tpcds_schema.sql`, so a column typo fails in CI before any API spend. If you add a TPC-DS table or column to a gold query, it must exist there.
- Modules import each other through `sys.path` inserts (`agents/`, `eval/`, `testset/`, `harness/`), not as packages.

**Spider 2.0-DBT** (`external/spider2_dbt/`) is a separate coding-agent benchmark. `policy.py` is a PreToolUse hook policy: paths stay inside the task dir, YAML is read-only, only allow-listed Bash commands run, and there are no network tools. It has no SDK imports, so it's fully unit-tested.

## Gotchas

- DuckDB 2.x: relations returned by `con.sql(...)` have no `fetchone()`. Use `con.execute(...).fetchone()` or `.fetchall()`.
- On Windows, printing DuckDB tables or non-ASCII text can raise `UnicodeEncodeError` under cp1252. Set `PYTHONUTF8=1`.
- The model is set by `CLAUDE_MODEL` (default `claude-opus-5-5`; CI uses `claude-sonnet-5-5`). Agent runs cost money, but unit tests don't.
