"""Модуль progress: расчёт состояния элемента по последним попыткам (FR-7)."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Attempt, ElementState, TaskElement, now

WINDOW = 5
SCORES = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}
STATES = ("not_studied", "partially_mastered", "mastered", "weak")


def _num(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def compute_state(scores: list[float]) -> tuple[str, float | None, str]:
    """Возвращает (состояние, доля верных, текст правила).

    scores: баллы попыток от новых к старым; учитываются последние 5.
    """
    used = scores[:WINDOW]
    count = len(used)
    if count == 0:
        return "not_studied", None, "Попыток пока нет"

    share = sum(used) / count
    summary = f"{_num(sum(used))} из {count} верно ({round(share * 100)}%)"
    if count >= 3 and share >= 0.8:
        return "mastered", share, f"{summary}: не менее 3 попыток и не менее 80% верных"
    if count >= 2 and share < 0.5:
        return "weak", share, f"{summary}: меньше 50% верных"
    if count < 3:
        return "partially_mastered", share, f"{summary}: для вывода «освоено» нужно не менее 3 попыток"
    return "partially_mastered", share, f"{summary}: для «освоено» нужно не менее 80% верных"


def recent_attempts(db: Session, user_id: str, element_id: str, limit: int = WINDOW) -> list[Attempt]:
    return list(
        db.scalars(
            select(Attempt)
            .join(TaskElement, TaskElement.task_id == Attempt.task_id)
            .where(
                TaskElement.element_id == element_id,
                Attempt.user_id == user_id,
                Attempt.status == "checked",
            )
            .order_by(Attempt.created_at.desc())
            .limit(limit)
        )
    )


def recalc(db: Session, user_id: str, element_ids: list[str]) -> list[ElementState]:
    """Пересчитывает и сохраняет состояния элементов в текущей транзакции."""
    updated = []
    for element_id in element_ids:
        attempts = recent_attempts(db, user_id, element_id)
        state, share, rule = compute_state([a.score for a in attempts])
        row = db.get(ElementState, (user_id, element_id))
        if row is None:
            row = ElementState(user_id=user_id, element_id=element_id)
            db.add(row)
        row.state = state
        row.correct_share = share
        row.attempts_used = len(attempts)
        row.rule = rule
        row.updated_at = now()
        updated.append(row)
    return updated


def states_for(db: Session, user_id: str, element_ids: list[str]) -> dict[str, ElementState]:
    if not element_ids:
        return {}
    rows = db.scalars(
        select(ElementState).where(ElementState.user_id == user_id, ElementState.element_id.in_(element_ids))
    )
    return {row.element_id: row for row in rows}
