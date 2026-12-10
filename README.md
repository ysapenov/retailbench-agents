# RetailBench-Agents

One retail test set, two enterprise data agents, one evaluation harness.

This project compares a **Microsoft Fabric data agent** (Agent A) and a **Snowflake Cortex Agent** (Agent B)
on the same business questions over the public **TPC-DS** retail schema, with a **Claude Agent SDK** baseline
(Agent C). Every run is a **Braintrust** experiment.

It runs three experiments on top of that harness:

1. **Semantic-layer ablation.** Does giving the agent the business glossary (metric formulas, synonyms, traps) make it more accurate than schema alone? The same agent, model and questions run under both conditions, scored question by question.
2. **[Spider 2.0-DBT](external/spider2_dbt/).** The DBT track of the public Spider 2.0 benchmark: 68 unfinished dbt projects that a guarded Claude Agent SDK coding agent has to finish.
3. **[One semantic model, two platforms](semantic/).** Both semantic layers are generated from one [Apache Ossie](https://ossie.apache.org/) model. Do the converted layers compute the same metrics, and do the two agents give the same answers?

> All data is synthetic and public (TPC-DS, generated with DuckDB). No company data is used.

## Layout

| Path | What it holds | Week |
|---|---|---|
| `data/generate_tpcds.py` | Generates TPC-DS with DuckDB, exports Parquet, writes `data/schema.md` | 1 |
| `agents/agent_c_messages.py` | Agent C v0: a hand-written tool-use loop on the Claude API | 1 |
| `agents/agent_c_sdk.py` | Agent C v1: the same agent on the Claude Agent SDK | 2 |
| `agents/mcp_server.py` | Standalone MCP server (stdio) for Claude Code and the MCP Inspector | 2, 11 |
| `agents/sql_tools.py` | Read-only SQL tool shared by Agent C versions | 1-2 |
| `agents/context.py` | What Agent C knows up front: `schema` or `glossary` mode (the ablation's variable) | 2, 7 |
| `glossary/glossary.yaml` | Shared metric definitions (names, formulas, synonyms) | 2 |
| `semantic/retailbench.ossie.yaml` | The same metrics as one Apache Ossie model: the source for both platforms | 3-5 |
| `testset/` | Questions, gold SQL, gold answers, tags | 3, 7 |
| `agents/agent_a_fabric.py` | Calls the published Fabric data agent through MCP | 4 |
| `snowflake/*.sql` | Database, role, warehouse, resource monitor, semantic view, MCP server | 5-6 |
| `agents/agent_b_snowflake.py` | Calls the Cortex Agent through the Snowflake-managed MCP server | 6 |
| `harness/harness.py` | One interface for A, B and C; saves answer, SQL, latency, tokens | 6 |
| `eval/` | Scorers, the Braintrust eval and `ablation.py` (paired comparison, McNemar exact test) | 7-8 |
| `eval/ossie_parity.py`, `eval/consistency.py` | Metric parity across converted layers; A-vs-B answer agreement | 9 |
| `external/spider2_dbt/` | Spider 2.0-DBT runner with a tool-policy hook, and scoring with the official matcher | 10-11 |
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
CONTEXT_MODE=glossary python agents/agent_c_messages.py "What was our AOV in 2001?"
pytest -q tests                                     # 114 tests, no API key needed
```

## Experiment 1: semantic-layer ablation

**Question.** How much of a data agent's accuracy comes from business context rather than the model? Vendors report big gains from semantic models. Snowflake, for example, reports Cortex Analyst going from 57% to 78% on BIRD-SQL when a semantic model is added. This experiment measures the same effect on retail questions, with everything else held fixed.

**Design.**

| | Arm A: `schema` | Arm B: `glossary` |
|---|---|---|
| Agent, model, tools, max turns | Agent C, same | Agent C, same |
| System prompt | Rules + table/column names | Same + [`glossary.yaml`](glossary/glossary.yaml) rendered as text: 19 metric formulas, synonyms, notes on traps, dimension notes |
| Questions | 30 (testset v0) | the same 30 |

Fourteen questions are tagged `glossary`. Their right answer depends on a definition: a *transaction* is a ticket, not a line; *return rate* sums returns and sales separately; *gross margin* is not `ss_net_profit`; store names repeat across SCD versions. The rest act as a control, where the glossary should not matter.

**Scoring.** Each question is correct or not (result rows match gold, or a correct abstention on unanswerable questions). Since both arms answer the same questions, [`eval/ablation.py`](eval/ablation.py) reports the questions *fixed* and *broken* by the glossary and McNemar's exact test on those pairs, plus accuracy by category and tag, latency, tokens and cost.

**One-click run on GitHub.** Add the `ANTHROPIC_API_KEY` repository secret, then go to Actions → **ablation** → Run workflow. The [workflow](.github/workflows/ablation.yml) generates TPC-DS on the runner, builds the gold answers, runs both arms, commits `results/ablation.md` and keeps the raw runs as an artifact. Use `limit: 5` for a cheap first try (not published).

Or locally:

```bash
python harness/harness.py --agent C --context schema glossary     # one run per arm
python eval/ablation.py --out results/ablation.md                   # paired report
# or as Braintrust experiments:
AGENT=C CONTEXT_MODE=schema   python eval/bt_eval.py
AGENT=C CONTEXT_MODE=glossary python eval/bt_eval.py
```

The test set's gold SQL is checked in CI against the TPC-DS schema (`tests/test_testset_sql.py`), so a typo in a gold query fails before any API money is spent.

## Experiment 2: Spider 2.0-DBT

See [`external/spider2_dbt/README.md`](external/spider2_dbt/README.md): setup, guardrails, run and scoring.

## Experiment 3: one semantic model, two platforms

**Question.** If Fabric and Snowflake get their semantic layers from the same [Apache Ossie](https://ossie.apache.org/) model, do they agree? Open semantic interchange promises "define once, use everywhere"; this measures it on retail questions.

**Two layers of checks.**

1. **Metric parity, no agents.** [`eval/ossie_parity.py`](eval/ossie_parity.py) turns each Ossie metric into SQL on local DuckDB (the reference) and compares the yearly values with the converted Fabric measure (DAX) and Snowflake metric (`SEMANTIC_VIEW()`). A mismatch is conversion drift.
2. **Agent consistency.** [`eval/consistency.py`](eval/consistency.py) compares Agent A and Agent B question by question: both right, both wrong with the same rows, both wrong differently, or only one right. Each disagreement gets a label: F11 `semantic_drift` or an ordinary agent failure.

Conversion gaps go to [`semantic/ossie_gaps.md`](semantic/ossie_gaps.md) and, with a minimal repro, upstream to [apache/ossie-converters](https://github.com/apache/ossie-converters). Steps: [`semantic/README.md`](semantic/README.md).

## Results

Not run yet. The ablation report will appear in [`results/ablation.md`](results/ablation.md); see [`results/README.md`](results/README.md) for all result tables.

## License

MIT (code). TPC-DS is a benchmark of the TPC; data is generated locally by the DuckDB `tpcds` extension.
