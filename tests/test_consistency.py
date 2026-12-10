from consistency import classify, compare, report


def rec(rows, rm):
    return {"rows": rows, "result_match": rm, "abstention": None, "answer": "x"}


def test_classify_and_agreement():
    a = {"q1": rec([[1.0]], 1), "q2": rec([[2.0]], 0), "q3": rec([[3.0]], 0), "q4": rec([[4.0]], 1)}
    b = {"q1": rec([[1.0]], 1), "q2": rec([[2.0]], 0), "q3": rec([[9.0]], 0), "q4": rec([[5.0]], 0)}
    res = compare(a, b)
    assert res["classes"] == {"q1": "both_right", "q2": "both_wrong_same", "q3": "both_wrong_different", "q4": "only_A"}
    assert res["agreement"] == 0.5
    assert res["disagreements"] == ["q3", "q4"]
    assert "| q4 | only_A |" in report(res, a, b)


def test_no_rows_is_not_comparable():
    a, b = {"q1": rec(None, None)}, {"q1": rec([[1.0]], 1)}
    res = compare(a, b)
    assert res["comparable"] == 0 and res["agreement"] is None
    assert classify(a["q1"], b["q1"]) == "only_B"
