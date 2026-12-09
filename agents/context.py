"""What the agent knows before it sees the question: the ablation's independent variable.

Context modes
    schema    table and column names only (the baseline most text-to-SQL demos use)
    glossary  schema + the business glossary (metric formulas, synonyms, notes, dimensions)

The semantic-layer ablation runs the SAME agent, model, test set and tools under each mode,
so any accuracy difference comes from the business context alone.

    CONTEXT_MODE=glossary python agents/agent_c_messages.py "What was our AOV in 2001?"
    python harness/harness.py --agent C --context schema glossary
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import yaml

sys.path.insert(0, os.path.dirname(__file__))
from sql_tools import describe_schema  # noqa: E402

GLOSSARY_PATH = Path(__file__).resolve().parents[1] / "glossary" / "glossary.yaml"
MODES = ("schema", "glossary")
DEFAULT_MODE = os.getenv("CONTEXT_MODE", "schema")

BASE = """You are a retail data analyst. Answer business questions by querying a DuckDB database
with the TPC-DS retail schema. Use the run_sql tool; never guess numbers.
Rules:
- DuckDB SQL dialect. Join fact tables to date_dim on *_sold_date_sk = d_date_sk for dates.
- If the question is ambiguous or cannot be answered from the schema, say so instead of guessing.
- Finish with a short answer, then a line 'SQL:' followed by the final query you relied on.

Schema (table(columns)):
{schema}"""

GLOSSARY_INTRO = """
Business glossary (the company's official definitions; when a question uses a metric name or one of
its synonyms, use exactly this formula):
{glossary}"""


def render_glossary(path: Path | str = GLOSSARY_PATH) -> str:
    """Compact, prompt-friendly text. Metrics without a formula (unfinished entries) are skipped."""
    g = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    lines = []
    conventions = _conventions(Path(path))
    if conventions:
        lines.append("Conventions:")
        lines += [f"- {c}" for c in conventions]
    lines.append("Metrics:")
    for m in g.get("metrics", []):
        if not m.get("formula_sql"):
            continue
        line = f"- {m['name']} = {m['formula_sql']}"
        extras = []
        if m.get("channel"):
            extras.append(f"channel: {m['channel']}")
        if m.get("synonyms"):
            extras.append("synonyms: " + ", ".join(m["synonyms"]))
        if extras:
            line += f"  [{'; '.join(extras)}]"
        lines.append(line)
        if m.get("description"):
            lines.append(f"    {' '.join(str(m['description']).split())}")
        if m.get("notes"):
            lines.append(f"    Note: {' '.join(str(m['notes']).split())}")
    dims = g.get("dimensions", [])
    if dims:
        lines.append("Dimensions:")
        for d in dims:
            line = f"- {d['name']}: {d['column']}"
            if d.get("notes"):
                line += f"  (Note: {' '.join(str(d['notes']).split())})"
            lines.append(line)
    return "\n".join(lines)


def _conventions(path: Path) -> list[str]:
    """Read the '#   - ...' convention bullets from the glossary header comments."""
    out, in_block = [], False
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.startswith("#"):
            if in_block:
                break
            continue
        text = raw.lstrip("#").strip()
        if text.lower().startswith("conventions"):
            in_block = True
            continue
        if in_block and text.startswith("- "):
            out.append(text[2:].strip())
    return out


def build_system(mode: str | None = None, schema: str | None = None, glossary_path: Path | str = GLOSSARY_PATH) -> str:
    mode = mode or DEFAULT_MODE
    if mode not in MODES:
        raise ValueError(f"unknown context mode {mode!r}; choose one of {MODES}")
    text = BASE.format(schema=schema if schema is not None else describe_schema())
    if mode == "glossary":
        text += "\n" + GLOSSARY_INTRO.format(glossary=render_glossary(glossary_path))
    return text
