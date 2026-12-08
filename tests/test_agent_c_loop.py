"""Checks the hand-written tool loop with a fake Claude client (no API key, no cost)."""
from types import SimpleNamespace as NS

import agent_c_messages as agent


class FakeMessages:
    def __init__(self):
        self.calls = []

    def create(self, **kw):
        self.calls.append(kw)
        usage = NS(input_tokens=10, output_tokens=5)
        if len(self.calls) == 1:  # first turn: Claude asks to run SQL
            block = NS(type="tool_use", id="tu_1", name="run_sql",
                       input={"sql": "SELECT SUM(ss_net_paid) AS s FROM store_sales"})
            return NS(stop_reason="tool_use", content=[block], usage=usage)
        # second turn: check the tool_result came back, then answer
        last = kw["messages"][-1]["content"][0]
        assert last["type"] == "tool_result" and last["tool_use_id"] == "tu_1" and "1149.75" in last["content"]
        return NS(stop_reason="end_turn", content=[NS(type="text", text="Total is 1149.75")], usage=usage)


def test_loop(monkeypatch, fake_db):
    fake = FakeMessages()
    monkeypatch.setattr(agent.anthropic, "Anthropic", lambda: NS(beta=NS(messages=fake)))
    monkeypatch.setattr(agent, "describe_schema", lambda: "store_sales(...)")
    real_run_sql = agent.run_sql
    monkeypatch.setattr(agent, "run_sql", lambda sql: real_run_sql(sql, db_path=fake_db))
    r = agent.ask("total?", verbose=False)
    assert r["answer"] == "Total is 1149.75"
    assert r["usage"] == {"input_tokens": 20, "output_tokens": 10}
    assert len(fake.calls) == 2
