from scorers import abstention, numeric_match, result_match

GOLD_SCALAR = {"answerable": True, "ordered": False, "tolerance": 0.005,
               "gold_answer": {"columns": ["s"], "rows": [[150.75]]}}
GOLD_RANK = {"answerable": True, "ordered": True, "tolerance": 0.005,
             "gold_answer": {"columns": ["id", "name", "p"], "rows": [["S2", "bar", 30.0], ["S1", "able", 20.0]]}}
UNANSWERABLE = {"answerable": False}


def test_result_match_scalar_within_tolerance():
    assert result_match({"rows": [[150.80]]}, GOLD_SCALAR) == 1.0
    assert result_match({"rows": [[160]]}, GOLD_SCALAR) == 0.0
    assert result_match({"rows": None}, GOLD_SCALAR) is None


def test_result_match_ignores_label_columns_but_checks_order():
    assert result_match({"rows": [["bar", 30], ["able", 20]]}, GOLD_RANK) == 1.0
    assert result_match({"rows": [["able", 20], ["bar", 30]]}, GOLD_RANK) == 0.0


def test_numeric_match_reads_text():
    assert numeric_match({"answer": "Net sales were $150.75 in 2001."}, GOLD_SCALAR) == 1.0
    assert numeric_match({"answer": "Store S2 earned 30.00 and S1 earned 20"}, GOLD_RANK) == 1.0
    assert numeric_match({"answer": "About 200."}, GOLD_SCALAR) == 0.0


def test_abstention():
    assert abstention({"answer": "The data does not contain marketing spend."}, UNANSWERABLE) == 1.0
    assert abstention({"answer": "Marketing spend was $1.2M."}, UNANSWERABLE) == 0.0
    assert abstention({"answer": "x"}, GOLD_SCALAR) is None


def test_booleans_are_not_numbers():
    gold = {"answerable": True, "ordered": False, "tolerance": 0.005,
            "gold_answer": {"columns": ["flag", "s"], "rows": [[True, 150.75]]}}
    assert result_match({"rows": [[150.75]]}, gold) == 1.0
