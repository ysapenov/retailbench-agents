"""Tool policy for the Spider 2.0-DBT agent: what Claude may touch while it works on one task.

The agent gets real coding tools (Read, Write, Edit, Glob, Grep, Bash) inside a copy of one
dbt project. A PreToolUse hook runs `check_tool` before every call and blocks anything outside
these rules:

1. Files: every path must resolve inside the task's work directory (no ../, no absolute paths out).
2. Benchmark rules: YAML files are the spec, so they are read-only; the .duckdb file changes only
   through `dbt run`/`dbt build`, never through Write/Edit.
3. Bash: only an allow-list of commands (dbt run/build/compile/test/ls/parse/show, ls, cat, head,
   tail, wc, find, grep), and no shell chaining, pipes, redirects or substitution.
4. No network tools (WebFetch, WebSearch) and no subagents.

The module has no SDK imports, so the tests can check every rule without an API key.
"""
from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

FILE_TOOLS = {"Read": "file_path", "Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path",
              "NotebookEdit": "notebook_path", "Glob": "path", "Grep": "path"}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
READONLY_SUFFIXES = (".yml", ".yaml", ".duckdb", ".duckdb.wal")
DBT_SUBCOMMANDS = {"run", "build", "compile", "test", "ls", "list", "parse", "show", "debug"}
SHELL_COMMANDS = {"ls", "cat", "head", "tail", "wc", "find", "grep", "pwd"}
_SHELL_META = re.compile(r"[;&|<>`$\n\\]")
ALLOWED_MCP_PREFIX = "mcp__spider__"


def is_inside(path: str | os.PathLike, root: str | os.PathLike) -> bool:
    root_r = Path(root).resolve()
    p = Path(path)
    p = (root_r / p) if not p.is_absolute() else p
    try:
        p.resolve().relative_to(root_r)
        return True
    except ValueError:
        return False


def check_bash(command: str, workdir: str | os.PathLike) -> tuple[bool, str]:
    if _SHELL_META.search(command):
        return False, "Shell operators (; & | < > ` $ \\ newlines) are not allowed. Run one command at a time."
    try:
        argv = shlex.split(command)
    except ValueError as e:
        return False, f"Could not parse the command: {e}"
    if not argv:
        return False, "Empty command."
    prog = argv[0]
    if prog == "dbt":
        sub = next((a for a in argv[1:] if not a.startswith("-")), None)
        if sub not in DBT_SUBCOMMANDS:
            return False, f"Only `dbt {'|'.join(sorted(DBT_SUBCOMMANDS))}` are allowed (dbt deps needs the network)."
        for i, a in enumerate(argv):  # --project-dir / --profiles-dir must stay inside the task
            if a in ("--project-dir", "--profiles-dir") and i + 1 < len(argv) and not is_inside(argv[i + 1], workdir):
                return False, f"{a} must point inside the task directory."
        return True, ""
    if prog in SHELL_COMMANDS:
        for a in argv[1:]:
            if a.startswith("-"):
                continue
            if ("/" in a or a.startswith(".")) and not is_inside(a, workdir):
                return False, f"Path {a!r} is outside the task directory."
        if prog == "find" and any(a in ("-exec", "-execdir", "-delete", "-ok", "-fprint") for a in argv):
            return False, "find actions that run or change things are not allowed."
        return True, ""
    return False, (f"Command {prog!r} is not allowed. Use dbt for builds, the query_duckdb tool for SQL, "
                   f"and Read/Glob/Grep for files.")


def check_tool(tool_name: str, tool_input: dict, workdir: str | os.PathLike) -> tuple[bool, str]:
    """Return (allowed, reason). reason is shown to the model when a call is blocked."""
    if tool_name.startswith(ALLOWED_MCP_PREFIX):
        return True, ""
    if tool_name == "Bash":
        return check_bash(str(tool_input.get("command", "")), workdir)
    if tool_name in FILE_TOOLS:
        path = tool_input.get(FILE_TOOLS[tool_name])
        if path and not is_inside(path, workdir):
            return False, f"{path!r} is outside the task directory; work only inside {workdir}."
        if tool_name in WRITE_TOOLS and path and str(path).lower().endswith(READONLY_SUFFIXES):
            return False, ("YAML files are the task specification and the .duckdb file changes only through "
                           "`dbt run`; write SQL model files instead.")
        return True, ""
    if tool_name in ("TodoWrite",):
        return True, ""
    return False, f"Tool {tool_name} is not available in this benchmark."
