"""Модуль recommendations: выбор следующего шага (FR-9)."""

from collections import defaultdict
from dataclasses import dataclass


@dataclass
class Node:
    id: str
    title: str


def _elements_word(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return "элемент"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "элемента"
    return "элементов"


STATE_PHRASE = {
    "weak": "Это слабое место",
    "partially_mastered": "Элемент освоен частично",
    "not_studied": "Элемент ещё не изучен",
}


def recommend(nodes: list[Node], dependencies: list[tuple[str, str]], states: dict[str, str]) -> dict | None:
    """Возвращает {"elementId", "reason"} или None, если всё освоено.

    nodes: элементы, по которым есть задания, в порядке курса;
    dependencies: пары (элемент, пререквизит);
    states: состояние элемента, отсутствие ключа означает «не изучено».
    """
    ids = {node.id for node in nodes}
    order = {node.id: i for i, node in enumerate(nodes)}
    titles = {node.id: node.title for node in nodes}
    prerequisites: dict[str, list[str]] = defaultdict(list)
    dependents: dict[str, set[str]] = defaultdict(set)
    for element_id, prerequisite_id in dependencies:
        # Пререквизит без заданий нельзя освоить, поэтому он не блокирует рекомендацию.
        if element_id in ids and prerequisite_id in ids:
            prerequisites[element_id].append(prerequisite_id)
            dependents[prerequisite_id].add(element_id)

    def state(element_id: str) -> str:
        return states.get(element_id, "not_studied")

    candidates = [
        node.id
        for node in nodes
        if state(node.id) != "mastered" and all(state(p) == "mastered" for p in prerequisites[node.id])
    ]
    if candidates:
        best = min(candidates, key=lambda i: (state(i) != "weak", -len(dependents[i]), order[i]))
        parts = [STATE_PHRASE[state(best)]]
        parts.append("Все пререквизиты освоены" if prerequisites[best] else "Он не требует знания других элементов")
        if dependents[best]:
            n = len(dependents[best])
            verb = "зависит" if n % 10 == 1 and n % 100 != 11 else "зависят"
            parts.append(f"От него {verb} ещё {n} {_elements_word(n)} курса")
        return {"elementId": best, "reason": ". ".join(parts) + "."}

    for node in nodes:
        if state(node.id) == "mastered":
            continue
        for prerequisite_id in sorted(prerequisites[node.id], key=order.get):
            if state(prerequisite_id) != "mastered":
                return {
                    "elementId": prerequisite_id,
                    "reason": f"Не освоен пререквизит для «{titles[node.id]}».",
                }
    return None
