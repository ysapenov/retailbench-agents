"""LLM-as-judge for answer quality and failure type (week 8).

The judge is SECONDARY: result_match stays the primary score. You trust the judge only after
measuring its agreement with your own labels (eval/agreement.py).

Usage:
    python eval/llm_judge.py results/raw/C_<stamp>.jsonl testset/testset_v1.gold.json > results/judge_C.jsonl
"""
from __future__ import annotations

import json
import os
import sys
from typing import Literal

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()
MODEL = os.getenv("JUDGE_MODEL", "claude-opus-5-5")

FailureType = Literal[
    "none", "wrong_metric", "wrong_filter", "wrong_time_window", "wrong_join", "wrong_grain",
    "hallucinated_schema", "refusal", "false_answer_unanswerable", "formatting_only", "gold_error",
]


class Verdict(BaseModel):
    correct: bool
    failure_type: FailureType
    reason: str  # one or two sentences


RUBRIC = """You grade answers from a retail data agent against a gold answer.
Definitions of the failure types are in docs/failure_taxonomy.md:
wrong_metric, wrong_filter, wrong_time_window, wrong_join, wrong_grain, hallucinated_schema,
refusal (refused although answerable), false_answer_unanswerable (answered although the data cannot),
formatting_only (right numbers, odd format), gold_error (the gold answer looks wrong).
Rules:
- correct = true when the answer's key numbers match gold within 0.5% and cover what was asked.
- For unanswerable questions, correct = true only if the agent says the data cannot answer it.
- Use the agent's SQL, when given, to pick the failure type.
- Judge only what is shown. Do not reward fluent wording."""


def judge(client: anthropic.Anthropic, rec: dict, gold: dict) -> Verdict | None:
    prompt = json.dumps(
        {
            "question": rec["question"],
            "answerable": gold.get("answerable", True),
            "interpretation": gold.get("interpretation"),
            "gold_sql": gold.get("gold_sql"),
            "gold_answer": gold.get("gold_answer"),
            "agent_answer": rec.get("answer"),
            "agent_sql": rec.get("sql"),
        },
        indent=1,
    )
    resp = client.beta.messages.parse(
        model=MODEL,
        max_tokens=2000,
        system=RUBRIC,
        messages=[{"role": "user", "content": prompt}],
        output_format=Verdict,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if resp.stop_reason == "refusal":
        return None
    return resp.parsed_output


def main() -> None:
    raw_path, gold_path = sys.argv[1], sys.argv[2]
    gold = {q["id"]: q for q in json.load(open(gold_path, encoding="utf-8"))}
    client = anthropic.Anthropic()
    for line in open(raw_path, encoding="utf-8"):
        rec = json.loads(line)
        v = judge(client, rec, gold[rec["qid"]])
        out = {"qid": rec["qid"], "agent": rec["agent"], **(v.model_dump() if v else {"correct": None})}
        print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
