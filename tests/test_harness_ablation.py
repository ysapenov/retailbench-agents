"""End to end without an API key: harness --context schema glossary -> two runs -> ablation report."""
import asyncio
import json
import sys
import types

import ablation
import harness


def test_harness_runs_each_context_and_ablation_reads_them(tmp_path, monkeypatch):
    seen = []

    async def fake_ask(question, verbose=False, context_mode=None):
        seen.append(context_mode)
        # pretend the glossary helps on the AOV question only
        good = context_mode == "glossary" or "AOV" not in question
        return {"answer": "42", "sql": ["SELECT 42" if good else "SELECT 41"], "usage": {"input_tokens": 10}}

    monkeypatch.setitem(sys.modules, "agent_c_sdk", types.SimpleNamespace(ask=fake_ask))
    monkeypatch.setattr(harness, "ROOT", tmp_path)
    monkeypatch.setattr(harness, "rows_from_sql", lambda sql: [[int(sql[-1].split()[-1])]])

    gold = [
        {"id": "q1", "question": "Total?", "category": "aggregation", "difficulty": "easy", "answerable": True,
         "answer_type": "scalar", "tolerance": 0, "gold_answer": {"columns": ["x"], "rows": [[42]]}},
        {"id": "q2", "question": "AOV?", "category": "aggregation", "difficulty": "easy", "answerable": True,
         "answer_type": "scalar", "tolerance": 0, "tags": ["glossary"], "gold_answer": {"columns": ["x"], "rows": [[42]]}},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold))

    asyncio.run(harness.run(["C"], gold_path, None, ["schema", "glossary"]))

    assert seen == ["schema", "schema", "glossary", "glossary"]
    raw = tmp_path / "results" / "raw"
    base = next(raw.glob("C-schema_*.jsonl"))
    treat = next(raw.glob("C-glossary_*.jsonl"))
    assert all(json.loads(line)["context_mode"] == "glossary" for line in treat.read_text().splitlines())

    res = ablation.compare(ablation.load(base), ablation.load(treat), {g["id"]: g for g in gold})
    assert (res["base_acc"], res["treat_acc"], res["fixed"], res["broken"]) == (0.5, 1.0, 1, 0)
    assert res["by_tag"]["glossary"] == {"n": 1, "base": 0.0, "treat": 1.0}
