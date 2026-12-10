"""Cross-platform consistency (Experiment 3, part 2): do Agent A and Agent B give the SAME answer?

Both agents sit on semantic layers converted from one Ossie model, so in theory they share every
definition. This script compares two harness runs question by question and sorts each question:

    both_right            both match gold
    both_wrong_same       both wrong, with the same result rows (a shared cause: question, gold, or Ossie model)
    both_wrong_different  both wrong, with different rows
    only_<A>              only the first agent matches gold
    only_<B>              only the second agent matches gold

"Agreement" = the two agents returned the same result rows (numbers within tolerance), right or
wrong. Every disagreement is listed so you can label it: F11 semantic_drift (the converted
definitions differ; check results/parity.md first) or an ordinary agent failure (F1-F8).

Usage:
    python eval/consistency.py results/raw/A_X.jsonl results/raw/B_Y.jsonl
    python eval/consistency.py A.jsonl B.jsonl --out results/consistency.md
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
from ablation import correct, load  # noqa: E402
from scorers import result_match  # noqa: E402


def same_rows(a: dict, b: dict, tol: float = 0.005) -> bool | None:
    """True if both records returned the same rows; None if either has no rows."""
    if a.get("rows") is None or b.get("rows") is None:
        return None
    return result_match(a, {"gold_answer": {"rows": b["rows"]}, "tolerance": tol}) == 1.0


def classify(a: dict, b: dict, name_a: str = "A", name_b: str = "B") -> str:
    ca, cb = correct(a), correct(b)
    if ca and cb:
        return "both_right"
    if ca:
        return f"only_{name_a}"
    if cb:
        return f"only_{name_b}"
    return "both_wrong_same" if same_rows(a, b) else "both_wrong_different"


def compare(run_a: dict[str, dict], run_b: dict[str, dict], name_a: str = "A", name_b: str = "B") -> dict:
    qids = sorted(set(run_a) & set(run_b))
    classes = {q: classify(run_a[q], run_b[q], name_a, name_b) for q in qids}
    agree = {q: same_rows(run_a[q], run_b[q]) for q in qids}
    comparable = [q for q in qids if agree[q] is not None]
    return {
        "n": len(qids),
        "counts": Counter(classes.values()),
        "agreement": (sum(agree[q] for q in comparable) / len(comparable)) if comparable else None,
        "comparable": len(comparable),
        "disagreements": [q for q in comparable if not agree[q]],
        "classes": classes,
    }


def report(res: dict, run_a: dict, run_b: dict, name_a: str = "A", name_b: str = "B") -> str:
    order = ["both_right", "both_wrong_same", "both_wrong_different", f"only_{name_a}", f"only_{name_b}"]
    agr = "n/a" if res["agreement"] is None else f"{res['agreement']:.1%}"
    lines = [
        f"Agents {name_a} and {name_b} returned the same rows on {agr} of the {res['comparable']} questions "
        f"where both returned rows ({res['n']} questions in both runs).",
        "",
        "| Outcome | Questions |",
        "|---|---:|",
        *[f"| {k} | {res['counts'].get(k, 0)} |" for k in order],
        "",
        "## Disagreements to label (F11 semantic_drift or F1-F8)",
        "",
        f"| Question | Outcome | {name_a} answer | {name_b} answer | Label |",
        "|---|---|---|---|---|",
    ]
    for q in res["disagreements"]:
        short = lambda r: (r.get("answer") or "").replace("|", "/").replace("\n", " ")[:80]  # noqa: E731
        lines.append(f"| {q} | {res['classes'][q]} | {short(run_a[q])} | {short(run_b[q])} | |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("run_a")
    p.add_argument("run_b")
    p.add_argument("--names", nargs=2, default=["A", "B"])
    p.add_argument("--out")
    a = p.parse_args(argv)
    run_a, run_b = load(Path(a.run_a)), load(Path(a.run_b))
    res = compare(run_a, run_b, *a.names)
    md = report(res, run_a, run_b, *a.names)
    print(md)
    if a.out:
        Path(a.out).write_text("# Cross-platform consistency\n\n" + md, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
