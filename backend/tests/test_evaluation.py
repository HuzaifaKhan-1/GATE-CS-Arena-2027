import pytest
from types import SimpleNamespace
from app.services.evaluation import evaluate_single_response


def make_q(qtype, marks, correct_answer, nat_min=None, nat_max=None, verified=True):
    return SimpleNamespace(
        question_type=qtype,
        marks=marks,
        correct_answer=correct_answer,
        nat_range_min=nat_min,
        nat_range_max=nat_max,
        answer_verified=verified,
    )


def test_mcq_1_mark():
    q = make_q("MCQ", 1.0, "B")
    assert evaluate_single_response(q, "B") == (True, 1.0, 0.0)
    assert evaluate_single_response(q, "b") == (True, 1.0, 0.0)
    is_c, awarded, neg = evaluate_single_response(q, "A")
    assert is_c is False
    assert awarded == pytest.approx(-0.3333, abs=1e-4)
    assert neg == pytest.approx(0.3333, abs=1e-4)
    assert evaluate_single_response(q, None) == (None, 0.0, 0.0)


def test_mcq_2_mark():
    q = make_q("MCQ", 2.0, "D")
    assert evaluate_single_response(q, "D") == (True, 2.0, 0.0)
    is_c, awarded, neg = evaluate_single_response(q, "C")
    assert is_c is False
    assert awarded == pytest.approx(-0.6667, abs=1e-4)
    assert neg == pytest.approx(0.6667, abs=1e-4)


def test_msq_exact_match_no_negative():
    q = make_q("MSQ", 2.0, ["A", "C", "D"])
    assert evaluate_single_response(q, ["C", "A", "D"]) == (True, 2.0, 0.0)
    # Partial match gets 0, no negative
    assert evaluate_single_response(q, ["A", "C"]) == (False, 0.0, 0.0)
    assert evaluate_single_response(q, ["A", "B", "C", "D"]) == (False, 0.0, 0.0)


def test_nat_range_and_tolerance():
    q = make_q("NAT", 2.0, [9.5, 9.5], nat_min=9.4, nat_max=9.6)
    assert evaluate_single_response(q, "9.5") == (True, 2.0, 0.0)
    assert evaluate_single_response(q, 9.45) == (True, 2.0, 0.0)
    assert evaluate_single_response(q, "9.2") == (False, 0.0, 0.0)
    assert evaluate_single_response(q, "") == (None, 0.0, 0.0)


def test_unverified_answer_not_silently_graded():
    q = make_q("MCQ", 1.0, None, verified=False)
    assert evaluate_single_response(q, "A") == (None, 0.0, 0.0)
