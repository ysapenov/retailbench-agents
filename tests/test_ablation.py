import json

import pytest

import ablation


def _run(tmp_path, name, results):
    p = tmp_path / f"{name}.jsonl"
    with p.open("w") as f:
        for qid, rm, ab in results:
            f.write(json.dumps({"qid": qid, "question": qid, "result_match": rm, "abstention": ab,
                                "latency_s": 2.0, "input_tokens": 1000, "cost_usd": 0.01}) + "\n")
    return p


def test_correct_uses_abstention_for_unanswerable_and_rows_for_the_rest():
    assert ablation.correct({"result_match": 1.0, "abstention": None}) == 1
    assert ablation.correct({"result_match": None, "abstention": None}) == 0  # no rows = wrong
    assert ablation.correct({"result_match": None, "abstention": 1.0}) == 1
    assert ablation.correct({"result_match": None, "abstention": 0.0}) == 0


def test_mcnemar_exact_values():
    assert ablation.mcnemar_exact(0, 0) == 1.0
    assert ablation.mcnemar_exact(5, 5) == 1.0
    assert ablation.mcnemar_exact(6, 0) == pytest.approx(2 / 64)  # 0.03125
    assert ablation.mcnemar_exact(0, 6) == pytest.approx(2 / 64)
    assert ablation.mcnemar_exact(8, 2) == pytest.approx(0.109375)


def test_compare_pairs_questions_and_counts_flips(tmp_path):
    base = ablation.load(_run(tmp_path, "base", [("q1", 1, None), ("q2", 0, None), ("q3", 0, None), ("q4", None, 0)]))
    treat = ablation.load(_run(tmp_path, "treat", [("q1", 0, None), ("q2", 1, None), ("q3", 1, None), ("q4", None, 1),
                                                   ("q9", 1, None)]))
    gold = {"q1": {"category": "aggregation", "tags": ["glossary"]}, "q2": {"category": "aggregation"},
            "q3": {"category": "ranking", "tags": ["glossary"]}, "q4": {"category": "unanswerable"}}
    res = ablation.compare(base, treat, gold)
    assert res["n"] == 4  # q9 is only in one run, so it is left out
    assert res["base_acc"] == 0.25 and res["treat_acc"] == 0.75
    assert (res["fixed"], res["broken"]) == (3, 1)
    assert res["by_tag"]["glossary"] == {"n": 2, "base": 0.5, "treat": 0.5}
    md = ablation.to_markdown(res, "base.jsonl", "treat.jsonl")
    assert "+50.0 pts" in md and "| q1 |" in md and "Questions that changed" in md
