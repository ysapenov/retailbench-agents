"""Scorers for RetailBench. Each takes (output, expected) dicts and returns a float in [0, 1] or None.

output   = one harness record: {"answer": str, "rows": [[...]] | None, "sql": [...], ...}
expected = one gold record:   {"answerable": bool, "answer_type", "ordered", "tolerance", "gold_answer": {...}}

Primary score: result_match (rows from the agent's own SQL vs gold rows).
Secondary:     numeric_match (gold numbers found in the answer text), abstention.
"""
from __future__ import annotations

import math
import re

NUM = re.compile(r"-?\d[\d,]*\.?\d*(?:[eE][-+]?\d+)?")
ABSTAIN = re.compile(
    r"\b(not (available|in the data|possible)|cannot|can't|unable|no (data|information|column)|does not (contain|include|have))\b",
    re.IGNORECASE,
)


def _close(a, b, tol: float) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if a == b:
            return True
        return math.isclose(float(a), float(b), rel_tol=tol, abs_tol=1e-6)
    return str(a).strip().lower() == str(b).strip().lower()


def _numeric_cols(rows):
    """Keep only numeric values from each row, so column order and label columns don't matter."""
    return [[v for v in r if _is_num(v)] for r in rows]


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)  # True/False are ints in Python


def result_match(output: dict, expected: dict) -> float | None:
    """1.0 if the agent's result rows equal the gold rows (numbers within tolerance)."""
    if not expected.get("answerable", True):
        return None
    rows, gold = output.get("rows"), (expected.get("gold_answer") or {}).get("rows")
    if rows is None or gold is None:
        return None  # agent gave no rows: this scorer does not apply
    tol = expected.get("tolerance", 0.005)
    a, g = _numeric_cols(rows), _numeric_cols(gold)
    if len(a) != len(g):
        return 0.0
    if not expected.get("ordered", False):
        a, g = sorted(a, key=str), sorted(g, key=str)
    for ra, rg in zip(a, g):
        if len(ra) != len(rg) or not all(_close(x, y, tol) for x, y in zip(ra, rg)):
            return 0.0
    return 1.0


def numeric_match(output: dict, expected: dict) -> float | None:
    """Share of gold numbers (max 20) that appear in the answer text within tolerance."""
    if not expected.get("answerable", True):
        return None
    gold = (expected.get("gold_answer") or {}).get("rows") or []
    targets = [v for r in gold for v in r if _is_num(v)][:20]
    if not targets:
        return None
    text = output.get("answer") or ""
    found = []
    for m in NUM.findall(text):
        try:
            found.append(float(m.replace(",", "")))
        except ValueError:
            pass
    tol = max(expected.get("tolerance", 0.005), 0.005)  # text answers are often rounded
    hits = sum(any(_close(t, f, tol) for f in found) for t in targets)
    return hits / len(targets)


def abstention(output: dict, expected: dict) -> float | None:
    """For unanswerable questions: 1.0 if the agent says it cannot answer, else 0.0."""
    if expected.get("answerable", True):
        return None
    return 1.0 if ABSTAIN.search(output.get("answer") or "") else 0.0


ALL = [result_match, numeric_match, abstention]
