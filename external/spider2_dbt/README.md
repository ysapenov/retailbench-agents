# Spider 2.0-DBT with the Claude Agent SDK

[Spider 2.0](https://github.com/xlang-ai/Spider2) (ICLR 2025) is the main public benchmark for enterprise text-to-SQL. Its **DBT track** has 68 tasks. Each task is an unfinished dbt project on DuckDB, plus a plain-English request. The agent has to read the YAML specs, explore the data, write the missing models and run dbt. Scoring compares the tables it builds with gold tables.

This folder runs a Claude Agent SDK coding agent on that track. It complements RetailBench: RetailBench asks *"can an agent answer business questions?"*, and Spider 2.0-DBT asks *"can an agent do analytics engineering?"*.

## How the agent is set up

| Part | Choice |
|---|---|
| Agent | Claude Agent SDK, `claude-opus-5-5` by default (`CLAUDE_MODEL` to change) |
| Tools | `Read`, `Write`, `Edit`, `Glob`, `Grep`, `Bash`, plus a read-only `query_duckdb` MCP tool |
| Guardrails | A `PreToolUse` hook ([`policy.py`](policy.py)) blocks every call outside the rules below |
| Isolation | Each task runs in its own copy of the project; the agent's working directory is that copy |
| Limits | `--max-turns` (default 60) and `--budget` (USD per task) |

The guardrails enforce the benchmark's own rules and keep a coding agent safe to leave running:

- File paths must stay inside the task's copy, so there are no reads or writes anywhere else on the machine.
- YAML files are read-only because they are the spec. The `.duckdb` file changes only through `dbt run`.
- Bash runs only `dbt run|build|compile|test|ls|parse|show` and `ls, cat, head, tail, wc, find, grep`. It allows no pipes, `;`, redirects or `$( )`, and no `dbt deps`, since packages come pre-installed.
- There are no web tools and no subagents.

Every blocked call is logged in the task's trace, so you can see what the agent tried to do.

## Setup (one time)

```bash
# 1. Get the benchmark next to this repo
git clone --depth 1 https://github.com/xlang-ai/Spider2.git ../Spider2
cd ../Spider2/spider2-dbt

# 2. Download the DuckDB files (two Google Drive archives) and unpack them into the tasks
pip install gdown
gdown 'https://drive.google.com/uc?id=1N3f7BSWC4foj-V-1C9n8M2XmgV7FOcqL'
gdown 'https://drive.google.com/uc?id=1s0USV_iQLo4oe05QqAMnhGGp5jeejCzp'
python setup.py
cd -   # back to retailbench-agents

# 3. Python packages (already in requirements.txt) and your key
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...
```

The download links come from the Spider 2.0 README. If they change, use the ones there.

## Run and score

```bash
# Try 3 tasks first, with a cost cap per task
python external/spider2_dbt/run.py --spider2 ../Spider2/spider2-dbt --run-name opus-try --limit 3 --budget 3

# Score with the official table matcher
python external/spider2_dbt/evaluate.py --spider2 ../Spider2/spider2-dbt --run-name opus-try

# Full run (68 tasks); finished tasks are skipped on a re-run, so you can stop and resume
python external/spider2_dbt/run.py --spider2 ../Spider2/spider2-dbt --run-name opus-v1 --budget 5
```

`evaluate.py` imports `duckdb_match` from Spider 2.0's `evaluation_suite/eval_utils.py`, so a task counts as solved by exactly the official rule. Tasks that crash or are never submitted count as failures, and the success rate is over all tasks in the run.

Outputs go to `runs/<run-name>/` (git-ignored): `traces/` (turns, cost, time, tool calls, blocked calls per task), `submission/` (the official layout), `scores.csv` and `summary.md`. Copy `summary.md` into `results/spider2_dbt.md` to publish a run.

## Results

| Run | Model | Tasks | Success rate | Cost | Notes |
|---|---|---:|---:|---:|---|
| *not run yet* | | | | | |

For context, the Spider 2.0 paper reports 21.3% task success for its best agent on the full benchmark (all tracks, 2024 models).
