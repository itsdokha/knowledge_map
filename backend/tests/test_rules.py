"""Юнит-тесты правил: TC-6.1, TC-7.1, TC-9.1, TC-9.2, TC-2.2, TC-5.1."""

import random
from types import SimpleNamespace

import pytest

from app.course import CourseModelError, parse_elements_csv, validate_elements
from app.progress import compute_state
from app.recommendations import Node, recommend
from app.tasks import build_diagnostic, check_answer


def test_tc_6_1_numeric_tolerance():
    task = SimpleNamespace(type="numeric", answer_key={"value": 1 / 3, "tolerance": 0.01})
    assert check_answer(task, SimpleNamespace(value=0.33)) == "correct"
    assert check_answer(task, SimpleNamespace(value=0.3)) == "incorrect"


@pytest.mark.parametrize("scores, expected", [
    ([], "not_studied"),
    ([1], "partially_mastered"),
    ([1, 1, 1], "mastered"),
    ([1, 1, 0], "partially_mastered"),
    ([0, 0], "weak"),
    ([0.5, 0, 1, 0, 0], "weak"),
    ([1, 1, 1, 1, 0], "mastered"),
])
def test_tc_7_1_state_rules(scores, expected):
    assert compute_state(scores)[0] == expected


def test_state_uses_only_last_five_attempts():
    assert compute_state([1, 1, 1, 1, 1, 0, 0, 0])[0] == "mastered"


def test_rule_text_for_weak_element():
    assert compute_state([0, 0, 1, 0])[2] == "1 из 4 верно (25%): меньше 50% верных"


def test_tc_9_1_weak_element_wins_over_more_dependents():
    nodes = [Node(i, i) for i in "ABCDEFG"]
    deps = [("B", "A"), ("C", "A"), ("D", "B"), ("E", "C"), ("F", "C"), ("G", "C")]
    states = {"A": "mastered", "B": "weak", "C": "partially_mastered"}
    assert recommend(nodes, deps, states)["elementId"] == "B"


def test_tc_9_2_unstudied_prerequisite_first():
    nodes = [Node("A", "A"), Node("B", "B")]
    step = recommend(nodes, [("B", "A")], {})
    assert step["elementId"] == "A"
    assert step["reason"]


def test_recommendation_none_when_all_mastered():
    assert recommend([Node("A", "A")], [], {"A": "mastered"}) is None


def test_tc_2_2_cycle_rejected_with_row_and_elements():
    rows = parse_elements_csv(
        "id,type,title,description,parent,prerequisites\n"
        "A,topic,A,,,B\n"
        "B,topic,B,,,C\n"
        "C,topic,C,,,A\n"
    )
    with pytest.raises(CourseModelError) as exc:
        validate_elements(rows)
    assert exc.value.row == 4
    assert sorted(exc.value.cycle) == ["A", "B", "C"]


def test_tc_5_1_diagnostic_covers_every_topic():
    topics = {f"T{i}": [f"T{i}-{j}" for j in range(3)] for i in range(6)}
    for seed in range(20):
        chosen = build_diagnostic(topics, random.Random(seed))
        assert 10 <= len(chosen) <= 15
        for tasks in topics.values():
            assert set(tasks) & set(chosen)
