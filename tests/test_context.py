import pytest

import context


def test_schema_mode_has_no_glossary():
    text = context.build_system("schema", schema="store_sales(ss_net_paid)")
    assert "store_sales(ss_net_paid)" in text
    assert "Business glossary" not in text


def test_glossary_mode_adds_formulas_synonyms_and_notes():
    text = context.build_system("glossary", schema="store_sales(ss_net_paid)")
    assert "Business glossary" in text
    assert "average_basket_value = SUM(ss_net_paid) / COUNT(DISTINCT ss_ticket_number)" in text
    assert "AOV" in text  # synonyms are what map a user's words to a metric
    assert "never use COUNT(*)" in text  # notes carry the traps
    assert "store: store.s_store_name" in text  # dimensions, with the SCD note
    assert "Conventions:" in text and "Revenue" in text


def test_unfinished_metrics_are_skipped(tmp_path):
    g = tmp_path / "g.yaml"
    g.write_text(
        "metrics:\n"
        "  - name: done\n    formula_sql: SUM(x)\n"
        "  - name: todo\n    description: TODO\n"
    )
    text = context.render_glossary(g)
    assert "done = SUM(x)" in text and "todo" not in text


def test_every_glossary_metric_has_a_formula():
    import yaml

    g = yaml.safe_load(context.GLOSSARY_PATH.read_text(encoding="utf-8"))
    missing = [m["name"] for m in g["metrics"] if not m.get("formula_sql")]
    assert missing == [], f"finish these glossary metrics: {missing}"


def test_unknown_mode_fails():
    with pytest.raises(ValueError):
        context.build_system("semantic_view", schema="x")
