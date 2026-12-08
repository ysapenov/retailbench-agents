"""Agreement between the LLM judge and your own labels (week 8).

Your labels: a CSV with columns qid,agent,correct,failure_type (correct = 1 or 0).
Usage:
    python eval/agreement.py results/human_labels.csv results/judge_C.jsonl
Reports raw agreement and Cohen's kappa for `correct`, and agreement on failure_type where both say wrong.
"""
from __future__ import annotations

import csv
import json
import sys


def cohen_kappa(a: list, b: list) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    labels = sorted(set(a) | set(b))
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in labels)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def main() -> None:
    human = {(r["qid"], r["agent"]): r for r in csv.DictReader(open(sys.argv[1], encoding="utf-8"))}
    judge = {(j["qid"], j["agent"]): j for j in map(json.loads, open(sys.argv[2], encoding="utf-8"))}
    keys = [k for k in human if k in judge and judge[k].get("correct") is not None]
    h = [int(human[k]["correct"]) for k in keys]
    j = [int(bool(judge[k]["correct"])) for k in keys]
    agree = sum(x == y for x, y in zip(h, j)) / len(keys)
    print(f"n={len(keys)}  agreement={agree:.2%}  kappa={cohen_kappa(h, j):.3f}")
    both_wrong = [k for k in keys if human[k]["correct"] == "0" and not judge[k]["correct"]]
    if both_wrong:
        ft = sum(human[k]["failure_type"] == judge[k]["failure_type"] for k in both_wrong) / len(both_wrong)
        print(f"failure_type agreement on {len(both_wrong)} shared wrong answers: {ft:.2%}")
    for k in keys:
        if int(human[k]["correct"]) != int(bool(judge[k]["correct"])):
            print("DISAGREE", k, "| judge:", judge[k].get("reason", ""))


if __name__ == "__main__":
    main()
