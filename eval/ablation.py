"""Semantic-layer ablation: does business context (the glossary) make Agent C more accurate?

Compares two harness runs of the SAME agent on the SAME test set, question by question.

Usage:
    python harness/harness.py --agent C --context schema glossary
    python eval/ablation.py                                   # picks the newest C-schema and C-glossary runs
    python eval/ablation.py results/raw/C-schema_X.jsonl results/raw/C-glossary_Y.jsonl
    python eval/ablation.py --out results/ablation.md

A question counts as correct when:
    answerable    result_match == 1 (rows from the agent's own SQL equal the gold rows)
    unanswerable  abstention == 1   (the agent said the data cannot answer it)
Questions where the agent produced no rows count as wrong, not as missing.

Because both arms answer the same questions, the right test is McNemar's exact test on the
discordant pairs (fixed by the glossary vs broken by it), not a comparison of two percentages.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results" / "raw"


def load(path: Path) -> dict[str, dict]:
    recs = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            recs[r["qid"]] = r
    return recs


def load_gold(path: Path) -> dict[str, dict]:
    return {q["id"]: q for q in json.loads(path.read_text(encoding="utf-8"))}


def correct(rec: dict) -> int:
    if rec.get("abstention") is not None:  # unanswerable question
        return int(rec["abstention"] == 1)
    return int(rec.get("result_match") == 1)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value: binomial test of b vs c with p = 0.5."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def newest(prefix: str) -> Path:
    files = sorted(RAW.glob(f"{prefix}_*.jsonl"))
    if not files:
        sys.exit(f"No runs found for {prefix} in {RAW}. Run: python harness/harness.py --agent C --context schema glossary")
    return files[-1]


def _mean(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return sum(xs) / len(xs) if xs else None


def _median(xs):
    xs = sorted(x for x in xs if isinstance(x, (int, float)))
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def compare(base: dict[str, dict], treat: dict[str, dict], gold: dict[str, dict] | None = None) -> dict:
    qids = sorted(set(base) & set(treat))
    if not qids:
        raise ValueError("the two runs share no questions")
    rows, by_cat, by_tag = [], defaultdict(lambda: [0, 0, 0]), defaultdict(lambda: [0, 0, 0])
    b = c = 0
    for q in qids:
        x, y = correct(base[q]), correct(treat[q])
        g = (gold or {}).get(q, {})
        cat = g.get("category") or base[q].get("category") or "unknown"
        tags = g.get("tags") or []
        rows.append({"qid": q, "question": base[q].get("question", ""), "category": cat,
                     "tags": tags, "base": x, "treat": y})
        for bucket in [by_cat[cat]] + [by_tag[t] for t in tags]:
            bucket[0] += 1
            bucket[1] += x
            bucket[2] += y
        b += int(x == 0 and y == 1)
        c += int(x == 1 and y == 0)
    n = len(qids)

    def ops(recs):
        sel = [recs[q] for q in qids]
        return {
            "median_latency_s": _median([r.get("latency_s") for r in sel]),
            "mean_input_tokens": _mean([r.get("input_tokens") for r in sel]),
            "mean_cost_usd": _mean([r.get("cost_usd") for r in sel]),
            "errors": sum(1 for r in sel if r.get("error")),
        }

    return {
        "n": n,
        "base_acc": sum(r["base"] for r in rows) / n,
        "treat_acc": sum(r["treat"] for r in rows) / n,
        "fixed": b,
        "broken": c,
        "p_value": mcnemar_exact(b, c),
        "by_category": {k: {"n": v[0], "base": v[1] / v[0], "treat": v[2] / v[0]} for k, v in sorted(by_cat.items())},
        "by_tag": {k: {"n": v[0], "base": v[1] / v[0], "treat": v[2] / v[0]} for k, v in sorted(by_tag.items())},
        "ops": {"base": ops(base), "treat": ops(treat)},
        "rows": rows,
    }


def _pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def _num(x, fmt="{:.2f}"):
    return "n/a" if x is None else fmt.format(x)


def to_markdown(res: dict, base_name: str, treat_name: str) -> str:
    d = res["treat_acc"] - res["base_acc"]
    lines = [
        "# Semantic-layer ablation: schema only vs schema + glossary",
        "",
        f"Runs: `{base_name}` (schema) vs `{treat_name}` (glossary). Same agent, model, tools and {res['n']} questions.",
        "",
        "| | Schema only | + Glossary | Change |",
        "|---|---:|---:|---:|",
        f"| Accuracy | {_pct(res['base_acc'])} | {_pct(res['treat_acc'])} | {'+' if d >= 0 else ''}{100 * d:.1f} pts |",
        f"| Median latency (s) | {_num(res['ops']['base']['median_latency_s'])} | {_num(res['ops']['treat']['median_latency_s'])} | |",
        f"| Mean input tokens | {_num(res['ops']['base']['mean_input_tokens'], '{:,.0f}')} | {_num(res['ops']['treat']['mean_input_tokens'], '{:,.0f}')} | |",
        f"| Mean cost per question (USD) | {_num(res['ops']['base']['mean_cost_usd'], '{:.4f}')} | {_num(res['ops']['treat']['mean_cost_usd'], '{:.4f}')} | |",
        f"| Errors | {res['ops']['base']['errors']} | {res['ops']['treat']['errors']} | |",
        "",
        f"Questions fixed by the glossary: **{res['fixed']}**. Broken by it: **{res['broken']}**. "
        f"McNemar exact p = {res['p_value']:.3f}"
        + (" (not significant at 0.05; more questions needed)." if res["p_value"] >= 0.05 else "."),
        "",
        "## By category",
        "",
        "| Category | n | Schema only | + Glossary |",
        "|---|---:|---:|---:|",
    ]
    lines += [f"| {k} | {v['n']} | {_pct(v['base'])} | {_pct(v['treat'])} |" for k, v in res["by_category"].items()]
    if res["by_tag"]:
        lines += ["", "## By tag", "", "| Tag | n | Schema only | + Glossary |", "|---|---:|---:|---:|"]
        lines += [f"| {k} | {v['n']} | {_pct(v['base'])} | {_pct(v['treat'])} |" for k, v in res["by_tag"].items()]
    changed = [r for r in res["rows"] if r["base"] != r["treat"]]
    if changed:
        lines += ["", "## Questions that changed", "", "| qid | Question | Schema only | + Glossary |", "|---|---|:-:|:-:|"]
        mark = {0: "✗", 1: "✓"}
        lines += [f"| {r['qid']} | {r['question']} | {mark[r['base']]} | {mark[r['treat']]} |" for r in changed]
    return "\n".join(lines) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("base", nargs="?", help="schema-only run (.jsonl)")
    p.add_argument("treat", nargs="?", help="glossary run (.jsonl)")
    p.add_argument("--gold", default=str(ROOT / "testset" / "testset_v0.gold.json"))
    p.add_argument("--out", help="write the markdown report here, e.g. results/ablation.md")
    a = p.parse_args()
    base_p = Path(a.base) if a.base else newest("C-schema")
    treat_p = Path(a.treat) if a.treat else newest("C-glossary")
    gold_p = Path(a.gold)
    res = compare(load(base_p), load(treat_p), load_gold(gold_p) if gold_p.exists() else None)
    md = to_markdown(res, base_p.name, treat_p.name)
    print(md)
    if a.out:
        Path(a.out).write_text(md, encoding="utf-8")
        print(f"Wrote {a.out}")


if __name__ == "__main__":
    main()
